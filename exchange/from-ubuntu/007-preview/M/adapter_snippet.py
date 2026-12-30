"""Sanitized Stage M (`007-preview/M`) execution & adapter excerpt.

Reuses the exact Stage D frozen adapter (`common07.py`, SHA-256 `8733a7f16389...`,
`config_id = 9deb844c9bb11df5`, `template_id = 9b03b6fee0025f12`) across all 72 layouts x 6 arms
= 432 rollouts in strict ascending `order.csv` (`job 1..432`) order. Zero host paths or truth leaks.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Tuple

import numpy as np

import audit07
import geometry07 as g07
import preview07 as p07

EXPECTED_COMMON07_SHA = "8733a7f163896bf93095f00e38b1e260fc21dc937c88018c2cb28e96f15ba86d"
EXPECTED_CONFIG_ID = "9deb844c9bb11df5"
EXPECTED_TEMPLATE_ID = "9b03b6fee0025f12"


def load_contiguous_m_blocks(order_csv: Path) -> List[List[Dict[str, str]]]:
    """Load all 432 Stage M jobs sorted by `job 1..432`, asserting 72 contiguous 6-arm blocks."""
    with order_csv.open(encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["stage"] == "M"]
    rows.sort(key=lambda r: int(r["job"]))
    assert len(rows) == 432 and [int(r["job"]) for r in rows] == list(range(1, 433))
    blocks = [rows[i * 6 : (i + 1) * 6] for i in range(72)]
    for blk in blocks:
        assert len({r["pair_id"] for r in blk}) == 1
        assert {r["arm"] for r in blk} == set(p07.ARMS["M"])
    return blocks


def run_stage_m_block(
    runner: Any,
    lay: Mapping[str, Any],
    blk: List[Dict[str, str]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, str]], List[Dict[str, Any]]]:
    """Execute one 6-arm layout block under locked `shared_prefix_replay_exact_r24` contract.

    - Arm 1 of `blk` captures closed-door `t=0` RGB-D geometry (`shared_snap`) and the
      arm-independent `q_cmd_pre24[0..23]` + `r=24` exact-match cache (`pcache`).
    - Arms 2..6 independently reset PhysX, replay `q_cmd_pre24[0..23]`, hash live sensor &
      proprioceptive inputs at `r=24` (reusing cached Base only on exact `state_id` match;
      otherwise running live `L_under + Base_under`), and execute independent closed-loop `r>=34`.
    """
    shared_snap = None
    pcache: Dict[str, Any] = {}
    events, traces, snaps = [], [], []

    for job_row in blk:
        job_id = int(job_row["job"])
        arm = str(job_row["arm"])
        res = runner.run_episode(
            lay=lay,
            arm=arm,
            job_id=job_id,
            exec_order_idx=job_id,
            shared_t0_snap=shared_snap,
            prefix_cache=pcache,
            prefix_mode_override="shared_prefix_replay_exact_r24",
        )
        if shared_snap is None:
            shared_snap = res["t0_snap"]
            pcache = res["prefix_cache"]

        ev = res["event_row"]
        snap = dict(res["snapshot"])
        assert snap["config_id"] == EXPECTED_CONFIG_ID
        assert snap["template_id"] == EXPECTED_TEMPLATE_ID
        assert snap["pose_edit_rad"] == 0 and snap["hand_edit_rad"] == 0 and snap["prior_edit_mm"] == 0
        snap["same_r24_snapshot"] = bool(int(ev["prefix_reused_r24"]))

        events.append(ev)
        traces.extend(res["trace_rows"])
        snaps.append(snap)

    return events, traces, snaps


def verify_r24_invariants(ev: Mapping[str, Any], tr: List[Mapping[str, str]], s: Mapping[str, Any]) -> None:
    """In-flight check matching `audit07.py` for every completed episode."""
    pos = {
        part: np.array([[float(r[f"{part}_{d}_mm"]) for d in "xyz"] for r in tr], dtype=np.float64)
        for part in ("origin", "base", "cmd", "palm")
    }
    geom = None
    if ev["source"] == "rgbd":
        geom = (
            np.array([float(ev["handle_x_mm"]), float(ev["handle_y_mm"]), float(ev["handle_z_mm"])]),
            float(ev["axis_deg"]),
        )
        err = p07.palm_errors(pos["origin"][24], pos["base"][24:], geom)
        assert np.max(np.abs(err - np.asarray(s["errors"], dtype=np.float64))) < 0.002
        u = p07.decide(ev["arm"], err, s["tables"])
        assert abs(u - float(s["delta"])) < 1e-6
    else:
        u = 0.0

    for a, b in zip(p07.REFRESH, (*p07.REFRESH[1:], 89)):
        origin = pos["origin"][a]
        assert np.max(np.abs(pos["origin"][a:b] - origin)) < 0.001
        if a > 0:
            assert np.linalg.norm(origin - pos["palm"][a - 1]) < 0.05
        v = pos["base"][a:b]
        expected = g07.shift(v, p07.axes(geom)[1][:, 1], u, p07.LENGTH) if (a == p07.START and geom is not None) else p07.cross06.constrain(v, origin, a, "band", geom)
        assert np.max(np.abs(pos["cmd"][a:b] - expected)) < 0.002
