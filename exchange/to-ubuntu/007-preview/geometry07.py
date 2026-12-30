"""Pure NumPy near-contact geometry. Local coordinates in mm, batch dimension is time.
No simulation, filenames, task IDs, absolute ticks, rewards or measured future outcomes.
Input centres are FK proxies for collision geometry, not tactile measurements.
"""
import numpy as np

GRID = np.arange(-12, 13, dtype=float) * .5
MARGIN = 1.0
REACH = 1.0
RAMP = 4


def finite(x, shape=None):
    x = np.asarray(x, dtype=float)
    if not np.isfinite(x).all() or (shape is not None and x.shape != shape):
        raise ValueError(f"nonfinite or wrong shape {x.shape}, expected {shape}")
    return x


def frame(tangent, up=(0, 0, 1)):
    """World-from-local rotation. Column 1 is the positive correction direction."""
    s = finite(tangent, (3,))
    n = np.cross(finite(up, (3,)), s)
    if min(np.linalg.norm(n), np.linalg.norm(s)) < 1e-8:
        raise ValueError("singular frame")
    s, n = s/np.linalg.norm(s), n/np.linalg.norm(n)
    return np.column_stack((s, n, np.cross(s, n)))


def local(xyz, origins, rotations):
    """[steps, points, 3] -> same shape, one stationary or a moving object frame."""
    x = finite(xyz)
    if x.ndim != 3 or x.shape[2] != 3:
        raise ValueError("expected a sequence of clouds")
    o = np.broadcast_to(finite(origins), (len(x), 3))
    r = np.broadcast_to(finite(rotations), (len(x), 3, 3))
    if not np.allclose(r.transpose(0, 2, 1) @ r, np.eye(3), atol=1e-6) or np.any(np.linalg.det(r) < 0):
        raise ValueError("invalid rotation")
    return (x - o[:, None, :]) @ r


def ramp(length):
    if length < 1:
        raise ValueError("empty horizon")
    return np.minimum(1., np.arange(1, length + 1, dtype=float)/RAMP)


def shift(xyz, normal, delta, length):
    """Translate a decoded block along fixed/per-step normal. Hold the last offset in unused valid suffix."""
    p = np.asarray(xyz)
    if p.dtype.kind != 'f' or p.ndim != 2 or p.shape[1] != 3 or len(p) < length:
        raise ValueError("expected floating [T,3] valid positions")
    finite(p)
    n = np.broadcast_to(finite(normal), (length, 3))
    if not np.allclose(np.linalg.norm(n, axis=1), 1, rtol=0, atol=1e-6):
        raise ValueError("nonunit normal")
    if not np.isfinite(delta) or abs(delta) > GRID[-1]:
        raise ValueError("invalid correction")
    out = p.copy()
    inc = delta * ramp(length)[:, None] * n
    out[:length] += inc
    out[length:] += inc[-1]
    return out


def box_distance(x, box):
    """Signed point distance to local AABB. Box is [centre xyz, positive half-sizes xyz]."""
    b = finite(box, (6,))
    if np.any(b[3:] <= 0):
        raise ValueError("nonpositive box")
    d = np.abs(x - b[:3]) - b[3:]
    return np.sqrt(np.sum(np.maximum(d, 0)**2, axis=-1)) + np.minimum(0, d.max(axis=-1))


def grid_distance(x, a, box):
    """Same signed distance, reusing components orthogonal to all candidate displacements."""
    b = finite(box, (6,))
    if np.any(b[3:] <= 0):
        raise ValueError("nonpositive box")
    ds = np.abs(x[..., 0]-b[0])-b[3]
    dz = np.abs(x[..., 2]-b[2])-b[5]
    dn = np.abs(x[None, ..., 1]-b[1] + GRID[:,None,None]*a[None,:,None])-b[4]
    lateral = np.maximum(ds, 0.)**2 + np.maximum(dz, 0.)**2
    inside = np.minimum(np.maximum(np.maximum(ds, dz), dn), 0.)
    return np.sqrt(lateral + np.maximum(dn, 0.)**2) + inside


def table(centres, radii, pad, forbidden, target):
    """Return [25,2] of minimum forbidden clearance and terminal approach gap for each delta.
    Row 0 of centres is measured NOW. Remaining rows are the hypothesis for a single prefix.
    Midpoints reduce aliasing but are no continuous collision certificate.
    """
    c = finite(centres)
    if c.ndim != 3 or c.shape[2] != 3 or len(c) < 3:
        raise ValueError("expected [now + K, M, 3]")
    rad = finite(radii, (c.shape[1],))
    m = np.asarray(pad)
    if np.any(rad < 0) or m.shape != rad.shape or not np.isin(m, [0, 1]).all() or not m.any():
        raise ValueError("radii / pad membership")
    m = m.astype(bool)
    forbid = finite(forbidden)
    if forbid.ndim != 2 or forbid.shape[1] != 6 or len(forbid) < 1:
        raise ValueError("at least one forbidden box required")
    k = len(c)-1
    alpha = np.r_[0., ramp(k)]
    # Sample midpoint and end of each interval. Candidate offsets are linear between endpoints.
    dense = np.stack(((c[:-1]+c[1:])*.5, c[1:]), axis=1).reshape(2*k, len(rad), 3)
    a = np.stack(((alpha[:-1]+alpha[1:])*.5, alpha[1:]), axis=1).reshape(-1)
    clear = np.full(len(GRID), np.inf)
    for b in forbid:
        clear = np.minimum(clear, (grid_distance(dense, a, b) - rad).min(axis=(1, 2)))
    tail = int(np.ceil(.4*k))
    tip = dense[-2*tail:, m, :]
    gap = (grid_distance(tip, a[-2*tail:], target) - rad[m]).min(axis=(1, 2))
    return np.column_stack((clear, gap))


def choose(values, require_reach=True):
    """Nearest feasible correction. If infeasible, minimize clearance deficit, then reach deficit."""
    c, g = finite(values, (len(GRID), 2)).T
    risk = np.maximum(0., MARGIN - c)
    miss = np.maximum(0., g - REACH) if require_reach else np.zeros_like(g)
    # At exact ties prefer outward (-); round to micrometres to suppress SE(3) roundoff.
    idx = int(np.lexsort((GRID, np.abs(GRID), np.round(miss, 3), np.round(risk, 3)))[0])
    mid = len(GRID)//2
    return dict(delta=float(GRID[idx]), clear0=float(c[mid]), gap0=float(g[mid]),
                clear1=float(c[idx]), gap1=float(g[idx]),
                infeasible=int(risk[idx] > .0005 or miss[idx] > .0005))


def template(demos):
    """Matched training clouds in local frames [examples,1+K,M,3], aligned at pre-action."""
    a = finite(demos)
    if a.ndim != 4 or a.shape[-1] != 3 or len(a) < 1:
        raise ValueError("expected aligned training examples")
    return np.median(a[:, 1:] - a[:, :1], axis=0)


def hypotheses(now, nominal_delta, planned, radii, pad, forbidden, target):
    """Compute two candidate tables on the same snapshot. The first input path uses no policy preview."""
    p = finite(planned)
    if p.ndim != 3 or p.shape[-1] != 3:
        raise ValueError("bad FK prefix")
    c = finite(now, p.shape[1:])
    ref = c[None] + finite(nominal_delta, p.shape)
    return {name:table(np.concatenate([c[None], seq]), radii, pad, forbidden, target)
            for name,seq in (("current", ref), ("preview", p))}
