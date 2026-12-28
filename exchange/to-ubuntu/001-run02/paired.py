"""Paired simulation audit. One row per policy per independent scene."""
import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path
from statistics import mean


def require(x, msg):
    if not x:
        raise ValueError(msg)


def run(path):
    rows, meta = {}, {}
    names = "pair_id regime method reset_id noise_id ticks last_tick valid max_mm collision clean first_link".split()
    arms = ("Ref", "L", "G", "F")
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        require(set(names) <= set(reader.fieldnames or []), "Missing fields. Need " + ",".join(names))
        for n, r in enumerate(reader, 2):
            err = f"Line {n}. "
            require(None not in r and None not in r.values(), err + "Malformed row")
            r = {k: v.strip() for k,v in r.items()}
            i, a = r["pair_id"], r["method"]
            sig = r["regime"], r["reset_id"], r["noise_id"], r["valid"]
            require(i and a in arms and all(sig) and sig[0] != "ALL", err + "Bad identifiers")
            require(meta.setdefault(i, sig) == sig, err + "Inconsistent initial scene")
            require(a not in rows.setdefault(i, {}), err + "Duplicate policy")
            require(all(r[k] in ("0","1") for k in ("valid","collision","clean")), err + "Bad binary field")
            mm, col, clean = float(r["max_mm"]), int(r["collision"]), int(r["clean"])
            require(math.isfinite(mm) and clean == int(mm >= 120 and not col), err + "Check clean")
            end = int(r["last_tick"])
            t = [int(s) for s in r["ticks"].split()]
            require(t and t[0] == 0 and t == sorted(set(t)) and t[-1] <= end, err + "Bad ticks")
            rows[i][a] = dict(clean=clean, mm=mm, col=col, first_link=r["first_link"] or "unknown",
                              ticks=t, last=end)
    require(rows, "Empty CSV")
    for i, g in rows.items():
        require(set(g) == set(arms), f"Missing method in {i}")
        # Reference planner may have a different clock. Compare learned heads on common prefixes.
        for a, b in (("L","F"),("L","G"),("F","G")):
            end = min(g[a]["last"], g[b]["last"])
            ta, tb = ([t for t in g[m]["ticks"] if t <= end] for m in (a,b))
            require(ta == tb, f"Refresh schedule mismatch for {i}")
    out = {}
    for reg in ["ALL"] + sorted({v[0] for v in meta.values()}):
        ids = [i for i in meta if reg == "ALL" or meta[i][0] == reg]
        s = out[reg] = dict(n=len(ids), fallback=sum(meta[i][3] == "0" for i in ids))
        for a in arms:
            vals = [rows[i][a] for i in ids]
            s[a] = dict(clean=sum(v["clean"] for v in vals), collisions=sum(v["col"] for v in vals),
                        mean_max_mm=mean(v["mm"] for v in vals), mean_calls=mean(len(v["ticks"]) for v in vals),
                        first_link=dict(Counter(v["first_link"] for v in vals if v["col"])))
        for a,b in (("F","G"), ("G","L"), ("F","L")):
            diff = {i: rows[i][a]["clean"] - rows[i][b]["clean"] for i in ids}
            s[a+"_vs_"+b] = dict(wins=[i for i in ids if diff[i] > 0], losses=[i for i in ids if diff[i] < 0],
                                 delta_pp=100 * sum(diff.values()) / len(ids))
    return out


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), ensure_ascii=False, indent=2, allow_nan=False))
