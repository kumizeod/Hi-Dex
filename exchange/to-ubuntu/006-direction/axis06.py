"""006 offline probes and simulated position adapter. World XYZ in mm.
Pass decoded positions, never normalized parameters or raw IK/joint targets.
No state, simulator API or randomness. NumPy only.
"""
import math
import numpy as np

PUSH = {34:10, 44:10, 54:10, 64:10, 74:4}
REFRESH = (0,10,12,20,24,*PUSH,78)
ARMS = ("off","pre","post","reverse")


def axis_angle(xy):
    """Signed yaw from nominal +Y in world coordinates. Invalid => explicit fallback."""
    if xy is None:
        return None
    t = np.asarray(xy, dtype=float)
    if t.shape != (2,) or not np.isfinite(t).all() or np.linalg.norm(t) < 1e-8:
        return None
    a = math.degrees(math.atan2(-t[0],t[1]))
    return a if abs(a) <= 6. else None


def block(x):
    v = np.asarray(x)
    if v.ndim != 2 or v.shape[1] != 3 or v.dtype.kind != "f" or not np.isfinite(v).all():
        raise ValueError("expected finite floating [T,3] positions in mm")
    return v


def turn(x, palm_mm, tick, deg):
    """Swap heading of forward displacements by deg about THIS refresh's palm.
    Inputs start at tick and are consecutive. Hold the last correction after
    physical tick 77 in unexecuted suffix. Tick 78 gets a fresh raw replan.
    """
    v = block(x)
    p = np.asarray(palm_mm,dtype=float)
    if p.shape != (3,) or not np.isfinite(p).all() or tick not in REFRESH:
        raise ValueError("bad refresh origin / tick")
    out = v.copy()
    if tick not in PUSH or deg is None:
        return out
    if not math.isfinite(deg) or abs(deg)>6 or len(v)<PUSH[tick]:
        raise ValueError("bad yaw or insufficient horizon")
    if deg == 0:
        return out
    a = math.radians(deg)
    c,s = math.cos(a), math.sin(a)
    n = min(len(v),78-tick)
    d = v[:n,:2].astype(float) - p[:2]
    shift = d @ np.array([[c-1.,s],[-s,c-1.]])
    out[:n,:2] += shift
    out[n:,:2] += shift[-1]
    return out


def apply(arm, site, x, palm_mm, tick, estimated_deg):
    """Use at both pre and post sites. Only one or neither will be active."""
    if arm not in ARMS or site not in ("pre","post"):
        raise ValueError("unknown arm / injection site")
    if (site == "pre" and arm == "pre") or (site == "post" and arm in ("post","reverse")):
        a = -estimated_deg if arm == "reverse" and estimated_deg is not None else estimated_deg
        return turn(x, palm_mm, tick, a)
    return block(x).copy()


def rms(v):
    return float(np.sqrt(np.mean(np.sum(v*v,axis=1))))


def probes(x, palm_mm, tick):
    """P only. Translation control has the same +/- contrast RMS over the prefix."""
    v = block(x)
    k = PUSH[tick]
    pos,neg = (turn(v,palm_mm,tick,a) for a in (4.5,-4.5))
    s = rms((pos[:k,:2].astype(float)-neg[:k,:2])*.5)
    tp,tm = v.copy(),v.copy()
    tp[:,0] -= s
    tm[:,0] += s
    return dict(turn_plus=pos,turn_minus=neg,shift_plus=tp,shift_minus=tm)


def contrast(x_plus,x_minus,y_plus,y_minus,k,noise_mm=0.):
    """Compare one fixed physical input difference with decoded output change.
    Keep the denominator fixed across flow steps. A small input is uninformative.
    """
    arrays = [block(x)[:k,:2].astype(float) for x in (x_plus,x_minus,y_plus,y_minus)]
    if k<1 or any(len(x)!=k for x in arrays) or not math.isfinite(noise_mm) or noise_mm<0:
        raise ValueError("bad prefix / noise")
    u, w = arrays[0]-arrays[1], arrays[2]-arrays[3]
    den, out = rms(u), rms(w)
    g = float((u*w).sum()/(u*u).sum()) if den >= max(.1,5*noise_mm) else None
    return dict(in_mm=den,out_mm=out,gain=g,
                orth_mm=None if g is None else rms(w-g*u),
                below_noise=bool(out<=noise_mm))
