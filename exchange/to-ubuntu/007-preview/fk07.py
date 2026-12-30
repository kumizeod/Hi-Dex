"""Kinematic point clouds for a chosen URDF subtree. World positions mm, joint angles radians.
Uses collision meshes only. Local deployment may use its existing validated FK with the same contract.
"""
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
from geometry07 import finite


def vec(s):
    return finite([float(x) for x in s.split()], (3,))


def rot(a, q):
    axis = vec(a) if isinstance(a, str) else finite(a, (3,))
    if np.linalg.norm(axis) < 1e-9:
        raise ValueError("zero axis")
    x, y, z = axis / np.linalg.norm(axis)
    K = np.array([[0.,-z,y],[z,0.,-x],[-y,x,0.]])
    q = finite(q)[..., None, None]
    return np.eye(3) + np.sin(q)*K + (1.-np.cos(q))*(K@K)


def origin(e):
    o = e.find("origin")
    if o is None:
        return np.eye(3), np.zeros(3)
    a, b, c = vec(o.get("rpy", "0 0 0"))
    return (rot([0,0,1], c) @ rot([0,1,0], b) @ rot([1,0,0], a),
            1000.*vec(o.get("xyz", "0 0 0")))


def stl(path):
    raw = Path(path).read_bytes()
    if len(raw) >= 84 and 84 + 50*int.from_bytes(raw[80:84], "little") == len(raw):
        tri = np.frombuffer(raw, dtype=[('n','<f4',3),('p','<f4',(3,3)),('a','<u2')], offset=84)
        v = tri['p'].reshape(-1,3)
    else:
        v = [[float(y) for y in s.split()[1:]] for s in raw.decode('ascii').splitlines()
             if s.strip().startswith('vertex ')]
    v = finite(v)
    if v.ndim != 2 or v.shape[1]!=3 or len(v)==0:
        raise ValueError("STL vertices missing")
    return v


def sample(points, limit=32):
    """Deterministic coverage. Radius zero, no claim of exact mesh distance."""
    v = np.unique(finite(points), axis=0)
    if limit < 6 or len(v) == 0:
        raise ValueError("bad sample size")
    ids = list(dict.fromkeys(np.r_[v.argmin(0), v.argmax(0)].tolist()))
    d = np.full(len(v), np.inf)
    def update(i):
        np.minimum(d, np.sum((v-v[i])**2, axis=1), out=d)
    for i in ids:
        update(i)
    while len(ids) < min(limit, len(v)):
        i = int(d.argmax())
        if d[i] <= 0:
            break
        ids.append(i)
        update(i)
    return v[ids]


class Subtree:
    def __init__(self, urdf, root):
        self.path = Path(urdf)
        model = ET.parse(self.path).getroot()
        self.root = root
        self.links = {e.get("name"): e for e in model.findall("link")}
        if root not in self.links:
            raise ValueError("missing hand base link")
        self.names = [root]
        self.joints = []
        self.active = []
        for link in self.names:
            for j in model.findall("joint"):
                if j.find("parent").get("link") != link:
                    continue
                kind = j.get("type")
                if kind not in ("revolute","continuous","fixed"):
                    raise ValueError("unsupported hand joint " + kind)
                name, child = j.get("name"), j.find("child").get("link")
                if child in self.names:
                    raise ValueError("not a tree")
                self.names.append(child)
                m, a = j.find('mimic'), j.find('axis')
                if kind != 'fixed' and m is None:
                    self.active.append(name)
                self.joints.append((link, child, *origin(j), kind, name,
                                    vec(a.get('xyz')) if a is not None else vec('1 0 0'), m))

    def load_samples(self, pads, limit=32, resolve=None):
        """Read STL mesh vertices (URDF metres). For non-STL provide equivalent local collision points."""
        samples = {}
        for name in self.names:
            vs = []
            for c in self.links[name].findall('collision'):
                mesh = c.find('geometry/mesh')
                if mesh is None or not mesh.get('filename').lower().endswith('.stl'):
                    raise ValueError("requires STL or custom collision adapter")
                file = mesh.get('filename')
                path = resolve(file) if resolve else self.path.parent / file
                R, p = origin(c)
                v = stl(path) * vec(mesh.get('scale','1 1 1')) * 1000.
                vs.append(v @ R.T + p)
            if vs:
                samples[name] = sample(np.concatenate(vs), limit)
        if not set(pads).issubset(samples) or not pads:
            raise ValueError("missing pad surfaces")
        return samples, np.repeat([k in pads for k in samples], [len(v) for v in samples.values()])

    def cloud(self, positions, rotations, joints, samples):
        """joints is {URDF name: [T]}. An explicitly measured passive angle overrides mimic.
        Transforms MUST refer to self.root, possibly via a fixed wrist-to-root extrinsic.
        """
        p = finite(positions)
        if p.shape != (len(p),3):
            raise ValueError("root xyz must be [T,3]")
        r = finite(rotations, (len(p),3,3))
        if not np.allclose(r.transpose(0,2,1)@r, np.eye(3), atol=1e-6) or np.any(np.linalg.det(r)<0):
            raise ValueError("bad hand orientation")
        tf = {self.root:(p,r)}
        q = {k:finite(x,(len(p),)) for k,x in joints.items()}
        for parent, child, R, u, kind, name, axis, mimic in self.joints:
            p0, r0 = tf[parent]
            rc = r0 @ R
            if kind != "fixed":
                if name not in q and mimic is not None:
                    q[name] = float(mimic.get("multiplier","1"))*q[mimic.get("joint")] + float(mimic.get("offset","0"))
                rc = rc @ rot(axis, q[name])
            tf[child] = (p0 + r0 @ u, rc)
        out = []
        for name, v in samples.items():
            pos, R = tf[name]
            out.append(pos[:,None,:] + finite(v) @ R.transpose(0,2,1))
        return np.concatenate(out,axis=1)
