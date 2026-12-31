"""Sanitized local inference & joint-mapping adapter for Run 008 on Isaac Sim 5.1 (FR3 v2 + Revo 2).

This reference snippet shows how a local checkpoint (`fit.npz`, kept off the public repo)
is loaded with the unmodified `primitive08.Primitive` class and mapped by explicit joint name
to the 18 driven DOFs of `FR3 v2 + Revo 2 right hand` (7 arm + 6 active hand + 5 URDF-coupled distal).

No hardware commands or robot-connection code are included; simulation only.
"""

from pathlib import Path
from typing import Dict, Sequence
import numpy as np

from primitive08 import Primitive

ARM_JOINT_NAMES: Sequence[str] = tuple(f"fr3v2_joint{i}" for i in range(1, 8))
ACTIVE_HAND_JOINT_NAMES: Sequence[str] = (
    "right_thumb_metacarpal_joint",
    "right_thumb_proximal_joint",
    "right_index_proximal_joint",
    "right_middle_proximal_joint",
    "right_ring_proximal_joint",
    "right_pinky_proximal_joint",
)
DISTAL_HAND_JOINT_NAMES: Sequence[str] = (
    "right_thumb_distal_joint",
    "right_index_distal_joint",
    "right_middle_distal_joint",
    "right_ring_distal_joint",
    "right_pinky_distal_joint",
)
ACTIVE_13_JOINT_NAMES: Sequence[str] = tuple(ARM_JOINT_NAMES) + tuple(ACTIVE_HAND_JOINT_NAMES)


def map_active13_indices(robot_dof_names: Sequence[str]) -> np.ndarray:
    """Resolve the exact 13-DOF index vector by joint name (never by BFS order)."""
    name_to_idx: Dict[str, int] = {name: i for i, name in enumerate(robot_dof_names)}
    return np.array([name_to_idx[n] for n in ACTIVE_13_JOINT_NAMES], dtype=np.int64)


def run_local_policy_episode(
    checkpoint_path: Path,
    initial_under_proto01_rgb: np.ndarray,
    measure_q13_fn,
    apply_q13_fn,
    q13_lo: np.ndarray,
    q13_hi: np.ndarray,
    max_ticks: int = 202,
):
    """Run one standalone 20 Hz closed-loop rollout with zero runtime oracle or attachment."""
    policy = Primitive(checkpoint_path)
    policy.reset(initial_under_proto01_rgb)  # raises ValueError if blue boat not visible or OOD
    for _ in range(max_ticks):
        measured_q13 = np.asarray(measure_q13_fn(), dtype=np.float64)
        candidate_q13 = policy.step(measured_q13)  # pauses progress if proprioception lags
        if (
            not np.isfinite(candidate_q13).all()
            or (candidate_q13 < q13_lo).any()
            or (candidate_q13 > q13_hi).any()
        ):
            raise ValueError("invalid joint proposal")
        apply_q13_fn(candidate_q13)
    return policy.waits
