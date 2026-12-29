"""Recompute the principal observations from the archived 004 tables."""
from collections import Counter
import argparse
import json
import math
import statistics
from pathlib import Path
from score05 import read, counts, diff, check, HERE


def audit(root):
    e = read(root / "E/rollouts.csv")
    check(len(e)==416, "incomplete E archive")
    for row in e:
        row["anchor"] = row["block"]  # 004 groups layouts into sign blocks
    def arm(up="U1", policy="off", seed="-"):
        out = {r["pair_id"]:r for r in e if (r["upstream"], r["residual"], r["train_seed"])
               == (up,policy,str(seed))}
        check(len(out) == 32, "missing E group")
        return out
    def compare(u):
        a,b = arm(u),arm(u,"R1")
        return diff(a,b)
    base = arm()
    directions = {}
    for key, sign in [("positive",1),("negative",-1)]:
        sel = [r for r in base.values() if sign*float(r["bal_yaw_deg"])>4]
        directions[key] = counts(sel)
    new = {}
    for s in [401,409]:
        tried = arm("U1","Rnew",s)
        new[s] = dict(outcomes=counts(tried.values()), vs_off=diff(base,tried),
                      vs_R0=diff(arm("U1","R0",s),tried),
                      prevented_collisions_to_miss=sorted(
                          i for i,r in tried.items() if base[i]["collision"]=="1"
                          and r["collision"]=="0" and r["first_grip"]=="none"))
    wrist, cases = {}, {}
    for stage,prefix,unit,factor in (("D","palm_","_mm",1.),("F","wrist_","_m",1000.)):
        tr = read(root / stage / "trace.csv")
        x = {(r["pair_id"],r["residual"]):
             [float(r[prefix+k+unit])*factor for k in "xyz"] for r in tr if r["tick"]=="24"}
        wrist[stage] = {i:math.dist(x[i,"off"],x[i,"R1"]) for i,r in x if r=="off"}
        check(len(wrist[stage]) == 16, "missing traces")
        cases[stage] = dict(Counter("front" if "front_glass" in v["first_bad_pair"]
                                    else "pane" if "pane" in v["first_bad_pair"] else "other"
                                    for v in read(root/stage/"rollouts.csv")
                                    if v["residual"]=="R1" and v["collision"]=="1"))
    out = dict(legacy_U0=compare("U0"), legacy_U1=compare("U1"),
               U1_off=counts(base.values()), U1_off_large_yaw=directions, U1_Rnew=new,
               first_hit=cases, mean_wrist_gap_mm_tick24={
                   stage:statistics.mean(vals.values()) for stage,vals in wrist.items()},
               reduced_at_24=sum(v<wrist["D"][i] for i,v in wrist["F"].items()))
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root", type=Path, nargs="?",
                   default=HERE.parents[1]/"from-ubuntu"/"004-residual")
    print(json.dumps(audit(p.parse_args().root),indent=2))
