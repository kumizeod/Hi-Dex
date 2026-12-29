"""Public integration snippet for 005-rail Stage M / Stage H adapter.

Shows the exact zero-oracle `under-proto01` closed-door estimator call, arm geometry
routing (`off`, `nominal`, `rgbd`, `oracle` with shared `nominal`/`rgbd` fallback),
and `rail05.project` integration on the 40x6 U1 palm-relative coarse prior.

All coordinates passed to `rail05.project` are in World / Base frame millimeters (mm).
Zero simulator truth enters `off`, `nominal`, or `rgbd`; no local host paths or weights.
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional, Sequence, Tuple

import numpy as np

import rail05

ESTIMATOR_VERSION = "under_proto01_opaque_rail_handle_v1"
CAMERA_ID = "under-proto01"
CAMERA_CONFIG_SHA256 = "5cccc20fe0a81aede1ffcbe371d68459cfa0aa41bbff4fa52803e047e1cbdbcc"
PROFILE_SHA256 = "5e0c39698ddb3ccbe0303b4caace4202ac441daa589694dce28de42867a57bda"
NOMINAL_AXIS_WORLD = np.array([0.0, 1.0, 0.0], dtype=np.float64)


def select_arm_geometry(
    arm: str,
    rgbd_est: Mapping[str, Any],
    truth_handle_mm: Optional[np.ndarray] = None,
    truth_axis: Optional[np.ndarray] = None,
) -> Tuple[Optional[Tuple[np.ndarray, np.ndarray]], str]:
    """Route `(arm, static t=0 RGB-D snapshot)` -> `(geometry, source)`.

    - `off`: returns `(None, "none")` (native U1 baseline).
    - `nominal` and `rgbd` share the exact same pre-action `t=0` RGB-D detection snapshot;
      if `rgbd_est["valid"]` is False, BOTH fall back identically to `(None, "fallback")`.
    - `oracle`: diagnostic upper bound using settled simulator truth only.
    """
    if arm == "off":
        return None, "none"
    if arm == "oracle":
        if truth_handle_mm is None or truth_axis is None:
            raise ValueError("oracle arm requires settled truth_handle_mm and truth_axis")
        return (
            np.asarray(truth_handle_mm, dtype=np.float64),
            np.asarray(truth_axis, dtype=np.float64),
        ), "oracle"
    if arm in ("nominal", "rgbd"):
        if bool(rgbd_est.get("valid", False)):
            h_mm = np.asarray(rgbd_est["closed_handle_mm"], dtype=np.float64)
            t_unit = (
                NOMINAL_AXIS_WORLD.copy()
                if arm == "nominal"
                else np.asarray(rgbd_est["signed_axis"], dtype=np.float64)
            )
            return (h_mm, t_unit), "rgbd"
        return None, "fallback"
    raise ValueError(f"Unknown arm: {arm}")


def apply_rail_projection_to_prior(
    prior_raw: np.ndarray,
    p_rep_m: np.ndarray,
    refresh_tick: int,
    geometry: Optional[Tuple[Sequence[float], Sequence[float]]],
    profile_mm: Optional[np.ndarray],
    *,
    max_steps: int = 89,
    force_roundtrip: bool = False,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """Project valid push-phase future palm XYZ in a 40x6 U1 palm-relative prior.

    Insertion point (PROTOCOL.md §M.3):
      1. Runs immediately after U1 3-point decoding produces `prior_raw` (40x6: [dx,dy,dz mm, rotvec rad])
         at each of the 11 frozen U1 refresh ticks `{0,10,12,20,24,34,44,54,64,74,78}`.
      2. Reconstructs World-frame future palm XYZ (mm) ONLY on valid non-padded slots
         (`refresh_tick + k < max_steps`), passing exact physical `future_ticks = refresh_tick + k`.
      3. Calls `rail05.project(...)` (active ONLY on `24 <= refresh_tick <= 77` and `24 <= k <= 77`,
         normal component `n = z x t` only, smooth window weight, clipped to [-10, +10] mm).
      4. Converts updated World XYZ back to palm-relative mm (`world_new_mm - p_rep_mm`),
         leaving orientation (`prior[:, 3:6]`), out-of-window ticks, and padded slots untouched.
      5. Downstream Base_under inference, safety clamping, finger decoding, and IK remain identical.
    """
    pr = np.asarray(prior_raw, dtype=np.float32)
    assert pr.shape == (40, 6), f"Expected (40, 6), got {pr.shape}"
    p_rep_mm = np.asarray(p_rep_m, dtype=np.float64) * 1000.0

    stats: Dict[str, Any] = {
        "applied": False,
        "refresh_tick": int(refresh_tick),
        "clip_hits": 0,
        "max_abs_raw_err_mm": 0.0,
        "max_abs_delta_n_mm": 0.0,
        "max_abs_delta_t_mm": 0.0,
        "max_abs_delta_z_mm": 0.0,
        "max_abs_delta_rot_rad": 0.0,
        "max_roundtrip_diff_mm": 0.0,
    }
    if (geometry is None or not (24 <= int(refresh_tick) <= 77)) and not force_roundtrip:
        return pr.copy(), stats

    abs_ticks = int(refresh_tick) + np.arange(40, dtype=np.int64)
    valid_mask = abs_ticks < int(max_steps)
    if not valid_mask.any():
        return pr.copy(), stats

    world_valid_mm = p_rep_mm[None, :] + pr[valid_mask, 0:3].astype(np.float64)
    ticks_valid = abs_ticks[valid_mask]
    world_new_mm = rail05.project(world_valid_mm, ticks_valid, int(refresh_tick), geometry, profile_mm)

    prior_out = pr.copy()
    prior_out[valid_mask, 0:3] = (world_new_mm - p_rep_mm[None, :]).astype(np.float32)

    diff_xyz = world_new_mm - world_valid_mm
    stats["max_abs_delta_z_mm"] = float(np.max(np.abs(diff_xyz[:, 2])))
    stats["max_abs_delta_rot_rad"] = float(np.max(np.abs(prior_out[:, 3:6] - pr[:, 3:6])))
    stats["max_roundtrip_diff_mm"] = float(np.max(np.abs(prior_out[:, 0:3] - pr[:, 0:3])))

    if geometry is not None and 24 <= int(refresh_tick) <= 77:
        h, t, n = rail05.frame(*geometry)
        push_mask = (ticks_valid >= 24) & (ticks_valid <= 77)
        stats["applied"] = True
        if push_mask.any():
            prof = np.asarray(profile_mm, dtype=np.float64)
            raw_err = prof[ticks_valid[push_mask]] - (world_valid_mm[push_mask] - h) @ n
            stats["clip_hits"] = int(np.sum(np.abs(raw_err) > 10.0))
            stats["max_abs_raw_err_mm"] = float(np.max(np.abs(raw_err)))
        stats["max_abs_delta_n_mm"] = float(np.max(np.abs(diff_xyz @ n)))
        stats["max_abs_delta_t_mm"] = float(np.max(np.abs(diff_xyz @ t)))

    return prior_out, stats


# --- Minimal rollout call pattern (at each frozen U1 refresh tick) ---
# if step_i == 0:
#     # Reuses the already-rendered t=0 under-proto01 RGB-D frame (zero extra physics steps).
#     if cached_rgbd_est is None:
#         cached_rgbd_est = estimate_closed_door_geometry(
#             cams["under_rgb"], cams["under_depth"], q_meas_0[:7], kin=kin
#         )
#     geom, source = select_arm_geometry(arm, cached_rgbd_est, truth_h_mm, truth_t)
# prior_raw = build_prior_from_3pt_rel(y_3x6, p_rep_m, R_rep)
# prior_in, proj_stats = apply_rail_projection_to_prior(
#     prior_raw, p_rep_m, step_i, geom, profile_mm, max_steps=89
# )
# chunk = base_under.infer(depth_in, q_rep[7:13], skill_id, prior_in, seed=noise_seed_base + step_i)
