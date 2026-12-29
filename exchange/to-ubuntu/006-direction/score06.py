"""006 Stage C. Validate all 192 rows, then score matched layouts and anchors."""
from statistics import median
import argparse
import json
import math
from pathlib import Path
from audit005 import HERE, sc, check, read, number, unique, predictions, follow, timing, delta
from axis06 import ARMS, REFRESH

EXTRA = "axis_deg applied_deg non_finite_count".split()
HEAD = sc.HEAD + EXTRA
PARTS = ["ref_raw","ref_in","base","cmd","palm"]


def validate(rows, traces):
    plans = read(HERE/"pairs.csv")
    ids = sc.plan_for("H",[dict(r,stage="H") for r in plans])
    expected = {(a,i) for a in ARMS for i in ids}
    ev = unique(rows, lambda r:(r["arm"],r["pair_id"]))
    check(set(ev)==expected,"missing/extra rollouts")
    q0s, resets, sources = {},{},{}
    for (a,i),r in ev.items():
        check(all((r.get(k) or "").strip() for k in HEAD),"missing field")
        check(r["stage"]=="C" and r["rep"]=="1" and r["track"]==sc.TRACK,"track")
        p = ids[i]
        for k in sc.LAYOUT[1:]:
            if k in ("nom_x_mm","nom_y_mm","yaw_deg"):
                check(abs(number(p[k])-number(r[k]))<1e-6,k)
            else:
                check(p[k]==r[k],k)
        qn = (r["q0_id"],r["noise_id"])
        check(q0s.setdefault(p["anchor"],qn)==qn,"q0/noise mismatch")
        check(resets.setdefault(i,r["reset_id"])==r["reset_id"],"reset mismatch")
        check(r["source"] in ("rgbd","fallback"),"use visual estimate or fallback only")
        if r["source"]=="fallback":
            check(r["axis_deg"]=="none","fallback axis")
            yaw = 0.
        else:
            yaw = number(r["axis_deg"])
            check(abs(yaw)<=6,"axis range")
        check(sources.setdefault(i,(r["source"],yaw))==(r["source"],yaw),"different snapshot")
        expected_angle = yaw*{"off":0,"pre":1,"post":1,"reverse":-1}[a]
        check(abs(number(r["applied_deg"])-expected_angle)<1.e-5,"wrong intervention")
        check(int(r["non_finite_count"])==0,"nonfinite")
        check(r["clean"] in ("0","1") and r["collision"] in ("0","1"),"flags")
        bad = sc.tick(r["first_bad"])
        sc.tick(r["first_grip"])
        check((bad is None)==(r["collision"]=="0")== (r["first_bad_pair"]=="none"),"event")
        m = number(r["max_mm"])
        check(number(r["final_mm"])<=m+1.e-5,"max")
        check((r["clean"]=="1")== (m>=120 and bad is None),"clean")
    check(len(set(resets.values()))==48 and len({v[1] for v in q0s.values()})==16,"reused ids")
    tr = unique(traces, lambda r:(r["arm"],r["pair_id"],int(r["tick"])))
    check(set(tr)=={(a,i,t) for a,i in expected for t in range(89)},"need 89 ticks per arm/layout")
    for (a,i,t),r in tr.items():
        for k in ("anchor","pair_id","rep"):
            check(r[k]==ev[a,i][k],k)
        check(abs(number(r["yaw_deg"])-number(ids[i]["yaw_deg"]))<1e-6,"trace yaw")
        for part in PARTS:
            for d in "xyz":
                number(r[f"{part}_{d}_mm"])
        refresh = max(k for k in REFRESH if k <= t)
        check(int(r["replan_tick"])==refresh,"refresh alignment")
        origin = [number(tr[a,i,refresh][f"origin_{d}_mm"]) for d in "xy"]
        for x,y,active in [("ref_raw","ref_in","pre"),("base","cmd","post")]:
            allowed = ((a==active or (a=="reverse" and active=="post"))
                       and 34<=t<78 and number(ev[a,i]["applied_deg"])!=0)
            for d in "z" if allowed else "xyz":
                check(abs(number(r[f"{x}_{d}_mm"])-number(r[f"{y}_{d}_mm"]))<=1.e-4,
                      f"unintended position edit {a} {i} {t} {x} {d}")
            if allowed:
                angle = math.radians(number(ev[a,i]["applied_deg"]))
                dx,dy = [number(r[f"{x}_{d}_mm"])-o for d,o in zip("xy",origin)]
                pred = (math.cos(angle)*dx-math.sin(angle)*dy, math.sin(angle)*dx+math.cos(angle)*dy)
                check(all(abs(number(r[f"{y}_{d}_mm"])-o-v)<.01
                          for d,o,v in zip("xy",origin,pred)), f"incorrect rotation {a} {i} {t}")
    return ev,tr


def analyze(rows, traces):
    ev,tr = validate(rows,traces)
    out = {"n":len(rows),"anchors":16,"arms":{},"paired":{}}
    tables = {a:{i:r for (arm,i),r in ev.items() if arm==a} for a in ARMS}
    for a,e in tables.items():
        t = {(i,b):v for (arm,i,b),v in tr.items() if arm==a}
        large = [i for i in e if not i.endswith("b0")]
        errors,advance = [],[]
        for i in large:
            v = delta(t,i,64)
            theta = math.radians(number(e[i]["yaw_deg"]))
            errors.append(abs(-math.cos(theta)*v[0]-math.sin(theta)*v[1]))
            advance.append(-math.sin(theta)*v[0]+math.cos(theta)*v[1])
        def k(part):
            valid = {i:r for i,r in e.items() if all(math.hypot(*delta(t,r["anchor"]+tail,64,part))>=20
                                                       for tail in ("bm","bp"))}
            return follow(valid,t,[part])
        out["arms"][a]=dict(large=sc.counts(e[i] for i in large),
             zero=sc.counts(e[i] for i in e if i.endswith("b0")), by_sign=timing(e),
             fallback=sum(r["source"]=="fallback" for r in e.values()),
             early_large_hits=sum(sc.tick(e[i]["first_bad"]) is not None and
                                  sc.tick(e[i]["first_bad"])<34 for i in large),
             follow_34_64={part:k(part) for part in PARTS},
             cross_mm_34_64=median(errors), forward_mm_34_64=median(advance),
             predicted_34_74=predictions(e,t,74)["all"])
    for new,old in [("post","off"),("pre","off"),("post","pre"),("post","reverse")]:
        diffs = out["paired"][new+"_minus_"+old] = {}
        for name,tails in [("large",("bm","bp")),("zero",("b0",)),("bm",("bm",)),("bp",("bp",))]:
            left,right = [{i:r for i,r in tables[k].items() if i.endswith(tails)} for k in (old,new)]
            diff = sc.diff(left,right)
            diff["nonzero_anchor_counts"] = {key:sum(sign*n>0 for n in diff["per_anchor"].values())
                                             for key,sign in (("better",1),("worse",-1))}
            diff["missteps_changed_before_34"] = [i for i in sorted(left) if
                sc.tick(left[i]["first_bad"]) != sc.tick(right[i]["first_bad"])
                and any(sc.tick(r[i]["first_bad"]) is not None and sc.tick(r[i]["first_bad"])<34
                        for r in (left,right))]
            diffs[name] = diff
    return out


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder",type=Path)
    folder = cli.parse_args().folder
    print(json.dumps(analyze(read(folder/"rollouts.csv"),read(folder/"trace.csv")),indent=2,allow_nan=False))
