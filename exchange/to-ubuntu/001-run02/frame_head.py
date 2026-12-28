"""Offline position-frame ablation. The output is three palm-relative waypoints.
The run01 three-point decoder, Isaac adapter and wrist-RGBD estimator are external.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation


def check(ok, message):
    if not ok:
        raise ValueError(message)


def transforms(t):
    t = np.asarray(t, dtype=float)
    check(t.shape[-2:] == (4, 4) and np.isfinite(t).all(), "Expected finite 4x4 transforms")
    r = t[..., :3, :3]
    check(np.allclose(t[..., 3, :], [0, 0, 0, 1], atol=1e-5)
          and np.allclose(r.swapaxes(-1, -2) @ r, np.eye(3), atol=2e-4)
          and (np.linalg.det(r) > .999).all(), "Invalid SE(3)")
    return t


def make_fixture(handle, rail_start, rail_end, min_span_m):
    """Three observed 3D points in base metres. Base +Z is vertical, rail is horizontal.
    rail_start -> rail_end points in the opening direction. Call once before movement.
    Reject unreliable detections upstream, including sign ambiguity and invalid depth.
    """
    points = np.asarray([handle, rail_start, rail_end], dtype=float)
    check(points.shape == (3, 3) and np.isfinite(points).all(), "Bad base points")
    x = points[2] - points[1]
    x[2] = 0
    span = np.linalg.norm(x)
    check(span >= min_span_m > 0, "Rail too short to estimate direction")
    x /= span
    z = np.array([0., 0., 1.])
    f = np.eye(4)
    f[:3, :3] = np.column_stack([x, np.cross(z, x), z])
    f[:3, 3] = points[0]
    return f


def load(path, oracle=False):
    with np.load(path, allow_pickle=False) as src:
        keys = "episode group split tick pose state local fixture valid source".split()
        check(set(keys) <= set(src.files), "Need arrays " + " ".join(keys))
        d = {k: src[k] for k in keys}
    source = str(d["source"].item())
    check(source == ("oracle" if oracle else "rgbd"), "Check source and --oracle-diagnostic")
    n = len(d["episode"])
    for key in ("episode", "group", "split", "tick", "valid"):
        check(n and d[key].shape == (n,), "Expected a nonempty vector for " + key)
    for key in ("episode", "group", "split"):
        d[key] = np.char.strip(d[key].astype(str))
        check(np.all(d[key] != ""), "Empty ID")
    ep, gr, sp, ticks = (d[k] for k in ("episode", "group", "split", "tick"))
    check(set(sp) == {"train", "dev"}, "Train/dev only")
    check(ticks.dtype.kind in "iu" and ticks.min() >= 0 and
          len(set(zip(ep, ticks))) == n, "Bad or duplicate episode/tick")
    check(len(set(zip(ep, gr))) == len(set(ep)), "Episode has multiple layouts")
    check(len(set(zip(gr, sp))) == len(set(gr)), "Leakage across layouts")
    for k in ("state", "local"):
        v = d[k] = np.asarray(d[k], dtype=float)
        check(v.ndim == 2 and len(v) == n and v.shape[1] and np.isfinite(v).all(), "Bad " + k)
    check(d["pose"].shape == (n, 41, 4, 4), "pose must be [N,41,4,4]")
    d["pose"] = transforms(d["pose"])
    check(np.isin(d["valid"], [0, 1]).all(), "valid must be binary")
    ok = d["valid"] = d["valid"].astype(bool)
    check(d["fixture"].shape == (n, 4, 4), "fixture must be [N,4,4]")
    d["fixture"] = np.where(ok[:, None, None], d["fixture"], np.eye(4))
    f = d["fixture"] = transforms(d["fixture"])
    for e in set(ep):
        m = ep == e
        check(ok[m].all() or not ok[m].any(), "valid changed after reset")
        check(np.allclose(f[m], f[m][0], atol=1e-6, rtol=0), "Use the fixed initial frame only")
    check((ok & (sp == "train")).any(), "No valid training frames")
    return d


def relative(a, b):
    """T_a_b for a batch of base-frame poses. Inputs are expressed in metres."""
    rt = a[..., :3, :3].swapaxes(-1, -2)
    d = (rt @ (b[..., :3, 3] - a[..., :3, 3])[..., None])[..., 0] * 1000.
    return d, rt @ b[..., :3, :3]


def features(now, frame):
    p, r = relative(now, frame)
    return np.column_stack((p, r.reshape(-1, 9)))


def labels(pose, frame=None):
    now, target = pose[:, :1], pose[:, [10, 20, 40]]
    p, r = relative(now, target)
    if frame is not None:
        p = relative(frame[:, None], target)[0]
    w = Rotation.from_matrix(r.reshape(-1, 3, 3)).as_rotvec().reshape(-1, 3, 3)
    return np.concatenate([p, w], axis=2)


def to_palm(y, now, frame):
    out = y.copy()
    p, r = relative(now, frame)
    out[:, :, :3] = p[:, None, :] + y[:, :, :3] @ r.transpose(0, 2, 1)
    return out


def ridge(blocks, mask, target, alpha):
    x = np.column_stack(blocks)[mask]
    mean = x.mean(0)
    std = [b[mask].std(0) for b in blocks]
    scale = np.concatenate([s * np.sqrt(len(s)) for s in std])
    scale[np.concatenate(std) < 1e-6] = np.inf
    z = (x - mean) / scale
    y = target[mask].reshape(len(z), -1)
    bias = y.mean(0)
    if z.shape[1] > len(z):
        w = z.T @ np.linalg.solve(z @ z.T + alpha * np.eye(len(z)), y - bias)
    else:
        w = np.linalg.solve(z.T @ z + alpha * np.eye(z.shape[1]), z.T @ (y - bias))
    w /= scale[:, None]
    return w, bias - mean @ w


def fit(d, alpha=1.0):
    check(np.isfinite(alpha) and alpha > 0, "Bad regularization")
    ok, frame, pose = d["valid"], d["fixture"], d["pose"]
    train = d["split"] == "train"
    obs = [d["state"], d["local"]]
    geo = obs + [features(pose[:, 0], frame)]
    palm = labels(pose)
    check(np.max(np.linalg.norm(palm[:, :, :3], axis=2)) < 3000, "Check units or hand frame")
    weights = dict(alpha=alpha, source=d["source"], dims=[a.shape[1] for a in obs])
    # Match the train rows for L, G and F. Full is a diagnostic for rejected views.
    for name, blocks, y, mask in [
        ("L", obs, palm, train & ok), ("G", geo, palm, train & ok),
        ("F", geo, labels(pose, frame), train & ok), ("Full", obs, palm, train)
    ]:
        weights[name + "_W"], weights[name + "_b"] = ridge(blocks, mask, y, alpha)
    return weights


def predict(weights, method, state, local, now, frame=None):
    """One causal simulation query. frame=None explicitly invokes the shared L fallback."""
    check(method in ("L", "G", "F", "Full"), "Unknown head")
    parts = [np.asarray(v, dtype=float).reshape(-1) for v in (state, local)]
    check(np.array_equal([len(v) for v in parts], weights["dims"]), "Feature size mismatch")
    pts = transforms(now).reshape(1, 4, 4)
    if method in ("G", "F"):
        if frame is None:
            method = "L"
        else:
            frm = transforms(frame).reshape(1, 4, 4)
            parts.append(features(pts, frm)[0])
    y = (np.concatenate(parts) @ weights[method + "_W"] + weights[method + "_b"]).reshape(1, 3, 6)
    if method == "F":
        y = to_palm(y, pts, frm)
    check(np.isfinite(y).all(), "Nonfinite prediction")
    return y[0]


def evaluate(d, weights):
    dev = np.flatnonzero(d["split"] == "dev")
    out = {"source": str(d["source"].item()), "coverage": {}, "dev": {}}
    for split in ("train", "dev"):
        rows = d["split"] == split
        out["coverage"][split] = dict(episodes=len(set(d["episode"][rows])),
            valid=len(set(d["episode"][rows & d["valid"]])), rows=int(rows.sum()))
    truth = labels(d["pose"][dev])
    ep = d["episode"][dev]
    for method in ("L", "G", "F", "Full"):
        pred = np.stack([predict(weights, method, d["state"][i], d["local"][i],
                      d["pose"][i, 0], d["fixture"][i] if d["valid"][i] else None) for i in dev])
        dp = np.linalg.norm(pred[:, :, :3] - truth[:, :, :3], axis=2)
        a, b = [Rotation.from_rotvec(v[:, :, 3:].reshape(-1, 3)) for v in (pred, truth)]
        dr = np.rad2deg((a.inv() * b).magnitude()).reshape(-1, 3)
        stats = {}
        for name, err in [("mm", dp), ("deg", dr)]:
            vals = np.stack([err[ep == k].mean(0) for k in np.unique(ep)])
            stats[name + "_mean_10_20_40"] = vals.mean(0).tolist()
            stats[name + "_p90_10_20_40"] = np.percentile(vals, 90, axis=0).tolist()
        out["dev"][method] = stats
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("file", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--alpha", type=float, default=1.)
    p.add_argument("--oracle-diagnostic", action="store_true")
    args = p.parse_args()
    data = load(args.file, args.oracle_diagnostic)
    model = fit(data, args.alpha)
    report = json.dumps(evaluate(data, model), indent=2, allow_nan=False)
    args.out.mkdir(parents=True, exist_ok=False)
    np.savez(args.out / "weights.npz", **model)
    (args.out / "metrics.json").write_text(report, encoding="utf-8")
    print(report)
