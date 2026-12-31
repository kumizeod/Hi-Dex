"""Read-only shadow on a saved episode. Does not publish commands."""
import argparse
import json
import numpy as np
import torch
from scipy.spatial.transform import Rotation
from boat_data import DT, H, validate, observe, previous, targets
from policy08 import load, shadow


def replay(checkpoint,path,device="cpu"):
    net,meta=load(checkpoint,device)
    with np.load(path,allow_pickle=False) as src:
        d=dict(src)
    if str(d["mapping"])!=meta["mapping"]:
        raise ValueError("mapping mismatch")
    if (meta["domain"]=="synthetic")!=(str(d["domain"])=="synthetic"):
        raise ValueError("test weights and robot data cannot be combined")
    use_last=meta["hand_input"]=="last_cmd"
    validate(d,use_last)
    keys=["arm","rgb","hand_cmd","arm_cmd"]+([] if use_last else ["hand"])
    start=max(d["r_"+k][0] for k in keys)
    stop=min(d["r_"+k][-1] for k in keys)
    t=start+np.arange(2,int(np.floor((stop-start)/DT+1e-8))-H+1)*DT
    if len(t)==0:
        raise ValueError("short episode")
    _,_,ok,ref,_=observe(d,t,use_last)
    gt,valid=targets(d,t,ref)
    last,good,_=previous(d,"hand_cmd",t)
    keep=ok&valid&good
    if not keep.any():
        raise ValueError("no complete windows")
    # The model has no access to future commands. Use only sensor streams and,
    # in the fallback, the most recent available hand command.
    obskeys=["arm","rgb","hand_cmd" if use_last else "hand"]
    buf={prefix+k:d[prefix+k] for prefix in ("","t_","r_") for k in obskeys}
    z=np.stack([shadow(net,meta,buf,now)[1] for now in t[keep]])
    gt=gt[keep]
    hold=d["hand_cmd"][last[keep],:3]
    result=dict(used=int(keep.sum()),total=len(t),source=meta["domain"],target=str(d["domain"]),
                oob_fraction=float(np.mean((z[:,:,6:]<0)|(z[:,:,6:]>1))))
    for k in (0,H-1):
        diff=z[:,k]-gt[:,k]
        rot=Rotation.from_rotvec(z[:,k,3:6])*Rotation.from_rotvec(gt[:,k,3:6]).inv()
        moves=np.max(abs(gt[:,k,6:9]-hold),axis=-1)>=.03
        result[str(round((k+1)*DT*1000))+"ms"]=dict(
            xyz_mm_p95=float(np.percentile(np.linalg.norm(diff[:,:3],axis=1),95)),
            angle_deg_p95=float(np.percentile(np.rad2deg(rot.magnitude()),95)),
            thumb_index_mae=float(abs(diff[:,6:9]).mean()),moving_ticks=int(moves.sum()),
            moving_mae=float(abs(diff[moves,6:9]).mean()) if moves.any() else None,
            hold_mae=float(abs(gt[moves,k,6:9]-hold[moves]).mean()) if moves.any() else None)
    return result


if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("model")
    a.add_argument("logs",nargs="+")
    a.add_argument("--device",default="cpu")
    args=a.parse_args()
    if args.device=="cpu":
        torch.set_num_threads(2)
    for f in args.logs:
        print(json.dumps(dict(file=f,**replay(args.model,f,args.device))))
