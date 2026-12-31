"""Check traces against their csv, reproduce learned commands from RGB & q only."""
import argparse
import csv
from pathlib import Path
import numpy as np
from primitive08 import Primitive
from score08 import score


def check(folder,stages):
    net=Primitive(folder/"fit.npz")
    n=0
    for stage in stages:
        with (folder/(stage+".csv")).open() as f:rows=list(csv.DictReader(f))
        if not rows or len({r["id"] for r in rows})!=len(rows):raise ValueError(stage)
        for r in rows:
            p=folder/(r["id"]+".npz")
            with np.load(p,allow_pickle=False) as d:
                res=score(d)
                for k,v in res.items():
                    if isinstance(v,bool):
                        if str(v)!=r[k]:raise ValueError((p,k))
                    elif abs(v-float(r[k]))>1e-6:raise ValueError((p,k))
                u=d["u"]
                if len(u)!=len(d["time"])-1 or u.shape!=d["obs"].shape or not np.isfinite(u).all():
                    raise ValueError((p,"length or data"))
                if r["mode"] in ("learned","camera","friction") and not r["error"]:
                    net.reset(d["rgb"])
                    pred=np.stack([net.step(q) for q in d["obs"]])
                    np.testing.assert_allclose(pred,u,atol=1e-10,rtol=0)
                    if net.waits!=int(r["waits"]):raise ValueError((p,"waits"))
                if r["mode"] in ("nominal","tight","fixed48"):
                    name=p.stem.replace("diag_","confirm_").replace("_"+r["mode"]+"_","_learned_")
                    with np.load(folder/(name+".npz"),allow_pickle=False) as ref:
                        np.testing.assert_array_equal(ref["rgb"],d["rgb"])
                        np.testing.assert_array_equal(ref["u"][:,:7],u[:,:7])
                n+=1
        for mode in sorted({r["mode"] for r in rows}):
            group=[r for r in rows if r["mode"]==mode]
            print(stage,mode,sum(r["success"]=="True" for r in group),"/",len(group),
                  "mean_err_mm",round(np.mean([float(r["final_error_mm"]) for r in group]),3))
    print("verified traces",n)


if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("folder",type=Path)
    a.add_argument("stages",nargs="+")
    args=a.parse_args()
    check(args.folder,args.stages)
