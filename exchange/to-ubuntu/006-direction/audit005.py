"""Re-score Y/H and test two displacement predictions. No simulator needed."""
from pathlib import Path
from statistics import median
from collections import Counter
import argparse
import json
import math
import sys

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "005-rail"
sys.path.insert(0, str(OLD))
import score05 as sc

read, number, check = sc.read, sc.number, sc.check


def unique(rows, key):
    result = {}
    for r in rows:
        k = key(r)
        check(k not in result, f"duplicate {k}")
        result[k] = r
    return result


def delta(trace, i, end=74, part="palm", start=34):
    a, b = trace[i, start], trace[i, end]
    return tuple(number(b[f"{part}_{k}_mm"])-number(a[f"{part}_{k}_mm"]) for k in "xy")


def heading(v):
    check(math.hypot(*v) > 1e-6, "undefined heading")
    return math.degrees(math.atan2(-v[0], v[1]))


def angle(x):
    return (x+180) % 360-180


def rotate(v, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return c*v[0]-s*v[1], s*v[0]+c*v[1]


def unhit(r, end):
    b = sc.tick(r["first_bad"])
    return b is None or b > end


def predictions(events, trace, end, pivot="b"):
    """Each sign shares the same anchor's zero-yaw control. Not independent."""
    records = []
    for i, r in sorted(events.items()):
        if i[-2:] not in (pivot+"m", pivot+"p"):
            continue
        zero = r["anchor"]+"b0"
        v0, v = delta(trace, zero, end), delta(trace, i, end)
        v1 = rotate(v0, number(r["yaw_deg"]))
        records.append((math.dist(v, v0), math.dist(v, v1),
                        unhit(r, end) and unhit(events[zero], end)))

    def stats(a):
        return dict(n=len(a), closer_to_original=sum(x < y for x, y, _ in a),
                    original_mm=median(x for x, _, _ in a) if a else None,
                    rotated_mm=median(y for _, y, _ in a) if a else None)

    return dict(all=stats(records), neither_hit_through_end=stats([x for x in records if x[2]]))


def follow(events, trace, parts, end=64, no_hits=False):
    gains = {part: [] for part in parts}
    for zero, r in sorted(events.items()):
        if not zero.endswith("b0"):
            continue
        m, p = r["anchor"]+"bm", r["anchor"]+"bp"
        if no_hits and not all(unhit(events[i], end) for i in [zero, m, p]):
            continue
        span = number(events[p]["yaw_deg"])-number(events[m]["yaw_deg"])
        check(span > 0, "yaw span")
        for part in parts:
            diff = heading(delta(trace, p, end, part))-heading(delta(trace, m, end, part))
            gains[part].append(angle(diff)/span)
    return dict(anchors=len(gains[parts[0]]),
                median_K={k: median(v) if v else None for k,v in gains.items()})


def timing(events):
    out = {}
    for tail in ("bm","bp"):
        rows = [r for i,r in events.items() if i.endswith(tail)]
        hits = [r for r in rows if sc.tick(r["first_bad"]) is not None]
        def when(r):
            g, b = sc.tick(r["first_grip"]), sc.tick(r["first_bad"])
            return "no_grip" if g is None else "before" if b < g else "after" if b > g else "same"
        ticks = [sc.tick(r["first_bad"]) for r in hits]
        out[tail] = dict(sc.counts(rows), first_bad_relative_to_grip=dict(Counter(map(when,hits))),
                         first_bad_range=[min(ticks),max(ticks)] if ticks else None)
    return out


def audit(folder):
    plan = read(OLD/"pairs.csv")
    out = {}
    for stage in ("Y","H"):
        d = folder/stage
        rows = read(d/"rollouts.csv")
        scored = sc.analyze(stage, plan, rows)
        check(scored == json.loads((d/"result.json").read_bytes()), stage+" score changed")
        key = lambda r: (r["arm"],r["rep"],r["pair_id"])
        ev = unique(read(d/"events.csv"), key)
        tr = unique(read(d/"trace.csv"), lambda r: key(r)+(int(r["tick"]),))
        check(set(ev) == set(map(key, rows)) == {k[:3] for k in tr}, stage+" joins")
        for r in rows:
            check(all(ev[key(r)][f] == r[f] for f in
                      ("clean","first_grip","collision","first_bad","first_bad_pair")), key(r))
            check(abs(number(ev[key(r)]["max_mm"])-number(r["max_mm"])) < .00011, "opening")
        out[stage] = {"verified":len(rows)}
        groups = sc.validate(stage, plan, rows)
        for (arm, rep), e in groups.items():
            t = {(i,b):v for (a,r,i,b),v in tr.items() if a == arm and r == rep}
            for (i,b),v in t.items():
                check(v["anchor"] == e[i]["anchor"] and
                      abs(number(v["yaw_deg"])-number(e[i]["yaw_deg"])) < 1e-6, "trace mismatch")
            if stage == "Y":
                out[stage]["rep"+rep] = {k:predictions(e,t,74,k)["all"] for k in ("b","h")}
                continue
            parts = ["ref_raw","ref_proj","base","palm"]
            summary = dict(clean=sum(int(r["clean"]) for r in e.values()),
                           by_sign=timing(e), follow=follow(e,t,parts),
                           unhit_triples=follow(e,t,parts,no_hits=True),
                           windows={str(b):predictions(e,t,b) for b in (44,64,74)})
            summary["median_heading_34_74_deg"] = {
                k:median(heading(delta(t,i)) for i in e if i.endswith(k))
                for k in ("bm","b0","bp")}
            out[stage][arm] = summary
        if stage == "H":
            rgb, oracle, off = [groups[k,"1"] for k in ("rgbd","oracle","off")]
            out[stage]["same_rgbd_oracle_clean"] = sum(rgb[i]["clean"]==oracle[i]["clean"] for i in rgb)
            out[stage]["rgbd_off_flips_mm"] = {i:[number(off[i]["max_mm"]),number(rgb[i]["max_mm"])]
                                               for i in off if rgb[i]["clean"]!=off[i]["clean"]}
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("archive", type=Path, nargs="?", default=HERE.parents[1]/"from-ubuntu"/"005-rail")
    print(json.dumps(audit(cli.parse_args().archive), indent=2, allow_nan=False))
