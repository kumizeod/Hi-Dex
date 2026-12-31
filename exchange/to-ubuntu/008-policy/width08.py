"""Disjoint-width experiment. No width or object state is provided to the learner."""
from concurrent.futures import ProcessPoolExecutor
import argparse
import csv
from pathlib import Path
from bench08 import Rig,mj,trial,Primitive,fit
import numpy as np
from bench08 import expert,OPEN, CLOSE
from mj08 import GOAL,rotation


def by_width(rig,offset):
    u=expert(rig,offset)
    delta=(57.3-rig.width_mm)/158
    u[:,8:10]+=np.clip((u[:,9:10]-OPEN[2])/(CLOSE[2]-OPEN[2]),0,1)*delta
    return u


def seated(rig,offset):
    # Training demonstration only. Settle the palm 0.35 mm lower as the
    # supporting contact is established. All test commands come from fit.npz.
    u=by_width(rig,offset)
    q=u[120,:7]
    settle=rig.ik(GOAL+[-.052,-.028,.11465],rotation(),q)-q
    t=np.arange(len(u))
    u[:,:7]+=np.interp(t,[109,120,136,146],[0.,1.,1.,0.])[:,None]*settle
    return u


SETS={
    "train":((40,48,57.3,66,72),[(0,0,0),(-8,-7,-4),(-8,7,4),(8,-7,4),(8,7,-4),(0,0,5),(0,0,-5)]),
    "dev":((45,62),[(0,0,1),(-4,4,-2)]),
    "test":((43,52,61,69),[(1,2,-1),(-6,-5,3),(6,-4,-3),(-4,6,2)]),
    "confirm":((42,51,60,68),[(-1,1,0),(5,-6,2),(-5,4,-3),(6,4,3)]),
    "shift":((42,51,60,68),[(-1,1,0),(5,-6,2),(-5,4,-3),(6,4,3)])
}


def block(args):
    assets,out,stage,k,width,layouts,version=args
    rig=Rig(assets,width)
    if stage=="shift":
        # Post-fit sensitivity test on the same confirmation layouts.
        rig.m.cam_pos[0,1]+=.005
        for j,name in enumerate(rig.gnames):
            if name.startswith(("tray","right_")):
                rig.m.geom_friction[j,0]=.5
    learned=None if stage=="train" else Primitive(out/"fit.npz")
    result=[]
    with mj.Renderer(rig.m,height=240,width=320) as renderer:
        for i,offset in enumerate(layouts):
            def save(mode,s,data):
                tag=f"{stage}_{mode}_w{k}_{i}"
                with (out/(tag+".npz")).open("xb") as f:
                    np.savez_compressed(f,**data)
                result.append(dict(id=tag,width_mm=width,dx=offset[0],dy=offset[1],yaw=offset[2],
                                   mode=mode,thumb_close=float(data["u"][60,8]),
                                   index_close=float(data["u"][60,9]),**s))
            if stage=="train":
                s,data=trial(rig,renderer,offset,"expert",teacher=seated if version==2 else by_width)
                save("expert",s,data)
                continue
            s,data=trial(rig,renderer,offset,"learned",learned)
            save("learned",s,data)
            # Both interventions get EXACTLY the learned arm commands. Change the
            # six hand targets only, including in cases where the learned run fails.
            for mode,w in (("nominal",2),("tight",0)):
                with np.load(out/f"train_expert_w{w}_0.npz") as f:
                    template=f["u"][:,7:]
                comparison=data["u"].copy()
                comparison[:,7:]=template[np.minimum(np.arange(len(comparison)),len(template)-1)]
                s0,record=trial(rig,renderer,offset,"swap",comparison=comparison)
                assert np.array_equal(data["u"][:,:7],record["u"][:,:7])
                save(mode,s0,record)
    return result


def run(assets,out,stage,jobs,version):
    widths,cases=SETS[stage]
    out.mkdir(parents=True,exist_ok=True)
    ver=out/"version.txt"
    if stage=="train":
        with ver.open("x") as f:print(version,file=f)
    elif int(ver.read_text())!=version:
        raise ValueError("mismatched run version")
    with (out/(stage+".csv")).open("x",newline="") as log:
        rows=[]
        with ProcessPoolExecutor(jobs) as pool:
            for group in pool.map(block,[(assets,out,stage,i,w,cases,version) for i,w in enumerate(widths)]):
                writer=csv.DictWriter(log,list(group[0]))
                if not rows:writer.writeheader()
                writer.writerows(group)
                rows.extend(group)
                log.flush()
                print(group[0]["width_mm"],[(r["mode"],int(r["success"]),round(r["peak_point_normal_N"],1)) for r in group],flush=True)
    if stage=="train":
        episodes=[]
        for row in rows:
            if row["success"]:
                with np.load(out/(row["id"]+".npz")) as x:
                    episodes.append((x["rgb"],x["u"],x["obs"]))
        fit(*map(np.stack,zip(*episodes)),out/"fit.npz")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("assets",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("stage",choices=list(SETS))
    p.add_argument("--jobs",type=int,default=2)
    p.add_argument("--version",type=int,choices=[1,2],default=2)
    a=p.parse_args()
    run(a.assets,a.out,a.stage,a.jobs,a.version)
