"""Validate and score X from run 006 v2. Python 3.10+, NumPy.
    python -B scoreX06.py exchange/from-ubuntu/006-direction/X
"""
import argparse
import json
import math
from pathlib import Path
from statistics import median
import numpy as np

from audit005 import HERE, read, sc, unique, check, delta, heading, angle, number
from axis06 import REFRESH, PUSH
from cross06 import MODES, tangent, constrain, set_command, TARGET_MM

CELLS = ("00","01","10","11")
PARTS = ("ref_raw","ref_in","base","cmd","palm")
PLAN = "pair_id anchor range nom_x_mm nom_y_mm seed scene cell yaw_deg command_deg".split()
EXTRA = ("arm rep q0_id noise_id reset_id track source axis_deg handle_x_mm handle_y_mm "
         "handle_z_mm image_id max_mm final_mm clean collision first_grip first_bad "
         "first_bad_pair min_pane_clr_mm peak_lat_force_N non_finite_count").split()
HEAD = PLAN+EXTRA


def validate(rows,trace):
    ids = unique(read(HERE/"cross.csv"),lambda r:r["pair_id"])
    anchors = sorted({p["anchor"] for p in ids.values()})
    check(len(anchors)==8 and len(ids)==32,"plan size")
    for a in anchors:
        ps = [p for p in ids.values() if p["anchor"]==a]
        amp = number(next(r["yaw_deg"] for r in ps if r["cell"]=="11"))
        check(abs(amp)==4.5 and {r["cell"] for r in ps}==set(CELLS),"cells")
        for p in ps:
            e,u = map(int,p["cell"])
            check(number(p["yaw_deg"])==e*amp and number(p["command_deg"])==u*amp,"factorial")
    ev = unique(rows,lambda r:(r["arm"],r["pair_id"]))
    keys = {(m,i) for m in MODES for i in ids}
    check(set(ev)==keys,"incomplete 96 or unknown row")
    resets,states,geoms = {},{},{}
    for (m,i),r in ev.items():
        check(all((r.get(k) or "").strip() for k in HEAD),f"empty field {m} {i}")
        for f in PLAN:
            if f in ("nom_x_mm","nom_y_mm","yaw_deg","command_deg"):
                check(abs(number(r[f])-number(ids[i][f]))<1e-6,f)
            else:
                check(r[f]==ids[i][f],f)
        check(r["track"]==sc.TRACK and r["rep"]=="1","configuration")
        z = r["q0_id"],r["noise_id"]
        check(states.setdefault(r["anchor"],z)==z,"initial hand/noise")
        reset = (r["reset_id"],r["image_id"],r["source"],r["axis_deg"],
                 r["handle_x_mm"],r["handle_y_mm"],r["handle_z_mm"])
        check(resets.setdefault(r["scene"],reset)==reset,"different frame/reset within scene")
        if r["source"]=="rgbd":
            h = [number(r[f"handle_{d}_mm"]) for d in "xyz"]
            yaw = number(r["axis_deg"])
            check(abs(yaw)<=6,"visual range")
            geoms[m,i]=(h,yaw)
        else:
            check(r["source"]=="fallback" and set(reset[3:])=={"none"},"fallback or truth leak")
            geoms[m,i]=None
        check(r["clean"] in ("0","1") and r["collision"] in ("0","1"),"flags")
        bad = sc.tick(r["first_bad"])
        sc.tick(r["first_grip"])
        check((bad is None)==(r["collision"]=="0")== (r["first_bad_pair"]=="none"),"event")
        check((r["clean"]=="1")== (bad is None and number(r["max_mm"])>=120),"clean")
        check(number(r["final_mm"])<=number(r["max_mm"])+1.e-5,"opening")
        number(r["min_pane_clr_mm"])
        check(number(r["peak_lat_force_N"])>=0 and int(r["non_finite_count"])==0,"force/nonfinite")
    check(len({v[0] for v in resets.values()})==16,"reset reuse")
    check(len({v[1] for v in states.values()})==8,"noise reuse")
    tr = unique(trace,lambda r:(r["arm"],r["pair_id"],int(r["tick"])))
    check(set(tr)=={(a,i,t) for a,i in keys for t in range(89)},"89 ticks required")
    for (m,i),r in ev.items():
        for start,end in zip(REFRESH,(*REFRESH[1:],89)):
            frame = [tr[m,i,t] for t in range(start,end)]
            check(all(int(f["replan_tick"])==start for f in frame),"refresh")
            def mat(name):
                return np.array([[number(f[f"{name}_{d}_mm"]) for d in "xyz"] for f in frame])
            origin = mat("origin")
            check(np.max(np.abs(origin-origin[0]))<.001,"changed pivot")
            raw,sent,base,cmd,_ = [mat(k) for k in PARTS]
            want = set_command(raw,start,number(r["command_deg"]))
            post = constrain(base,origin[0],start,m,geoms[m,i])
            check(np.max(np.abs(sent-want))<.01,f"command {m} {i} {start}")
            check(np.max(np.abs(cmd-post))<.01,f"output {m} {i} {start}")
    return ev,tr


def effects(cells,part,trace):
    """Require all four actual motions. Don't silently score a stopped hand as robust."""
    d = {k:delta(trace,r["pair_id"],64,part) for k,r in cells.items()}
    if min(math.hypot(*v) for v in d.values())<20:
        return None
    a,b,c,d1 = [heading(d[k]) for k in CELLS]
    amp = number(cells["11"]["yaw_deg"])
    return dict(env=(angle(c-a)+angle(d1-b))/(2*amp),
                command=(angle(b-a)+angle(d1-c))/(2*amp),
                interaction=angle(angle(d1-c)-angle(b-a))/amp)


def analyze(rows,trace):
    ev,tr = validate(rows,trace)
    tables = {m:{i:r for (arm,i),r in ev.items() if arm==m} for m in MODES}
    subsets = dict(mismatch=("01","10"),matched=("00","11"),**{k:(k,) for k in CELLS})
    ans = dict(rows=len(rows),anchors=8,arms={},paired={})
    for m,table in tables.items():
        t = {(i,b):r for (arm,i,b),r in tr.items() if arm==m}
        res = ans["arms"][m] = {"outcomes":{},"direction":{}}
        for name,choose in subsets.items():
            g = [r for r in table.values() if r["cell"] in choose]
            side,adv = [],[]
            dist={34:[],74:[]}
            for r in g:
                v = delta(t,r["pair_id"],64)
                u = tangent(number(r["yaw_deg"]))
                side.append(abs(float(-v[0]*u[1]+v[1]*u[0])))
                adv.append(float(v@u))
                if r["source"]=="rgbd":
                    tx,ty=tangent(number(r["axis_deg"]))
                    for k in dist:
                        step=t[r["pair_id"],k]
                        x,y=[number(step[f"palm_{d}_mm"])-number(r[f"handle_{d}_mm"]) for d in "xy"]
                        dist[k].append(abs(float(-x*ty+y*tx)-TARGET_MM))
            res["outcomes"][name]=dict(sc.counts(g),
                fallbacks=sum(r["source"]=="fallback" for r in g),
                early_hits=sum(sc.tick(r["first_bad"]) is not None and sc.tick(r["first_bad"])<34 for r in g),
                proxy_n=len(dist[34]),
                abs_proxy_mm={str(k):median(vals) if vals else None for k,vals in dist.items()},
                abs_lateral_mm=median(side),forward_mm=median(adv),
                median_max_mm=median(number(r["max_mm"]) for r in g),
                median_min_clearance_mm=median(number(r["min_pane_clr_mm"]) for r in g),
                median_peak_lateral_N=median(number(r["peak_lat_force_N"]) for r in g))
        for part in ("base","cmd","palm"):
            per = {}
            for a in sorted({r["anchor"] for r in table.values()}):
                cells={r["cell"]:r for r in table.values() if r["anchor"]==a}
                per[a]=effects(cells,part,t)
            good=[v for v in per.values() if v is not None]
            res["direction"][part]=dict(n=len(good),per_anchor=per,medians={
                k:median(v[k] for v in good) if good else None for k in ("env","command","interaction")})
        # Audit absolute heading in the actual sent segment, not across replans.
        errors=[]
        for i,r in table.items():
            for b,length in PUSH.items():
                v=delta(t,i,b+length-1,"ref_in",b)
                if math.hypot(*v)>=5.:
                    errors.append(abs(angle(heading(v)-number(r["command_deg"]))))
        res["sent_audit"]=dict(total=160,usable=len(errors),
            within_1deg=sum(x<=1 for x in errors),max_error_deg=max(errors,default=None))
    for new,old in (("axis","plain"),("band","axis"),("band","plain")):
        dst=ans["paired"][new+"_minus_"+old]={}
        for name,choose in subsets.items():
            a,b=[{i:r for i,r in tables[m].items() if r["cell"] in choose} for m in (old,new)]
            dst[name]=sc.diff(a,b)
            dst[name]["early_divergence"]=[i for i in sorted(a) if any(
                (sc.tick(b[i][key])!=sc.tick(a[i][key])) and
                any(sc.tick(row[i][key]) is not None and sc.tick(row[i][key])<34 for row in (a,b))
                for key in ("first_grip","first_bad"))]
    return ans


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("folder",type=Path)
    folder=cli.parse_args().folder
    print(json.dumps(analyze(read(folder/"rollouts.csv"),read(folder/"trace.csv")),indent=2,allow_nan=False))
