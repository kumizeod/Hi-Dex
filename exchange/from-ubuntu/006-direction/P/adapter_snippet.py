"""Sanitized Stage P flow-hook and world-frame coordinate round-trip adapter.

Demonstrates exact World XYZ decoding/re-encoding, normalization, execution-cursor
alignment, and deterministic 8-step Rectified Flow state capture (`x0..x8`) for
frozen `Base_under` (`under-proto01__base-3facdb7d__u1-94679413`).
"""

from __future__ import annotations

import numpy as np
import torch


# Frozen normalization constants (world mm for xyz, rad for rotvec, rad for 6 active fingers)
# center[:6] = [0, 0, 0, 0, 0, 0]
# scale[:6]  = [60.0, 60.0, 60.0, 0.5, 0.5, 0.5]
DEPTH_SCALE_M = 0.15
EULER_STEPS = 8


def decode_prior_to_world_mm(
    prior_40x6: np.ndarray,
    p_replan_m: np.ndarray,
    refresh_tick: int,
    max_steps: int = 89,
) -> np.ndarray:
    """Decode valid unpadded world-frame palm positions [T, 3] in mm from 40x6 prior.

    - `p_replan_m`: FK of `obs["q_cmd"][:7]` pre-action at refresh tick `r`.
    - `prior_40x6[k, 0:3]`: World-frame translation delta (mm) relative to `p_replan_m`.
    - `prior_40x6[k, 3:6]`: World left-multiplied rotvec (`R_world[k] = RotVec(rv) @ R_replan`).
    - Execution cursor: slot `0` executes at physical tick `r`, slot `j` at tick `r + j`.
    - Valid horizon length: `T = min(40, max_steps - r)` (beyond-horizon slots `T..39` untouched).
    """
    T = min(40, int(max_steps) - int(refresh_tick))
    p_rep_mm = np.asarray(p_replan_m, dtype=np.float64) * 1000.0
    return p_rep_mm[None, :] + np.asarray(prior_40x6[:T, 0:3], dtype=np.float64)


def encode_world_mm_to_prior(
    prior_raw_40x6: np.ndarray,
    world_xyz_mm: np.ndarray,
    p_replan_m: np.ndarray,
) -> np.ndarray:
    """Write modified valid world XYZ [T, 3] back into 40x6 prior without touching
    orientation rotvecs (`[:, 3:6]`) or out-of-horizon suffix slots (`[T:, 0:3]`).
    """
    T = int(world_xyz_mm.shape[0])
    p_rep_mm = np.asarray(p_replan_m, dtype=np.float64) * 1000.0
    prior_mod = np.asarray(prior_raw_40x6, dtype=np.float32).copy()
    prior_mod[:T, 0:3] = (np.asarray(world_xyz_mm, dtype=np.float64) - p_rep_mm[None, :]).astype(np.float32)
    return prior_mod


@torch.no_grad()
def run_frozen_flow_all_9_states(
    model: torch.nn.Module,
    depth_224: np.ndarray,
    fingers_6: np.ndarray,
    skill_id: int,
    p_replan_m: np.ndarray,
    prior_raw_40x6: np.ndarray,
    target_world_xyz_mm: np.ndarray,
    fixed_finger_noise_40x6: np.ndarray,
    center_12: np.ndarray,
    scale_12: np.ndarray,
    device: torch.device,
    use_bf16: bool = True,
) -> np.ndarray:
    """Run frozen `Base_under` with bit-for-bit fixed conditioning and finger noise,
    returning all 9 Rectified Flow states `x0..x8` decoded to World mm `[9, T, 3]`.
    """
    T = int(target_world_xyz_mm.shape[0])
    prior_mod = encode_world_mm_to_prior(prior_raw_40x6, target_world_xyz_mm, p_replan_m)

    center_t = torch.as_tensor(center_12, dtype=torch.float32, device=device)
    scale_t = torch.as_tensor(scale_12, dtype=torch.float32, device=device)

    z_t = torch.as_tensor(depth_224[None, None], dtype=torch.float32, device=device) / DEPTH_SCALE_M - 1.0
    f_t = (torch.as_tensor(fingers_6[None], dtype=torch.float32, device=device) - center_t[6:]) / scale_t[6:]
    s_t = torch.tensor([int(skill_id)], dtype=torch.long, device=device)
    p_t = torch.as_tensor(prior_mod[None], dtype=torch.float32, device=device) / scale_t[:6]
    n_t = torch.as_tensor(fixed_finger_noise_40x6[None], dtype=torch.float32, device=device)

    states_norm = []

    def _integrate() -> None:
        f_vis = model.eye(z_t)
        tokens = torch.stack([f_vis, model.skill(s_t), model.proprio(f_t)], dim=1)
        mem = model.encoder(tokens)
        x = torch.cat([p_t, n_t], dim=-1)
        states_norm.append(x[0, :T, :3].float().cpu().numpy())
        dt = 1.0 / float(EULER_STEPS)
        for i in range(EULER_STEPS):
            t_vec = x.new_full((1,), i * dt)
            x = x + model(x, t_vec, mem) * dt
            states_norm.append(x[0, :T, :3].float().cpu().numpy())

    if use_bf16 and device.type == "cuda":
        with torch.autocast("cuda", dtype=torch.bfloat16):
            _integrate()
    else:
        _integrate()

    arr_norm = np.stack(states_norm, axis=0).astype(np.float64)
    p_rep_mm = np.asarray(p_replan_m, dtype=np.float64) * 1000.0
    return arr_norm * scale_12[None, None, :3] + center_12[None, None, :3] + p_rep_mm[None, None, :]
