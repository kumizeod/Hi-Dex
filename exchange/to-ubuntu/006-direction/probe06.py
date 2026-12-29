"""Stage P helper. One state/refresh at a time, decoded mm, no physics."""
import numpy as np
from axis06 import PUSH, block, contrast, rms


def measure(tick, intended, flow):
    """intended[key] = [T,3] world positions before encoding.
    flow[key] = [9,T,3] after decoding x0,...,x8 in the same physical frame.
    Only the executable prefix is required. No repeated physics step.
    """
    k = 10 if tick == 24 else PUSH[tick]
    pairs = {"project05": ("rgbd05","raw")}
    if tick != 24:
        pairs.update(turn=("turn_plus","turn_minus"), shift=("shift_plus","shift_minus"))
    names = {"raw","duplicate","rgbd05"} | {n for pair in pairs.values() for n in pair}
    wanted,decoded = {},{}
    for n in names:
        wanted[n] = block(intended[n])[:k].astype(float)
        decoded[n] = np.asarray(flow[n],dtype=float)[:,:k,:]
        if (wanted[n].shape != (k,3) or decoded[n].shape != (9,k,3)
                or not np.isfinite(decoded[n]).all()):
            raise ValueError("incomplete decoded flow")
    if not np.array_equal(wanted["raw"],wanted["duplicate"]):
        raise ValueError("duplicate inputs differ")
    rows = []
    for n in sorted({1,k}):
        for j in range(9):
            dup = rms(decoded["raw"][j,:n]-decoded["duplicate"][j,:n])
            for pair,(hi,lo) in pairs.items():
                a,b = (wanted[key][:n] for key in (hi,lo))
                u,v = (decoded[key][j,:n] for key in (hi,lo))
                rt = max(rms(decoded[key][0,:n]-wanted[key][:n]) for key in (hi,lo))
                metrics = contrast(a,b,u,v,n,dup)
                rows.append(dict(tick=tick,prefix=n,step=j,probe=pair,duplicate_mm=dup,
                                 x0_roundtrip_mm=rt,**metrics))
    return rows
