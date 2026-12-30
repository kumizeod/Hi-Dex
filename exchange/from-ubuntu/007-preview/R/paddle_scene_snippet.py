"""Sanitized Scene-Building & Physics Excerpt for Stage R (`007-preview/R`).

Independent Isaac Sim 5.1 revolute paddle fixture (NO BCE224 cabinet).
Contains geometry constants, analytical uniform-density inertia tensor, static CAD
box generation, USD/PhysX articulation + passive revolute hinge setup (including
explicit USD deg<->rad damping conversion and reset effort clearing), and contact
whitelist auditing. All host-specific filesystem paths are omitted.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np
from scipy.spatial.transform import Rotation as R

# Closed-handle nominal world center & local frame [t=+Y, n=-X, z=+Z]
H_NOM_MM = np.array([101.0, -42.0, 149.5], dtype=np.float64)
R_NOM = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
PIVOT_RADIUS_MM = 120.0  # Pivot at closed_handle + 120 mm along +n = [-19.0, -42.0, 149.5] mm

# Passive revolute hinge parameters
PADDLE_MASS_KG = 0.10
HINGE_LOWER_DEG = 0.0
HINGE_UPPER_DEG = 15.0
HINGE_DAMPING_NM_S_PER_RAD = 0.02
# UsdPhysics.DriveAPI("angular") damping uses N*m*s/deg; ArticulationController uses SI N*m*s/rad.
HINGE_DAMPING_USD_NM_S_PER_DEG = HINGE_DAMPING_NM_S_PER_RAD * (math.pi / 180.0)
HINGE_JOINT_FRICTION = 0.0
HINGE_ARMATURE = 0.0002

# Moving paddle rigid-body boxes in handle-centered frame (+X=-n, +Y=+t, +Z=+z, mm)
PADDLE_PARTS_MM: Dict[str, Dict[str, Any]] = {
    "grip": {"center_mm": [0.0, 0.0, 0.0], "size_mm": [11.0, 10.0, 59.0], "allowed_contact": True},
    "retainer": {"center_mm": [5.7, 0.0, 0.0], "size_mm": [0.8, 5.6, 5.6], "allowed_contact": True},
    "guard_panel": {"center_mm": [-7.0, 29.0, 0.0], "size_mm": [3.0, 80.0, 80.0], "allowed_contact": False},
    "hinge_arm": {"center_mm": [-67.25, 0.0, 0.0], "size_mm": [117.5, 10.0, 10.0], "allowed_contact": False},
}

# Fixed stand boxes in handle-centered frame (+X=-n, +Y=+t, +Z=+z, mm)
# right_cap and right_roof_guide preserve exact relative pose to handle for zero-oracle RGB-D.
STAND_PARTS_MM: Dict[str, Dict[str, Any]] = {
    "base_plate": {"center_mm": [-130.0, 35.0, -142.0], "size_mm": [140.0, 210.0, 15.0], "include_in_cad": True},
    "pivot_column_back": {"center_mm": [-145.0, 0.0, 42.0], "size_mm": [20.0, 24.0, 353.0], "include_in_cad": True},
    "hinge_clevis_lower": {"center_mm": [-120.0, 0.0, -73.0], "size_mm": [36.0, 24.0, 123.0], "include_in_cad": True},
    "hinge_clevis_upper": {"center_mm": [-120.0, 0.0, 115.0], "size_mm": [36.0, 24.0, 207.0], "include_in_cad": True},
    "overhead_tie": {"center_mm": [-145.0, 65.0, 213.5], "size_mm": [20.0, 154.0, 10.0], "include_in_cad": False},
    "overhead_beam": {"center_mm": [-75.0, 140.0, 213.5], "size_mm": [140.0, 24.0, 10.0], "include_in_cad": False},
    "guide_mount": {"center_mm": [-12.0, 140.0, 202.0], "size_mm": [10.0, 18.0, 13.0], "include_in_cad": False},
    "right_cap": {"center_mm": [-9.0, 91.0, 182.5], "size_mm": [15.0, 208.0, 6.0], "include_in_cad": True},
    "right_roof_guide": {"center_mm": [-4.0, 91.0, 190.5], "size_mm": [5.0, 208.0, 10.0], "include_in_cad": True},
}


def placed_fixture_frame(offset_n_mm: float, yaw_deg: float) -> Tuple[np.ndarray, np.ndarray]:
    """Shift fixture along nominal n=[-1,0,0] by offset_n_mm, then yaw around shifted handle."""
    h_placed = H_NOM_MM + float(offset_n_mm) * R_NOM[:, 1]
    R_placed = R.from_euler("z", math.radians(float(yaw_deg))).as_matrix() @ R_NOM
    return h_placed, R_placed


def compute_paddle_inertia_spec(total_mass_kg: float = PADDLE_MASS_KG) -> Dict[str, Any]:
    """Uniform-density composite CoM and principal inertia tensor for the moving paddle link."""
    names = list(PADDLE_PARTS_MM.keys())
    centers = [np.asarray(PADDLE_PARTS_MM[k]["center_mm"], dtype=np.float64) / 1000.0 for k in names]
    sizes = [np.asarray(PADDLE_PARTS_MM[k]["size_mm"], dtype=np.float64) / 1000.0 for k in names]
    vols = [float(s[0] * s[1] * s[2]) for s in sizes]
    total_vol = sum(vols)
    masses = [float(total_mass_kg) * (v / total_vol) for v in vols]
    com = sum(m * c for m, c in zip(masses, centers)) / float(total_mass_kg)

    I_com = np.zeros((3, 3), dtype=np.float64)
    for m, c, s in zip(masses, centers, sizes):
        I_box = np.diag([
            m * (s[1] ** 2 + s[2] ** 2) / 12.0,
            m * (s[0] ** 2 + s[2] ** 2) / 12.0,
            m * (s[0] ** 2 + s[1] ** 2) / 12.0,
        ])
        r = c - com
        I_com += I_box + m * (float(np.dot(r, r)) * np.eye(3) - np.outer(r, r))

    evals, evecs = np.linalg.eigh(I_com)
    if np.linalg.det(evecs) < 0.0:
        evecs[:, -1] *= -1.0
    q_xyzw = R.from_matrix(evecs).as_quat()
    return {
        "total_mass_kg": float(total_mass_kg),
        "com_handle_frame_m": com.tolist(),
        "diagonal_inertia_kg_m2": evals.tolist(),
        "principal_axes_quat_wxyz": [float(q_xyzw[3]), float(q_xyzw[0]), float(q_xyzw[1]), float(q_xyzw[2])],
    }


def _box_to_tnz(center_xyz_mm: Sequence[float], size_xyz_mm: Sequence[float]) -> List[float]:
    cx, cy, cz = [float(v) for v in center_xyz_mm]
    sx, sy, sz = [float(v) for v in size_xyz_mm]
    return [cy, -cx, cz, 0.5 * sy, 0.5 * sx, 0.5 * sz]


def build_static_cad_boxes() -> Tuple[List[List[float]], List[float]]:
    """Static offline CAD boxes in closed-handle [t,n,z] mm (ZERO simulator truth)."""
    forbidden: List[List[float]] = []
    for k in ("guard_panel", "hinge_arm"):
        forbidden.append(_box_to_tnz(PADDLE_PARTS_MM[k]["center_mm"], PADDLE_PARTS_MM[k]["size_mm"]))
    for spec in STAND_PARTS_MM.values():
        if spec.get("include_in_cad", False):
            forbidden.append(_box_to_tnz(spec["center_mm"], spec["size_mm"]))
    target_box = [-6.0, 0.0, 0.0, 11.0, 5.5, 29.5]
    return forbidden, target_box


def configure_passive_hinge_usd(stage: Any) -> Any:
    """Define passive +Z revolute hinge [0, 15] deg with pure viscous damping (no active lock)."""
    from pxr import Gf, PhysxSchema, UsdPhysics

    hinge = UsdPhysics.RevoluteJoint.Define(stage, "/World/Paddle/Joints/hinge")
    hinge.CreateAxisAttr("Z")
    hinge.CreateLowerLimitAttr(float(HINGE_LOWER_DEG))
    hinge.CreateUpperLimitAttr(float(HINGE_UPPER_DEG))
    hinge.CreateBody0Rel().SetTargets(["/World/Paddle/Links/stand"])
    hinge.CreateBody1Rel().SetTargets(["/World/Paddle/Links/paddle"])
    piv_loc = Gf.Vec3f(-PIVOT_RADIUS_MM / 1000.0, 0.0, 0.0)
    hinge.CreateLocalPos0Attr().Set(piv_loc)
    hinge.CreateLocalPos1Attr().Set(piv_loc)
    hinge.CreateLocalRot0Attr().Set(Gf.Quatf(1.0, 0.0, 0.0, 0.0))
    hinge.CreateLocalRot1Attr().Set(Gf.Quatf(1.0, 0.0, 0.0, 0.0))

    # Viscous damper drive: stiffness = 0, targetVelocity = 0, USD damping in N*m*s/deg
    drv = UsdPhysics.DriveAPI.Apply(hinge.GetPrim(), "angular")
    drv.CreateTypeAttr("force")
    drv.CreateStiffnessAttr(0.0)
    drv.CreateDampingAttr(float(HINGE_DAMPING_USD_NM_S_PER_DEG))
    drv.CreateTargetPositionAttr(0.0)
    drv.CreateTargetVelocityAttr(0.0)
    drv.CreateMaxForceAttr(10.0)

    jpx = PhysxSchema.PhysxJointAPI.Apply(hinge.GetPrim())
    jpx.CreateJointFrictionAttr(float(HINGE_JOINT_FRICTION))
    jpx.CreateArmatureAttr(float(HINGE_ARMATURE))
    jpx.CreateMaxJointVelocityAttr(572.9578)  # 10 rad/s in deg/s
    return hinge


def reset_passive_paddle_state(paddle_art: Any, hinge_idx: int, offset_n_mm: float, yaw_deg: float) -> None:
    """Reset stand pose, zero hinge angle/velocity/effort, and assert SI damper gains (kp=0, kd=0.02)."""
    from isaacsim.core.utils.types import ArticulationAction

    h_placed_mm, _ = placed_fixture_frame(offset_n_mm, yaw_deg)
    q_xyzw = R.from_euler("z", math.radians(float(yaw_deg))).as_quat()
    q_wxyz = np.array([q_xyzw[3], q_xyzw[0], q_xyzw[1], q_xyzw[2]], dtype=np.float32)

    stand_pos_m = h_placed_mm / 1000.0 + np.array([0.0, 0.0, 0.0002], dtype=np.float64)
    paddle_art.set_world_pose(position=stand_pos_m.astype(np.float32), orientation=q_wxyz)
    paddle_art.set_linear_velocity(np.zeros(3, dtype=np.float32))
    paddle_art.set_angular_velocity(np.zeros(3, dtype=np.float32))

    pq = np.zeros(paddle_art.num_dof, dtype=np.float32)
    paddle_art.set_joint_positions(pq)
    paddle_art.set_joint_velocities(np.zeros_like(pq))
    # Critical: clear any previously applied joint effort so PhysX does not latch test torque across resets.
    paddle_art.set_joint_efforts(np.zeros_like(pq))

    pkps, pkds = paddle_art.get_articulation_controller().get_gains()
    pkps, pkds = pkps.copy(), pkds.copy()
    pkps[hinge_idx] = 0.0
    pkds[hinge_idx] = float(HINGE_DAMPING_NM_S_PER_RAD)
    paddle_art.get_articulation_controller().set_gains(kps=pkps, kds=pkds)
    paddle_art.apply_action(
        ArticulationAction(
            joint_velocities=np.zeros(1, dtype=np.float32),
            joint_efforts=np.zeros(1, dtype=np.float32),
            joint_indices=np.array([hinge_idx], dtype=np.int64),
        )
    )


def is_allowed_paddle_contact(obj_prim_path: str) -> bool:
    """Only robot contacts with the opaque paddle handle (grip/retainer) are permitted."""
    return (
        "/World/Paddle/Links/paddle/Collisions/grip" in obj_prim_path
        or "/World/Paddle/Links/paddle/Collisions/retainer" in obj_prim_path
    )
