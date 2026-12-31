"""Offline fit on full successful sim traces. Requires pre-action measured q, actual targets and initial RGB."""
from pathlib import Path
import argparse
import numpy as np
from primitive08 import fit, feature
from score08 import score


def prepare(files):
    seen=set()
    frames,commands,measured=[],[],[]
    for file in files:
        with np.load(file,allow_pickle=False) as log:
            if not score(log)["success"]:raise ValueError(f"{file} failed the task criteria")
            frame,obs,u=log["rgb"],log["obs"],log["u"]
            if len(log["time"])!=len(u)+1 or u.shape!=obs.shape or u.ndim!=2 or u.shape[1]!=13:
                raise ValueError(f"{file} check time, obs, u")
            if not np.isfinite(u).all() or not np.isfinite(obs).all():
                raise ValueError(f"{file} check nonfinite")
            seen.add(tuple(feature(frame)))
            frames.append(frame)
            measured.append(obs)
            commands.append(u)
    if len(seen)<4:raise ValueError("need at least four distinct training views")
    if len({a.shape for a in commands})!=1 or len({a.shape for a in frames})!=1:
        raise ValueError("use fixed-length tasks and one camera resolution")
    return np.stack(frames),np.stack(commands),np.stack(measured)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("demos",type=Path,nargs="+")
    args=p.parse_args()
    fit(*prepare(args.demos),args.output)
    print("fit",len(args.demos),"training demos")
