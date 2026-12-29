"""Run 006 v2. Controlled command generation and causal RGB-D / FK wrappers.
XYZ = world palm positions [T,3] mm, rows start at physical refresh r.
No simulator/IK calls here. Pass only the valid rows, leaving masks untouched.
"""
import numpy as np
from axis06 import PUSH, REFRESH, axis_angle, block, contrast

MODES = ("plain","axis","band")
TARGET_MM = -143.3
DEADBAND_MM = 1.0
LIMIT_MM = 2.0
RAMP = 5


def tangent(deg):
    if not np.isfinite(deg) or abs(deg)>6.0:
        raise ValueError("invalid angle")
    a = np.deg2rad(deg)
    return np.array([-np.sin(a), np.cos(a)])


def _origin(xyz):
    p = np.asarray(xyz, dtype=float)
    if p.shape != (3,) or not np.isfinite(p).all():
        raise ValueError("bad world xyz")
    return p


def _length(x,r):
    if r not in REFRESH or len(x)>89-r or len(x)<PUSH.get(r,1):
        raise ValueError("need valid, unpadded rows starting at the refresh tick")
    return min(len(x),78-r) if r in PUSH else 0


def set_command(raw,r,command_deg):
    """Experimental input only. Absolute heading in XY, not an additive yaw.
    Keep first target, Z and signed world-Y progress schedule. Do not read scene yaw.
    """
    v = block(raw)
    k = _length(v,r)
    out = v.copy()
    if k:
        first = v[0,:2].astype(float)
        ds = v[:k,1].astype(float)-first[1]
        out[:k,:2] = first + ds[:,None]*tangent(command_deg)
        out[k:,:2] += out[k-1,:2]-v[k-1,:2]
    return out


def geometry(handle_mm,signed_xy,detected=True):
    """One shared estimate per closed-door image. Reject for ALL modes together."""
    if not detected:
        return None
    deg = axis_angle(signed_xy)
    h = np.asarray(handle_mm,dtype=float)
    if deg is None or h.shape!=(3,) or not np.isfinite(h).all():
        return None
    return h.copy(), deg


def constrain(base,palm_mm,r,mode,geom):
    """Correction after Base. Prediction along rail retained. No force/GT input.
    Static target distance is the rounded median in 005 M at ticks 34..74.
    """
    if mode not in MODES:
        raise ValueError("bad mode")
    v = block(base)
    k = _length(v,r)
    out = v.copy()
    if not k or mode=="plain" or geom is None:
        return out
    p = _origin(palm_mm)[:2]
    h, angle_deg = geom
    t = tangent(angle_deg)
    n = np.array([-t[1],t[0]])
    ds = (v[:k,:2].astype(float)-p) @ t
    dn = 0.
    if mode=="band":
        now = float((p-_origin(h)[:2])@n)
        error = TARGET_MM-now
        dn = np.sign(error)*min(LIMIT_MM, max(0.,abs(error)-DEADBAND_MM))
    ramp = np.minimum(1., np.arange(1,k+1)/RAMP)
    out[:k,:2] = p+ds[:,None]*t+(ramp*dn)[:,None]*n
    out[k:,:2] += out[k-1,:2]-v[k-1,:2]
    return out


def progress_probes(raw,r,turn_plus,turn_minus):
    """Offline positive control for P, same contrast RMS as turn +/- over 10 slots.
    Along nominal +Y. Do not execute these probes. Keep first point and Z.
    """
    v = block(raw)
    if r not in (34,44,54,64):
        raise ValueError("P+ needs a 10-slot push refresh")
    k = _length(v,r)
    d = (block(turn_plus)[:10,:2].astype(float)-block(turn_minus)[:10,:2])*.5
    y = v[:k,1].astype(float)-float(v[0,1])
    span = np.linalg.norm(y[:10])
    if span<1. or np.linalg.norm(d)<.1:
        return None
    scale = np.linalg.norm(d)/span
    if scale>.25:
        return None
    result = {}
    for label,sign in (("more",1),("less",-1)):
        out = v.copy()
        out[:k,1] += sign*scale*y
        out[k:,1] += sign*scale*y[-1]
        result[label]=out
    return result


def progress_gain(probes, decoded_more, decoded_less, repeat_rms):
    """Pass x8 decoded physical positions and matching output noise for the prefix."""
    p,m = probes["more"],probes["less"]
    info = contrast(p,m,decoded_more,decoded_less,10,repeat_rms)
    info["signed_last_mm"]=float(decoded_more[9,1]-decoded_less[9,1])
    return info
