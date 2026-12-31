"""Diagnostic interventions on the existing confirmation layouts, no retraining."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import argparse
import csv
import numpy as np
from width08 import SETS
from bench08 import Rig, mj, Primitive, trial


def block(args):
    assets,out,k,width=args
    model=Primitive(out/"fit.npz")
    rows=[]
    with np.load(out/"train_expert_w1_0.npz") as src:
        close48=src["u"][:,7:]
    for tag in ("camera","friction","fixed48"):
        rig=Rig(assets,width)
        if tag=="camera":rig.m.cam_pos[0,1]+=.005
        if tag=="friction":
            for j,name in enumerate(rig.gnames):
                if name.startswith(("tray","right_")):rig.m.geom_friction[j,0]=.5
        with mj.Renderer(rig.m,height=240,width=320) as rdr:
            for i,offset in enumerate(SETS["confirm"][1]):
                if tag=="fixed48":
                    with np.load(out/f"confirm_learned_w{k}_{i}.npz") as src:
                        compare=src["u"].copy()
                    compare[:,7:]=close48[np.minimum(np.arange(len(compare)),len(close48)-1)]
                    result,data=trial(rig,rdr,offset,"swap",comparison=compare)
                    assert np.array_equal(data["u"][:,:7],compare[:,:7])
                else:
                    result,data=trial(rig,rdr,offset,"learned",model)
                key=f"diag_{tag}_w{k}_{i}"
                with (out/(key+".npz")).open("xb") as f:np.savez_compressed(f,**data)
                rows.append(dict(id=key,width_mm=width,dx=offset[0],dy=offset[1],yaw=offset[2],mode=tag,**result))
    return rows


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("assets",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--jobs",type=int,default=2)
    a=p.parse_args()
    with (a.out/"diag.csv").open("x",newline="") as log, ProcessPoolExecutor(a.jobs) as pool:
        for rows in pool.map(block,[(a.assets,a.out,k,w) for k,w in enumerate(SETS["confirm"][0])]):
            wr=csv.DictWriter(log,list(rows[0]))
            if log.tell()==0:wr.writeheader()
            wr.writerows(rows)
            log.flush()
            print(rows[0]["width_mm"],[(s["mode"],int(s["success"]),round(s["final_error_mm"],2)) for s in rows])
