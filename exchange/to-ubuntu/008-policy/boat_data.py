"""Run 008. Passive, offline log bridge. No device imports or motion interfaces."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation

DT, H, SIDE = .05, 10, 96
ORDER = ("thumb_metacarpal", "thumb_proximal", "index_proximal",
         "middle_proximal", "ring_proximal", "pinky_proximal")
# age limits for dataset QC in seconds, not hardware limits
MAX_AGE = {"rgb": .100, "arm": .050, "hand": .100, "arm_cmd": .075, "hand_cmd": .100}
WIDTH = {"arm": 14, "hand": 6, "arm_cmd": 7, "hand_cmd": 6}


class Record:
    """Feed copies from the existing logger OFF its real-time control thread."""
    def __init__(self, domain, group, mapping):
        self.meta = dict(domain=domain, group=group, mapping=mapping, order=ORDER)
        self.rows = {}

    def add(self, name, stamp, ready, value):
        if name not in MAX_AGE:
            raise ValueError(name)
        self.rows.setdefault(name, []).append((stamp, ready, np.array(value, copy=True)))

    def save(self, path):
        data = dict(self.meta)
        for name, rows in self.rows.items():
            stamp, ready, values = zip(*rows)
            data["t_"+name] = np.asarray(stamp, np.float64)
            data["r_"+name] = np.asarray(ready, np.float64)
            data[name] = np.stack(values)
        with Path(path).open("xb") as f:
            np.savez(f, **data)


def validate(d, use_last):
    if tuple(d["order"].tolist()) != ORDER:
        raise ValueError("six channels must be mapped by name")
    if str(d["domain"]) not in ("sim", "real", "synthetic"):
        raise ValueError("domain")
    for key in ("mapping","group"):
        if not str(d[key]).strip():
            raise ValueError(key)
    names = ["rgb","arm","hand_cmd","arm_cmd"]
    if not use_last or "hand" in d:
        names.append("hand")
    for k in names:
        x, t, r = d[k], d["t_"+k], d["r_"+k]
        if len(t)<2 or t.shape != (len(x),) or t.shape != r.shape:
            raise ValueError(k+" bad samples")
        if not (np.isfinite(t).all() and np.isfinite(r).all() and
                np.all(np.diff(t)>0) and np.all(np.diff(r)>=0) and np.all(t<=r)):
            raise ValueError(k+" clock, order or availability")
        if k == "rgb":
            if x.ndim!=4 or x.shape[-1]!=3 or min(x.shape[1:3])<16 or x.dtype!=np.uint8:
                raise ValueError("expected uint8 RGB [N,H,W,3]")
        else:
            if x.shape!=(len(t), WIDTH[k]) or not np.isfinite(x).all():
                raise ValueError(k+" values")
            if k.startswith("hand") and (x.min()<0 or x.max()>1):
                raise ValueError("map six channels to [0,1] first")
            if k.startswith("arm") and not np.allclose(np.linalg.norm(x[:,3:7],axis=1),1,atol=.002):
                raise ValueError("expected xyzw unit quaternions")


def previous(d, name, at):
    # last sample actually available; deliberately no nearest-neighbour interpolation
    i = np.searchsorted(d["r_"+name], at, side="right") - 1
    age = at - d["t_"+name][i.clip(min=0)]
    ok = (i>=0) & (age<=MAX_AGE[name]) & (age>=0)
    return i.clip(min=0), ok, age


def resize(rgb):
    # Same index sampling for the shadow adapter and offline data.
    h,w = rgb.shape[-3:-1]
    y = ((np.arange(SIDE)+.5)*h/SIDE).astype(int)
    x = ((np.arange(SIDE)+.5)*w/SIDE).astype(int)
    return rgb[...,y[:,None],x,:]


def encode(arm, hand):
    ori = Rotation.from_quat(arm[:,3:7]).as_matrix()
    return np.concatenate([arm[:,:3],ori[:,:,:2].reshape(len(arm),6),arm[:,7:],hand],axis=1)


def observe(d, times, use_last=False):
    """Batch of observation pairs, [t-100ms,t]. No future command required."""
    at = np.stack([times-2*DT,times],1)
    keys = ("rgb","arm","hand_cmd" if use_last else "hand")
    ids, ages, ok = {}, {}, np.ones_like(at,dtype=bool)
    for k in keys:
        ids[k], good, age = previous(d,k,at)
        ok &= good
        ages[k] = age
    a = d["arm"][ids["arm"]]
    h = d[keys[-1]][ids[keys[-1]]]
    state = encode(a.reshape(-1,14),h.reshape(-1,6)).reshape(len(times),-1)
    ix, reverse = np.unique(ids["rgb"], return_inverse=True)
    frames = resize(d["rgb"][ix])[reverse.reshape(ids["rgb"].shape)]
    return frames, state.astype("f"), ok.all(1), a[:,-1], ages


def targets(d, times, ref):
    future = times[:,None]+np.arange(1,H+1)*DT
    ia, oa, _ = previous(d, "arm_cmd",future)
    ih, oh, _ = previous(d, "hand_cmd",future)
    cmd = d["arm_cmd"][ia]
    delta = (cmd[:,:,:3]-ref[:,None,:3])*1000
    rot0 = Rotation.from_quat(ref[:,3:7]).as_matrix()
    rot1 = Rotation.from_quat(cmd[:,:,3:7].reshape(-1,4)).as_matrix().reshape(-1,H,3,3)
    vec = Rotation.from_matrix((rot1@rot0[:,None].swapaxes(-1,-2)).reshape(-1,3,3)).as_rotvec()
    act = np.concatenate([delta,vec.reshape(len(times),H,3),d["hand_cmd"][ih]],2)
    return act.astype("f"), (oa & oh).all(1)


def episode(path,use_last=False):
    with np.load(path,allow_pickle=False) as src:
        d = dict(src)
    validate(d,use_last)
    keys = ["rgb","arm","arm_cmd","hand_cmd"] + ([] if use_last else ["hand"])
    start = max(d["r_"+k][0] for k in keys)
    last = min(d["r_"+k][-1] for k in keys)
    times = start+np.arange(2,int(np.floor((last-start)/DT+1e-8))-H+1)*DT
    if not len(times):
        raise ValueError("no complete history + target window")
    frames,state,ok,ref,ages = observe(d,times,use_last)
    act,labels = targets(d,times,ref)
    keep = ok & labels
    info = {k:str(d[k]) for k in ("domain","group","mapping")}
    info.update(file=Path(path).name, valid=int(keep.sum()), total=len(times),
                used=round(float(keep.mean()),4), hand_input="last_cmd" if use_last else "measured",
                common_span_s=round(float(last-start),3),
                rgb_change=float(np.abs(np.diff(frames[:,1].astype("f"),axis=0)).mean()) if len(times)>1 else 0.,
                age_p95_ms={k:round(float(np.percentile(a,95)*1000),2) for k,a in ages.items()},
                source_span_s={k:[float(d["t_"+k][0]),float(d["t_"+k][-1])] for k in keys},
                hand_range=np.ptp(d["hand_cmd"],axis=0).round(4).tolist())
    return info,frames[keep],state[keep],act[keep]


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("files",nargs="+")
    p.add_argument("--last-cmd",action="store_true")
    args=p.parse_args()
    bad=False
    for f in args.files:
        info,*_=episode(f,args.last_cmd)
        print(json.dumps(info))
        bad |= info["used"]<.95 or info["rgb_change"]==0 or max(info["hand_range"])<.01
    raise SystemExit(2 if bad else 0)
