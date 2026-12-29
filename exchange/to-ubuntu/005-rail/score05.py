"""Paired analysis for 005. Only the standard library is needed for scoring."""
from pathlib import Path
from collections import Counter
import argparse
import csv
import json
import math

HERE = Path(__file__).resolve().parent
ARMS = ("off", "nominal", "rgbd", "oracle")
LAYOUT = "stage pair_id anchor range nom_x_mm nom_y_mm pivot yaw_deg seed".split()
HEAD = LAYOUT + (" arm rep q0_id noise_id reset_id track source max_mm final_mm "
                 "clean collision first_grip first_bad first_bad_pair").split()
TRACK = "under-proto01__base-3facdb7d__u1-94679413"


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f)
        check(len(rows.fieldnames) == len(set(rows.fieldnames)), "duplicate columns")
        return list(rows)


def number(v):
    n = float(v)
    check(math.isfinite(n), "nonfinite value")
    return n


def tick(t):
    if t == "none":
        return None
    v = int(t)
    check(0 <= v < 89, "event outside episode")
    return v


def outcome(r):
    if int(r["collision"]):
        return "collision"
    if int(r["clean"]):
        return "success"
    return "short_contact" if tick(r["first_grip"]) is not None else "short_no_contact"


def counts(rows):
    rows = list(rows)
    return dict(n=len(rows), **{k:sum(outcome(r) == k for r in rows)
                for k in ("success","collision","short_contact","short_no_contact")},
                never_gripped=sum(tick(r["first_grip"]) is None for r in rows),
                reached=sum(number(r["max_mm"]) >= 120 for r in rows))


def diff(left, right):
    check(set(left) == set(right) and left, "not paired")
    w, d, per_anchor = [], [], Counter()
    for i, old in left.items():
        delta = int(right[i]["clean"]) - int(old["clean"])
        per_anchor[old["anchor"]] += delta
        if delta:
            (w if delta > 0 else d).append(i)
    a, b = counts(left.values()), counts(right.values())
    return dict(n=len(left), wins=sorted(w), losses=sorted(d),
                W=len(w), D=len(d), net_pp=100*(len(w)-len(d))/len(left),
                per_anchor=dict(sorted(per_anchor.items())),
                collision_delta=b["collision"]-a["collision"],
                never_gripped_delta=b["never_gripped"]-a["never_gripped"],
                reached_delta=b["reached"]-a["reached"])


def plan_for(stage, plan):
    check(stage in ("Y","H"), "stage")
    picked = [p for p in plan if p["stage"] == stage]
    ids = {p["pair_id"]:p for p in picked}
    anchors = {p["anchor"] for p in picked}
    check(len(ids) == len(picked) == (40 if stage == "Y" else 48), "plan size")
    check(len(anchors) == (8 if stage == "Y" else 16), "anchor count")
    check(len({p["seed"] for p in picked}) == len(anchors), "seed count")
    for a in anchors:
        ps = [p for p in picked if p["anchor"] == a]
        check(len({tuple(p[k] for k in ("seed","nom_x_mm","nom_y_mm","range"))
                   for p in ps}) == 1, f"mixed anchor {a}")
        check(number(ids[a+"b0"]["yaw_deg"]) == 0, f"zero yaw {a}")
        amp = number(ids[a+"bp"]["yaw_deg"])
        check(4 <= amp <= 5, "unexpected yaw")
        for k in (("b","h") if stage == "Y" else ("b",)):
            for sign, tail in ((1,"p"),(-1,"m")):
                p = ids[a+k+tail]
                check(p["pivot"] == ("body" if k == "b" else "handle")
                      and p["anchor"] == a and number(p["yaw_deg"]) == sign*amp,
                      f"sign mismatch {a}")
    return ids


def validate(stage, plan, rows):
    ids = plan_for(stage, plan)
    arms = ("off",) if stage == "Y" else ARMS
    reps = ("1","2") if stage == "Y" else ("1",)
    groups = {(arm, rep):{} for arm in arms for rep in reps}
    meta, resets = {}, {}
    for r in rows:
        check(all((r.get(k) or "").strip() for k in HEAD), "empty field")
        key, i = (r["arm"],r["rep"]), r["pair_id"]
        check(key in groups and i in ids and i not in groups[key], f"extra row {key} {i}")
        p = ids[i]
        for k in LAYOUT:
            if k in ("nom_x_mm","nom_y_mm","yaw_deg"):
                check(abs(number(p[k])-number(r[k])) < 1e-6, f"{k} mismatch {i}")
            else:
                check(r[k] == p[k], f"{k} mismatch {i}")
        check(r["track"] == TRACK, "wrong model version")
        z = (r["q0_id"], r["noise_id"])
        check(meta.setdefault(p["anchor"],z) == z, f"unmatched hand/noise {i}")
        check(resets.setdefault(i,r["reset_id"]) == r["reset_id"], f"unmatched reset {i}")
        allowed = {"off":{"none"}, "nominal":{"rgbd","fallback"},
                   "rgbd":{"rgbd","fallback"}, "oracle":{"oracle"}}
        check(r["source"] in allowed[r["arm"]], f"source mismatch {i}")
        check(r["collision"] in ("0","1") and r["clean"] in ("0","1"), "binary flags")
        bad = tick(r["first_bad"])
        tick(r["first_grip"])
        check((bad is None) == (r["first_bad_pair"] == "none")
              == (r["collision"] == "0"), f"bad event {i}")
        m = number(r["max_mm"])
        check(number(r["final_mm"]) <= m+1e-5, "final > maximum")
        check((r["clean"] == "1") == (m >= 120 and bad is None), f"bad score {i}")
        groups[key][i] = r
    for k,v in groups.items():
        check(set(v) == set(ids), f"incomplete {k}")
    check(len({z[1] for z in meta.values()}) == len(meta), "noise reused across anchors")
    check(len(set(resets.values())) == len(ids), "reset ID reused across layouts")
    if stage == "H":
        for i in ids:
            check(groups["nominal","1"][i]["source"] == groups["rgbd","1"][i]["source"],
                  f"RGB-D validity differs {i}")
    return groups


def sign_effect(table, pivot):
    def side(tail):
        return {r["anchor"]:outcome(r) for i,r in table.items() if i.endswith(pivot+tail)}
    pos, neg = side("p"), side("m")
    check(pos and set(pos) == set(neg), "missing mirror")
    by_anchor = {k:[int(neg[k]=="collision")-int(pos[k]=="collision"),
                    int(pos[k]=="short_contact")-int(neg[k]=="short_contact")]
                 for k in sorted(pos)}
    return dict(n_pairs=len(pos),
                collision_minus_vs_plus=sum(v[0] for v in by_anchor.values()),
                contacted_short_plus_vs_minus=sum(v[1] for v in by_anchor.values()),
                paired_counts_by_anchor=by_anchor)


def analyze(stage, plan, rows):
    groups = validate(stage, plan, rows)
    report = dict(stage=stage, rows=len(rows), arms={})
    for (arm, rep),table in groups.items():
        item = dict(all=counts(table.values()), body=sign_effect(table,"b"),
                    fallback=sum(r["source"]=="fallback" for r in table.values()))
        for suffix in (("b0","bp","bm","hp","hm") if stage=="Y" else ("b0","bp","bm")):
            item[suffix] = counts(r for i,r in table.items() if i.endswith(suffix))
        if stage=="Y":
            item["handle"] = sign_effect(table,"h")
        report["arms"][arm+"/"+rep] = item
    if stage=="Y":
        a,b = groups["off","1"],groups["off","2"]
        report["repeat_disagreements"] = sorted(i for i in a if outcome(a[i])!=outcome(b[i]))
        report["repeat_clean_flips"] = diff(a,b)
    else:
        comparisons = {}
        for u,v in (("off","rgbd"),("nominal","rgbd"),("off","oracle"),
                    ("off","nominal"),("rgbd","oracle")):
            a,b = groups[u,"1"],groups[v,"1"]
            contrasts = {"all":diff(a,b)}
            for condition in ("b0","bp","bm","large"):
                keys = [i for i in a if (not i.endswith("b0") if condition=="large"
                                         else i.endswith(condition))]
                contrasts[condition] = diff({i:a[i] for i in keys},{i:b[i] for i in keys})
            comparisons[v+" minus "+u] = contrasts
        report["paired"] = comparisons
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("Y","H"))
    parser.add_argument("csv", type=Path)
    parser.add_argument("--plan", type=Path, default=HERE/"pairs.csv")
    args = parser.parse_args()
    print(json.dumps(analyze(args.stage,read(args.plan),read(args.csv)),indent=2,allow_nan=False))
