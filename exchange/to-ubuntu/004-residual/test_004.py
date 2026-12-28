"""Regression with the actual 003 archive and synthetic 004 format checks."""
import hashlib
import json
import os
import unittest
from pathlib import Path

import paired04 as m

BASE = m.HERE.parents[1] / "from-ubuntu" / "003-under-wrist"
ARCH = Path(os.environ.get("HIDEX_003_R", BASE / "R-transfer" / m.TRACK))
QFILE = Path(os.environ.get("HIDEX_003_Q", BASE / "Q-camwide")) / "q_unseen_paired.jsonl"
CFG = json.loads((ARCH / "u0_r1_config.json").read_bytes())
OLD = m.read(ARCH / "plan.csv")
OLD_DATA = m.read(ARCH / "rollouts.csv")
DIAG = m.old_plan(OLD, m.read(ARCH / "events.csv"))
TEST = m.read(m.HERE / "holdout.csv")


def fixture(mode):
    # In-memory rows only. No simulated outcomes are produced or written.
    rows = []
    plan = TEST if mode == "main" else DIAG
    for u, r, s in m.arms(mode):
        for p in plan:
            w = CFG["r1_residual_id"] if r != "off" else "off"
            if s != "-":
                w = hashlib.sha256((r+s).encode()).hexdigest()
            i = p["pair_id"]
            ok = r == "Rnew" and u == "U1"
            rows.append(dict(p, upstream=u, residual=r, train_seed=s, residual_id=w,
                             reset_id="a"+i, noise_id="b"+i, camera_id=CFG["camera_id"],
                             base_id=CFG["base_id"], track=m.TRACK, env_id=CFG["env_id"],
                             planner_id=CFG[u.lower()+"_planner_id"], first_grip="31",
                             max_mm="120" if ok else "119.9999", final_mm="115",
                             clean=str(int(ok)), collision="0", first_bad="none",
                             first_bad_pair="none",
                             active_ticks=str(sum(m.enabled(r, t) for t in range(89)))))
    return rows


class Test004(unittest.TestCase):
    def test_real_transfer(self):
        out = m.analyze("prior", OLD, OLD_DATA, CFG)
        self.assertEqual(out["rows"], 64)
        self.assertEqual(out["contrasts"]["U0/R1 minus U0/off"]["W"], 0)
        d = out["contrasts"]["U1/R1 minus U1/off"]
        self.assertEqual((d["before"], d["after"], d["W"], d["D"], d["net_pp"]),
                         (7, 1, 0, 6, -37.5))
        self.assertEqual(d["losses"], ["r01", "r05", "r06", "r09", "r13", "r14"])
        self.assertEqual(out["arms"]["U1/off"]["by_event"],
                         dict(clean=7, bad_before_grip=3, bad_after_grip=4,
                              short_no_collision=2))

    def test_same_pixels_two_instructions(self):
        rows = [json.loads(x) for x in QFILE.read_text(encoding="utf-8").splitlines() if x]
        groups = {}
        hits = 0
        for r in rows:
            if r["variant"] != "improved_v2":
                continue
            a = json.loads(r["raw"])
            hits += [a[k] for k in ("skill", "target", "destination")] == r["gold"]
            groups.setdefault(r["image_sha256"], []).append((r["pair_id"], a["door_state"]))
        self.assertEqual((len(groups), hits), (18, 35))
        self.assertTrue(all(len(pair) == 2 for pair in groups.values()))
        bad = [sorted(pair) for pair in groups.values() if len(set(d for _, d in pair)) > 1]
        self.assertEqual(bad, [[("u04-closed-door", "closed"), ("u04-closed-weigh", "open")]])

    def test_masks(self):
        for t in range(89):
            self.assertNotEqual(m.enabled("early", t), m.enabled("late", t))
            self.assertEqual(m.enabled("slide", t), 24 <= t <= 77)
        with self.assertRaises(ValueError):
            m.enabled("R1", 89)

    def test_main(self):
        rows = fixture("main")
        out = m.analyze("main", TEST, rows, CFG)
        self.assertEqual(out["rows"], 416)
        self.assertEqual(out["upstream_interaction_pp"], {"401": 100., "409": 100.})
        self.assertIsNone(out["contrasts"]["U1/Rnew/401 minus U1/off"]["loss_rate"])

    def test_diag_replay(self):
        for mode, n in (("diag", 80), ("replay", 32)):
            self.assertEqual(m.analyze(mode, DIAG, fixture(mode), CFG)["rows"], n)

    def test_reject_bad_data(self):
        rows = fixture("main")
        def reject(data):
            with self.assertRaises(ValueError):
                m.analyze("main", TEST, data, CFG)
        for k, v in [("seed", "111"), ("bal_yaw_deg", "0"), ("max_mm", "nan"),
                     ("clean", "1"), ("noise_id", "wrong"), ("first_bad", "31"),
                     ("camera_id", "old"), ("active_ticks", "89")]:
            reject([dict(rows[0], **{k: v})] + rows[1:])
        reject(rows[:-1])
        reject(rows + rows[:1])
        reject(rows[:-1] + [dict(rows[-1], residual_id="0"*64)])

    def test_first_bad(self):
        for t, label in [("none", "bad_no_grip"), ("29", "bad_after_grip"),
                         ("30", "bad_same_tick"), ("31", "bad_before_grip")]:
            self.assertEqual(m.timing(dict(first_bad="30", first_grip=t, collision="1")), label)


if __name__ == "__main__":
    unittest.main()
