"""Geometry-only adapter for 005. XYZ in base frame millimetres, angles in degrees.
Requires NumPy. No simulator value is read here. Pass only the selected frame.
"""
import numpy as np


def v3(v):
    a = np.asarray(v, dtype=np.float64)
    if a.shape != (3,) or not np.isfinite(a).all():
        raise ValueError("expected finite xyz")
    return a


def frame(handle_closed_mm, opening_direction):
    """Right-handed basis. X = signed rail, Y = Z cross X, Z = base up."""
    t = v3(opening_direction).copy()
    t[2] = 0.
    span = np.linalg.norm(t)
    if span < 1.e-8:
        raise ValueError("missing signed horizontal axis")
    t /= span
    return v3(handle_closed_mm).copy(), t, np.array([-t[1], t[0], 0.])


def pivot_shift(handle_minus_pivot_mm, yaw_deg):
    """RESET ONLY. Translation to undo the handle's orbital displacement."""
    xyz = v3(handle_minus_pivot_mm)
    a = np.deg2rad(float(yaw_deg))
    if not np.isfinite(a):
        raise ValueError("invalid yaw")
    c, s = np.cos(a), np.sin(a)
    return xyz - np.array([[c, -s, 0.], [s, c, 0.], [0., 0., 1.]]) @ xyz


def fit_normal(palm_mm, closed_handle_mm, signed_axis):
    """Median normal coordinate by aligned script tick across training demos.
    Caller must establish train IDs, tick alignment, and the observation source.
    """
    x = np.asarray(palm_mm, dtype=float)
    h, u = np.asarray(closed_handle_mm), np.asarray(signed_axis)
    if (x.ndim != 3 or x.shape[1:] != (89, 3) or not len(x)
            or h.shape != u.shape or h.shape != (len(x), 3)
            or not np.isfinite(x).all()):
        raise ValueError("need [N,89,3], [N,3], [N,3]")
    normal = np.stack([frame(o, v)[2] for o, v in zip(h, u)])
    distances = np.sum((x - h[:, None, :]) * normal[:, None, :], axis=2)
    return np.median(distances, axis=0)


def project(world_mm, future_ticks, refresh_tick, geometry, profile_mm):
    """Change future palm XYZ only. Off/fallback = geometry None.
    Pass physical target ticks, not horizon offsets. No state carried across calls.
    """
    p = np.asarray(world_mm)
    k = np.asarray(future_ticks)
    if (p.ndim != 2 or p.shape[1] != 3 or not np.isfinite(p).all()
            or p.dtype.kind != "f" or k.dtype.kind not in "iu"
            or k.shape != (len(p),) or not 0 <= refresh_tick <= 88
            or np.any(k < refresh_tick) or np.any(k[1:] < k[:-1])):
        raise ValueError("bad positions, target times or refresh tick")
    out = p.copy()
    if geometry is None or not 24 <= refresh_tick <= 77:
        return out
    h, _, n = frame(*geometry)
    profile = np.asarray(profile_mm, dtype=float)
    if profile.shape != (89,) or not np.isfinite(profile).all():
        raise ValueError("bad reference profile")
    valid = (k >= 24) & (k <= 77)
    ticks = k[valid].astype(int)
    # Smooth entry/exit in absolute target time; never disturb retraction.
    u = np.clip(np.minimum(ticks - 24, 78 - ticks) / 10., 0., 1.)
    weight = u * u * (3. - 2. * u)
    error = profile[ticks] - (p[valid] - h) @ n
    delta = weight * np.clip(error, -10., 10.)
    out[valid] = p[valid] + delta[:, None] * n
    return out
