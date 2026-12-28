"""Audit fully paired, frozen-controller comparisons. Python standard library."""
import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(path):
    with Path(path).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def audit(plan, rows):
    regimes={"normal","shift","yaw","shift_yaw"}
    conditions={p["pair_id"]:(p["block"],p["regime"]) for p in plan}
    check(len(conditions)==len(plan)==16 and all(conditions),"Require 16 unique planned layouts")
    blocks={b for b,_ in conditions.values()}
    check(len(blocks)==4 and all(blocks) and
          set(conditions.values())=={(b,c) for b in blocks for c in regimes},"Need four complete blocks")
    groups={i:{} for i in conditions}
    common={}
    locked={}
    meta={}
    for r in rows:
        i,u,a=r["pair_id"],r["upstream"],r["residual"]
        check(i in groups and u in {"U0","U1"} and a in {"off","R1"},"Unexpected ID or arm")
        check((u,a) not in groups[i],"Duplicate arm "+i)
        check(conditions[i]==(r["block"],r["regime"]),"Plan mismatch "+i)
        for key in ("camera_id","base_id","track"):
            check(r[key].strip() and common.setdefault(key,r[key])==r[key],"Mixed "+key)
        check(r["camera_id"].startswith("under-"),"Use the under-wrist camera only")
        for key,tag in (("planner_id",u),("residual_id",a)):
            check(r[key].strip() and locked.setdefault((key,tag),r[key])==r[key],"Changed "+key)
        sig=(r["reset_id"],r["noise_id"],r["env_id"])
        check(all(s.strip() for s in sig) and meta.setdefault(i,sig)==sig,"Unpaired reset/noise/environment")
        mm=float(r["max_mm"])
        check(math.isfinite(mm) and r["collision"] in {"0","1"},"Check measurements")
        col=int(r["collision"])
        check(col==int(r["first_bad"]!="none"),"Check first_bad")
        for key in ("first_grip","first_bad"):
            check(r[key] in {"none","unknown"} or r[key].isdigit(),"Use tick, none or unknown")
        success=int(mm>=120 and not col)
        check(str(success)==r["clean"],"Check unrounded clean rule")
        if r["first_grip"]=="unknown":
            tag="unknown"
        elif r["first_grip"]=="none":
            tag="no_grip"
        else:
            tag="grip"
        groups[i][u,a]=(success,col,tag)
    check(all(len(g)==4 for g in groups.values()),"Missing arms")
    check(locked["planner_id","U0"]!=locked["planner_id","U1"],"Identical planner IDs")
    check(locked["residual_id","off"]=="off" and locked["residual_id","R1"]!="off","Bad residual IDs")
    out={"config":common,"groups":{}}
    for name in ["all"]+sorted(regimes):
        ids=[i for i in conditions if name=="all" or conditions[i][1]==name]
        result=out["groups"][name]={}
        for u in ("U0","U1"):
            b={i:groups[i][u,"off"] for i in ids}
            r={i:groups[i][u,"R1"] for i in ids}
            wins=[i for i in ids if r[i][0]>b[i][0]]
            losses=[i for i in ids if r[i][0]<b[i][0]]
            before=sum(v[0] for v in b.values())
            after=sum(v[0] for v in r.values())
            n=len(ids)
            result[u]=dict(n=n,off=before,on=after,wins=wins,losses=losses,both=before-len(losses),
                neither=n-before-len(wins),net_pp=100*(after-before)/n,
                rescue_rate=len(wins)/(n-before) if before<n else None,
                loss_rate=len(losses)/before if before else None,
                collision_off=sum(v[1] for v in b.values()),collision_on=sum(v[1] for v in r.values()),
                off_failure_grip=Counter(b[i][2] for i in ids if not b[i][0]),
                saved_by_off_grip=Counter(b[i][2] for i in wins))
        result["net_U1_minus_U0_pp"]=result["U1"]["net_pp"]-result["U0"]["net_pp"]
    return out


if __name__=="__main__":
    print(json.dumps(audit(read(sys.argv[1]),read(sys.argv[2])),ensure_ascii=False,indent=2))
