"""Sanitized Stage D adapter excerpt for Run 007 (`007-preview`).

Shows the exact causal r=24 adapter wiring (`Revo2HandFK`, `decode_r24_plan_10`,
`adapt_refresh`, and `apply_fixture_to_stage`) frozen in `common07.py` and reused
verbatim across Stages D, M, and G. No absolute host paths or simulator truth inputs.
"""

from __future__ import annotations

import time
from typing import Any, Dict, Optional, Sequence, Tuple

import numpy as np
from scipy.spatial.transform import Rotation as R

import fk07
import geometry07 as g07
import preview07 as p07

ACTIVE_HAND_JOINT_NAMES = (
    "right_thumb_metacarpal_joint",
    "right_thumb_proximal_joint",
    "right_index_proximal_joint",
    "right_middle_proximal_joint",
    "right_ring_proximal_joint",
    "right_pinky_proximal_joint",
)
DISTAL_HAND_JOINT_NAMES = (
    "right_thumb_distal_joint",
    "right_index_distal_joint",
    "right_middle_distal_joint",
    "right_ring_distal_joint",
    "right_pinky_distal_joint",
)
PAD_LINKS = (
    "right_index_distal_link",
    "right_index_touch_link",
    "right_middle_distal_link",
    "right_middle_touch_link",
)


class Revo2HandFK:
    """Explicit joint-name wrapper over `fk07.Subtree` (never relies on BFS `Subtree.active`)."""

    def __init__(self, urdf_path: str, limit: int = 32) -> None:
        self.subtree = fk07.Subtree(urdf_path, "right_hand_base_link")
        self.samples, self.pad_mask = self.subtree.load_samples(PAD_LINKS, limit=limit)
        self.radii = np.zeros(len(self.pad_mask), dtype=np.float64)

    @staticmethod
    def build_joint_dict(
        q6_active: np.ndarray,
        q5_distal: Optional[np.ndarray] = None,
    ) -> Dict[str, np.ndarray]:
        q6 = np.atleast_2d(np.asarray(q6_active, dtype=np.float64))
        jdict = {name: q6[:, i] for i, name in enumerate(ACTIVE_HAND_JOINT_NAMES)}
        if q5_distal is not None:
            q5 = np.atleast_2d(np.asarray(q5_distal, dtype=np.float64))
            for i, name in enumerate(DISTAL_HAND_JOINT_NAMES):
                jdict[name] = q5[:, i]
        return jdict

    def cloud_from_q6(
        self,
        wrist_pos_mm: np.ndarray,
        wrist_rot: np.ndarray,
        q6_active: np.ndarray,
        q5_distal: Optional[np.ndarray] = None,
    ) -> np.ndarray:
        pos = np.asarray(wrist_pos_mm, dtype=np.float64)
        rot = np.asarray(wrist_rot, dtype=np.float64)
        single = pos.ndim == 1
        if single:
            pos, rot = pos[None, :], rot[None, :, :]
        pts = self.subtree.cloud(pos, rot, self.build_joint_dict(q6_active, q5_distal), self.samples)
        return pts[0] if single else pts


def decode_r24_plan_10(
    chunk_40x12: np.ndarray,
    p_rep_m: np.ndarray,
    R_rep: np.ndarray,
    hand_lo: np.ndarray,
    hand_hi: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Decode unmodified 10-slot plan (ticks 24..33) from `q_cmd` FK reference `(p_rep_m, R_rep)`."""
    ch10 = np.asarray(chunk_40x12[: p07.LENGTH], dtype=np.float64)
    pos10_mm = np.asarray(p_rep_m, dtype=np.float64).reshape(1, 3) * 1000.0 + ch10[:, 0:3]
    rot10 = np.stack(
        [R.from_rotvec(ch10[k, 3:6]).as_matrix() @ R_rep for k in range(p07.LENGTH)],
        axis=0,
    )
    q6_10 = np.clip(ch10[:, 6:12], hand_lo, hand_hi)
    return pos10_mm, rot10, q6_10


def adapt_refresh(
    *,
    arm: str,
    tick: int,
    base_valid_mm: np.ndarray,
    origin_cur_mm: np.ndarray,
    geom: Optional[Tuple[np.ndarray, float]],
    wrist_rot_meas: Optional[np.ndarray] = None,
    q_hand11_meas: Optional[np.ndarray] = None,
    pos10_mm: Optional[np.ndarray] = None,
    rot10: Optional[np.ndarray] = None,
    q6_10: Optional[np.ndarray] = None,
    hand_fk: Optional[Revo2HandFK] = None,
    nominal_delta: Optional[np.ndarray] = None,
    forbidden: Optional[np.ndarray] = None,
    target: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, Optional[Dict[str, Any]], float, float]:
    """Single-path timed causal adapter at r=24; delegates all other ticks to `preview07.at_refresh`."""
    if tick != p07.START or geom is None:
        t0 = time.perf_counter()
        cmd_block, rec = p07.at_refresh(arm, tick, base_valid_mm, origin_cur_mm, geom, None)
        return cmd_block, rec, (time.perf_counter() - t0) * 1000.0, 0.0

    h_mm, R_loc = p07.axes(geom)
    radii, pad = hand_fk.radii, hand_fk.pad_mask

    if arm in ("A", "B", "C"):
        t0 = time.perf_counter()
        err = p07.palm_errors(origin_cur_mm, base_valid_mm, geom)
        u_ctrl = p07.decide(arm, err, None)
        cmd_block = g07.shift(base_valid_mm, R_loc[:, 1], u_ctrl, p07.LENGTH)
        control_ms = (time.perf_counter() - t0) * 1000.0

        ts = time.perf_counter()
        now_w = hand_fk.cloud_from_q6(origin_cur_mm, wrist_rot_meas, q_hand11_meas[:6], q_hand11_meas[6:11])
        plan_w = hand_fk.cloud_from_q6(pos10_mm, rot10, q6_10, q5_distal=None)
        tables = g07.hypotheses(
            g07.local(now_w[None], h_mm, R_loc)[0],
            nominal_delta,
            g07.local(plan_w, h_mm, R_loc),
            radii,
            pad,
            forbidden,
            target,
        )
        shadow_ms = (time.perf_counter() - ts) * 1000.0
    elif arm == "N":
        t0 = time.perf_counter()
        now_w = hand_fk.cloud_from_q6(origin_cur_mm, wrist_rot_meas, q_hand11_meas[:6], q_hand11_meas[6:11])
        now_l = g07.local(now_w[None], h_mm, R_loc)[0]
        tab_cur = g07.table(np.concatenate([now_l[None], now_l[None] + nominal_delta]), radii, pad, forbidden, target)
        u_ctrl = g07.choose(tab_cur, require_reach=True)["delta"]
        cmd_block = g07.shift(base_valid_mm, R_loc[:, 1], u_ctrl, p07.LENGTH)
        control_ms = (time.perf_counter() - t0) * 1000.0

        ts = time.perf_counter()
        plan_w = hand_fk.cloud_from_q6(pos10_mm, rot10, q6_10, q5_distal=None)
        plan_l = g07.local(plan_w, h_mm, R_loc)
        tab_prev = g07.table(np.concatenate([now_l[None], plan_l]), radii, pad, forbidden, target)
        tables = {"current": tab_cur, "preview": tab_prev}
        shadow_ms = (time.perf_counter() - ts) * 1000.0
    else:  # P or O
        t0 = time.perf_counter()
        now_w = hand_fk.cloud_from_q6(origin_cur_mm, wrist_rot_meas, q_hand11_meas[:6], q_hand11_meas[6:11])
        plan_w = hand_fk.cloud_from_q6(pos10_mm, rot10, q6_10, q5_distal=None)
        now_l = g07.local(now_w[None], h_mm, R_loc)[0]
        plan_l = g07.local(plan_w, h_mm, R_loc)
        tab_prev = g07.table(np.concatenate([now_l[None], plan_l]), radii, pad, forbidden, target)
        u_ctrl = g07.choose(tab_prev, require_reach=(arm != "O"))["delta"]
        cmd_block = g07.shift(base_valid_mm, R_loc[:, 1], u_ctrl, p07.LENGTH)
        control_ms = (time.perf_counter() - t0) * 1000.0

        ts = time.perf_counter()
        tab_cur = g07.table(np.concatenate([now_l[None], now_l[None] + nominal_delta]), radii, pad, forbidden, target)
        tables = {"current": tab_cur, "preview": tab_prev}
        shadow_ms = (time.perf_counter() - ts) * 1000.0

    cmd_ref, audit_rec = p07.at_refresh(arm, tick, base_valid_mm, origin_cur_mm, geom, tables)
    assert np.allclose(cmd_block, cmd_ref, atol=1e-9)
    return cmd_ref, audit_rec, control_ms, shadow_ms


def apply_fixture_to_stage(stage, fixture: str) -> None:
    """In-place USD edit for `stock` (3 mm) vs `guard2` (5 mm, outer +2 mm along -n); call while world stopped."""
    from pxr import Gf, UsdGeom

    is_g2 = fixture == "guard2"
    thick_x = 0.005 if is_g2 else 0.003
    shift_x = 0.001 if is_g2 else 0.000

    col_xf = UsdGeom.Xformable(stage.GetPrimAtPath("/World/Balance/Links/right_door/Collisions/pane/Geom"))
    cops = {op.GetOpName(): op for op in col_xf.GetOrderedXformOps()}
    ct = cops["xformOp:translate"] if "xformOp:translate" in cops else col_xf.AddTranslateOp()
    cs = cops["xformOp:scale"]
    col_xf.SetXformOpOrder([ct, cs])
    ct.Set(Gf.Vec3d(shift_x, 0.0, 0.0))
    cs.Set(Gf.Vec3d(thick_x, 0.204, 0.249))

    vis_xf = UsdGeom.Xformable(stage.GetPrimAtPath("/World/Balance/Links/right_door/Visuals/pane"))
    vops = {op.GetOpName(): op for op in vis_xf.GetOrderedXformOps()}
    vt = vops["xformOp:translate"] if "xformOp:translate" in vops else vis_xf.AddTranslateOp()
    vs = vops["xformOp:scale"] if "xformOp:scale" in vops else vis_xf.AddScaleOp()
    vis_xf.SetXformOpOrder([vt, vs])
    vt.Set(Gf.Vec3d(shift_x, 0.0, 0.0))
    vs.Set(Gf.Vec3d((5.0 / 3.0) if is_g2 else 1.0, 1.0, 1.0))
