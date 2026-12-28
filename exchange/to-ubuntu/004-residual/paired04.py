"""Hi-Dex 004. Validate pairings and summarize signed clean-success changes.

Standard library only. No sim control. Import enabled(name,t) to apply the
pre-registered timing masks *after* inference. All ticks are zero based.
"""
import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRACK = "under-proto01__base-3facdb7d__u1-94679413"
REGIMES = ("normal", "shift", "yaw", "shift_yaw")
SEEDS = ("401", "409")
KEYS = ("bal_off_x_mm", "bal_off_y_mm", "bal_yaw_deg")
MODES = ("prior", "diag", "replay", "main")
MASKS = {"off": (0, 0), "R1": (0, 89), "early": (0, 24),
         "late": (24, 89), "slide": (24, 78), "R0": (0, 89),
         "Rnew": (0, 89)}
BASE_COLS = ("pair_id block regime upstream residual camera_id base_id track "
             "planner_id residual_id reset_id noise_id env_id max_mm collision "
             "clean first_grip first_bad").split()
EXTRA = ("train_seed seed bal_off_x_mm bal_off_y_mm bal_yaw_deg "
         "final_mm first_bad_pair active_ticks").split()
HEAD = BASE_COLS + EXTRA


def enabled(policy, tick):
    if not 0 <= tick < 89:
        raise ValueError("tick outside 0..88")
    lo, hi = MASKS[policy]
    return lo <= tick < hi


def require(test, msg):
    if not test:
        raise ValueError(msg)


def read(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames or []
        require(len(set(cols)) == len(cols), f"duplicate fields {path}")
        return list(reader)


def arms(mode):
    if mode == "diag":
        return [("U1", r, "-") for r in ("off", "R1", "early", "late", "slide")]
    if mode == "replay":
        return [("U1", r, "-") for r in ("off", "R1")]
    out = [(u, r, "-") for u in ("U0", "U1") for r in ("off", "R1")]
    if mode == "main":
        out.append(("U1", "slide", "-"))
        out.extend((u, r, s) for s in SEEDS for u in ("U0", "U1")
                   for r in ("R0", "Rnew"))
    return out


def number(s):
    v = float(s)
    require(math.isfinite(v), f"bad number {s}")
    return v


def old_plan(plan, events):
    """Join the 003 IDs with logged simulator conditions, never outcomes."""
    by_pair = {}
    for row in events:
        i = row["pair_id"]
        cond = {k: row[k] for k in ("seed",) + KEYS}
        require(by_pair.setdefault(i, cond) == cond, f"003 conditions differ {i}")
    require(set(by_pair) == {p["pair_id"] for p in plan}, "003 ID mismatch")
    return [dict(p, **by_pair[p["pair_id"]]) for p in plan]


def check_plan(plan, mode):
    blocks = defaultdict(dict)
    ids = {}
    for p in plan:
        i, b, g = (p[k] for k in ("pair_id", "block", "regime"))
        require(i and b and i not in ids and g not in blocks[b], f"duplicate {i}")
        blocks[b][g] = p
        ids[i] = p
    require(len(blocks) == (8 if mode == "main" else 4), "block count")
    for b, table in blocks.items():
        require(set(table) == set(REGIMES), f"incomplete block {b}")
    if mode != "main":
        return ids
    require(len({int(p["seed"]) for p in plan}) == 32, "reused seed")
    signs = set()
    for b, table in blocks.items():
        n, x, y, xy = [tuple(number(table[g][k]) for k in KEYS) for g in REGIMES]
        require(n[:2] == y[:2] and x[:2] == xy[:2] and n[2] == x[2]
                and y[2] == xy[2], f"broken layout factorial {b}")
        require(all(a * c > 0 and abs(a) < abs(c) for a, c in zip(n, xy)),
                f"unexpected sign or magnitude {b}")
        signs.add(tuple(v > 0 for v in n))
    require(len(signs) == 8, "incomplete sign design")
    return ids


def timing(row):
    def parse(key):
        val = row[key]
        if val == "none":
            return None
        t = int(val)
        require(0 <= t < 89, f"{key} out of range")
        return t
    bad, grip = parse("first_bad"), parse("first_grip")
    require(int(row["collision"]) == int(bad is not None), "first_bad mismatch")
    if bad is None:
        return "clean" if row["clean"] == "1" else "short_no_collision"
    if grip is None:
        return "bad_no_grip"
    if bad < grip:
        return "bad_before_grip"
    return "bad_same_tick" if bad == grip else "bad_after_grip"


def validate(mode, plan, rows, config):
    ids = check_plan(plan, mode)
    policies = set(arms(mode))
    grouped = {a: {} for a in policies}
    weights, meta = {}, {}
    require(config["track"] == TRACK, "use 003 frozen track")
    for row in rows:
        required = BASE_COLS if mode == "prior" else HEAD
        require(all((row.get(k) or "").strip() for k in required), "empty field")
        i, u, r = (row[k] for k in ("pair_id", "upstream", "residual"))
        s = "-" if mode == "prior" else row["train_seed"]
        key = (u, r, s)
        require(i in ids and key in policies, f"unexpected row {i} {key}")
        require(i not in grouped[key], f"duplicate {i} {key}")
        p = ids[i]
        for k in ("block", "regime"):
            require(row[k] == p[k], f"{i} {k} differs")
        for k in ("track", "base_id", "camera_id", "env_id"):
            require(row[k] == config[k], f"{i} changed {k}")
        require(row["planner_id"] == config[u.lower() + "_planner_id"],
                f"{i} changed upstream version")
        pair = (row["reset_id"], row["noise_id"])
        require(meta.setdefault(i, pair) == pair, f"unpaired reset/noise {i}")
        w = row["residual_id"]
        if r in ("Rnew", "R0"):
            require(len(w) == 64 and all(c in "0123456789abcdef" for c in w),
                    "R0/Rnew need full checkpoint SHA256")
            require(weights.setdefault((r, s), w) == w, "changed checkpoint")
        else:
            require(w == ("off" if r == "off" else config["r1_residual_id"]),
                    f"{i} wrong legacy checkpoint")
        mm = number(row["max_mm"])
        require(row["collision"] in ("0", "1") and row["clean"] in ("0", "1"),
                f"{i} need binary flags")
        require((row["clean"] == "1") == (mm >= 120 and row["collision"] == "0"),
                f"{i} wrong clean criterion")
        timing(row)
        if mode != "prior":
            require(int(row["active_ticks"]) == MASKS[r][1] - MASKS[r][0],
                    f"{i} bad mask count")
            require((row["first_bad_pair"] == "none") == (row["collision"] == "0"),
                    f"{i} missing collision pair or use none")
            require(number(row["final_mm"]) <= mm + 1e-5, f"{i} final > max")
            require(int(row["seed"]) == int(p["seed"])
                    and all(abs(number(row[k]) - number(p[k])) < 1e-6 for k in KEYS),
                    f"incorrect layout {i}")
        grouped[key][i] = row
    for a, table in grouped.items():
        require(set(table) == set(ids), f"{a} missing {sorted(set(ids)-set(table))}")
    for n in range(2):
        require(len({v[n] for v in meta.values()}) == len(ids), "ID reused across pairs")
    if mode == "main":
        require(len(set(weights.values())) == 4, "duplicate learned checkpoints")
    return grouped


def compare(old, new):
    won, lost = [], []
    blocks = defaultdict(int)
    transitions = Counter()
    init = 0
    for i, row in old.items():
        a, b = int(row["clean"]), int(new[i]["clean"])
        init += a
        blocks[row["block"]] += b - a
        transitions[f"{timing(row)} -> {timing(new[i])}"] += 1
        if b > a:
            won.append(i)
        if a > b:
            lost.append(i)
    n, w, d = len(old), len(won), len(lost)
    return dict(N=n, before=init, after=init+w-d, W=w, D=d, wins=sorted(won),
                losses=sorted(lost), net_pp=100*(w-d)/n,
                rescue_rate=w/(n-init) if n > init else None,
                loss_rate=d/init if init else None, net_count_by_block=dict(blocks),
                event_pairs=dict(transitions),
                collision_change=sum(int(new[i]["collision"]) - int(old[i]["collision"])
                                     for i in old))


def describe(t):
    rows = list(t.values())
    return dict(N=len(rows), clean=sum(int(r["clean"]) for r in rows),
                collisions=sum(int(r["collision"]) for r in rows),
                reached_120=sum(number(r["max_mm"]) >= 120 for r in rows),
                by_event=dict(Counter(timing(r) for r in rows)),
                clean_by_regime={g: sum(int(r["clean"]) for r in rows if r["regime"] == g)
                                 for g in REGIMES})


def analyze(mode, plan, rows, config):
    grouped = validate(mode, plan, rows, config)
    tables = {"/".join(x for x in k if x != "-"): grouped[k] for k in arms(mode)}
    result = dict(mode=mode, rows=len(rows), arms={k: describe(t) for k, t in tables.items()})
    diffs = result["contrasts"] = {}
    def delta(a, b):
        item = compare(tables[a], tables[b])
        diffs[f"{b} minus {a}"] = item
        return item["net_pp"]
    for name in tables:
        if not name.endswith("/off"):
            delta(name[:2] + "/off", name)
    if mode == "diag":
        delta("U1/R1", "U1/late")
        delta("U1/late", "U1/slide")
    if mode == "main":
        inter = result["upstream_interaction_pp"] = {}
        for seed in SEEDS:
            gap = {u: delta(f"{u}/R0/{seed}", f"{u}/Rnew/{seed}") for u in ("U0", "U1")}
            inter[seed] = gap["U1"] - gap["U0"]
            delta("U1/slide", f"U1/Rnew/{seed}")
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=MODES)
    ap.add_argument("plan", type=Path)
    ap.add_argument("rollouts", type=Path)
    ap.add_argument("--config", type=Path, default=HERE.parents[1] / "from-ubuntu" /
                    "003-under-wrist" / "R-transfer" / TRACK / "u0_r1_config.json")
    args = ap.parse_args()
    plan = read(args.plan)
    if args.mode in ("diag", "replay"):
        plan = old_plan(plan, read(args.plan.with_name("events.csv")))
    data = analyze(args.mode, plan, read(args.rollouts),
                   json.loads(args.config.read_bytes()))
    print(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
