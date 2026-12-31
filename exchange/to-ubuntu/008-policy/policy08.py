"""Small, local, single-task action chunk policy for Isaac and offline shadow tests."""
import argparse
import json
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.utils.data import TensorDataset,DataLoader
from scipy.spatial.transform import Rotation
from boat_data import DT,H,SIDE,ORDER,episode,observe


class BoatBC(nn.Module):
    def __init__(self):
        super().__init__()
        self.register_buffer("sm",torch.zeros(44))
        self.register_buffer("ss",torch.ones(44))
        self.register_buffer("ym",torch.zeros(12))
        self.register_buffer("ys",torch.ones(12))
        conv=[]
        for a,b in [(6,24),(24,48),(48,64),(64,64)]:
            conv.extend([nn.Conv2d(a,b,3,2,1),nn.GroupNorm(4,b),nn.SiLU()])
        self.image=nn.Sequential(*conv,nn.Flatten(),nn.Linear(64*(SIDE//16)**2,192),nn.SiLU())
        self.state=nn.Sequential(nn.Linear(44,96),nn.SiLU(),nn.Linear(96,96),nn.SiLU())
        self.out=nn.Sequential(nn.Linear(288,256),nn.SiLU(),nn.Linear(256,H*12))

    def set_scales(self,s,y):
        # Only the training partition may be used to fit scales.
        self.sm.copy_(s.mean(0))
        self.ss.copy_(s.std(0,unbiased=False).clamp_min(.005))
        self.ym.copy_(y.mean((0,1)))
        floor=y.new_tensor([2.]*3+[.04]*3+[.05]*6)
        self.ys.copy_(y.std((0,1),unbiased=False).maximum(floor))

    def forward(self,x,s):
        x=x.permute(0,1,4,2,3).reshape(-1,6,SIDE,SIDE).float()/127.5-1
        f=torch.cat([self.image(x),self.state((s-self.sm)/self.ss)],1)
        return self.out(f).reshape(-1,H,12)*self.ys+self.ym


def read(root,mode):
    data=[]
    for f in sorted(root.glob("*.npz")):
        info,*batch=episode(f,mode)
        if info["used"]<.95 or info["rgb_change"]==0 or max(info["hand_range"])<.01:
            raise ValueError("inspect bad log "+str(info))
        data.append((info,batch))
    if not data:
        raise ValueError("no episodes in "+str(root))
    infos,batches=zip(*data)
    ds=TensorDataset(*(torch.from_numpy(np.concatenate(xs,axis=0)) for xs in zip(*batches)))
    return infos,ds


def check_split(tr,dev):
    if set(i["group"] for i in tr) & set(i["group"] for i in dev):
        raise ValueError("group leakage")
    for k in ("domain","hand_input","mapping"):
        if len({i[k] for i in (*tr,*dev)})!=1:
            raise ValueError("mixed "+k)


def objective(z,y,scale):
    e=nn.functional.smooth_l1_loss(z/scale,y/scale,reduction="none")
    # Keep the opposable thumb and index from being diluted by idle fingers.
    return (e[:,:,:3].mean()+e[:,:,3:6].mean()+e[:,:,6:9].mean()+.3*e[:,:,9:].mean())


@torch.inference_mode()
def evaluate(net,loader,device):
    net.eval()
    out=[]
    for x,s,y in loader:
        z=net(x.to(device),s.to(device))
        out.append((z.cpu(),y))
    z,y=(torch.cat(t) for t in zip(*out))
    err=z-y
    scores={"val":float(objective(z,y,net.ys.cpu())),
            "hand_oob_fraction":float(((z[:,:,6:]<0)|(z[:,:,6:]>1)).float().mean())}
    for k in (0,H-1):
        r=Rotation.from_rotvec(z[:,k,3:6].numpy())*Rotation.from_rotvec(y[:,k,3:6].numpy()).inv()
        scores[str(round((k+1)*DT*1000))+"ms"]={
            "pos_mm":float(err[:,k,:3].norm(dim=-1).mean()),
            "rot_deg":float(np.rad2deg(r.magnitude()).mean()),
            "thumb_index_mae":float(err[:,k,6:9].abs().mean())}
    return scores


def load(path,device="cpu"):
    # Only local training artifacts. Do not load untrusted checkpoints.
    b=torch.load(path,map_location="cpu",weights_only=True)
    if b["schema"]!="boat08-v1" or tuple(b["order"])!=ORDER or b["dt"]!=DT or b["h"]!=H:
        raise ValueError("schema mismatch")
    model=BoatBC()
    model.load_state_dict(b.pop("model"))
    return model.to(device).eval(),b


@torch.inference_mode()
def shadow(model,meta,buffer,now):
    """Validated *observation* buffers only. Output is an unbounded proposal, not a driver packet."""
    x,s,valid,ref,_=observe(buffer,np.asarray([float(now)]),meta["hand_input"]=="last_cmd")
    if not valid[0] or not np.isfinite(s).all():
        raise ValueError("missing or stale observation")
    device=model.sm.device
    z=model(torch.from_numpy(x).to(device),torch.from_numpy(s).to(device))[0].cpu().numpy()
    if not np.isfinite(z).all():
        raise ValueError("nonfinite prediction")
    return ref[0,:7].copy(),z


def train(args):
    if args.epochs<1 or args.batch<1:
        raise ValueError("epochs/batch")
    torch.manual_seed(args.seed)
    tr,ds=read(args.data/"train",args.last_cmd)
    dv,val=read(args.data/"dev",args.last_cmd)
    check_split(tr,dv)
    meta={k:tr[0][k] for k in ("domain","hand_input","mapping")}
    meta.update(order=ORDER,dt=DT,h=H,seed=args.seed,schema="boat08-v1")
    model=BoatBC()
    if args.init:
        model,old=load(args.init)
        if old["hand_input"]!=meta["hand_input"] or old["mapping"]!=meta["mapping"]:
            raise ValueError("state or normalized channel semantics changed")
        if (old["domain"]=="synthetic")!=(meta["domain"]=="synthetic"):
            raise ValueError("synthetic fixture cannot initialize a task policy")
    else:
        model.set_scales(*ds.tensors[1:])
    model.to(args.device)
    optim=torch.optim.AdamW(model.parameters(),lr=args.lr,weight_decay=.001)
    train_batches=DataLoader(ds,batch_size=args.batch,shuffle=True)
    dev_batches=DataLoader(val,batch_size=args.batch)
    args.out.mkdir(parents=True,exist_ok=False)
    (args.out/"split.json").write_text(json.dumps(dict(train=tr,dev=dv,options=vars(args)),default=str))
    best=float("inf")
    for ep in range(1,args.epochs+1):
        model.train()
        for x,s,y in train_batches:
            pred=model(x.to(args.device),s.to(args.device))
            loss=objective(pred,y.to(args.device),model.ys)
            if not torch.isfinite(loss):
                raise ValueError("nonfinite loss")
            optim.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(),1.)
            optim.step()
        v=evaluate(model,dev_batches,args.device)
        if not np.isfinite(v["val"]):
            raise ValueError("nonfinite dev loss")
        line=json.dumps(dict(epoch=ep,**v))
        print(line,flush=True)
        with (args.out/"dev.jsonl").open("a",encoding="utf-8") as f:
            print(line,file=f)
        if v["val"]<best:
            best=v["val"]
            torch.save(dict(model=model.state_dict(),epoch=ep,metrics=v,**meta),args.out/"best.pt")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("data",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--init",type=Path)
    p.add_argument("--epochs",type=int,default=40)
    p.add_argument("--batch",type=int,default=64)
    p.add_argument("--seed",type=int,default=8)
    p.add_argument("--lr",type=float,default=3e-4)
    p.add_argument("--last-cmd",action="store_true")
    p.add_argument("--device",default="cuda" if torch.cuda.is_available() else "cpu")
    train(p.parse_args())
