"""Run 007 adapter. Pure decisions at the first approach block, before any of it is executed.
Inputs: measured FK, decoded plan, training reference and registered geometry. No evaluator.
"""
import sys
from pathlib import Path
import numpy as np
from geometry07 import finite, frame, shift, choose, hypotheses, GRID

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'006-direction'))
import cross06
from axis06 import REFRESH, PUSH

TRACK = "under-proto01__base-3facdb7d__u1-94679413"
ARMS = {"M":("A","B","C","N","P","O"), "G":("A","N","P","O")}
START, LENGTH, SLOT = 24, 10, 6
D_NOW, D_PLAN = -147.992155, -143.308209  # 005 M profile[23], profile[30]
PALM_DEAD = 5.
NAMES = dict(A="band", B="palm_now", C="palm_plan", N="fk_now", P="fk_plan", O="avoid_only")


def axes(geom):
    h, deg = geom
    r = frame(np.r_[cross06.tangent(deg), 0.])
    return finite(h, (3,)), r


def palm_errors(palm, base, geom):
    h, r = axes(geom)
    return np.array([(finite(palm, (3,))-h)@r[:,1]-D_NOW,
                     (finite(base[SLOT], (3,))-h)@r[:,1]-D_PLAN])


def decide(arm, errors, tables=None):
    """u>0 inward. Current-only B,N never access the plan term in the decision."""
    if arm not in NAMES:
        raise ValueError("unknown arm")
    if arm == "A":
        return 0.
    if arm in ("B","C"):
        e = float(errors[0 if arm=="B" else 1])
        if not np.isfinite(e):
            raise ValueError("missing palm signal")
        u = -np.sign(e)*np.clip(abs(e)-PALM_DEAD, 0., GRID[-1])
        return float(.5*np.round(2*u))
    if tables is None:
        raise ValueError("missing FK candidate tables")
    return choose(tables["current" if arm=="N" else "preview"], arm!="O")["delta"]


def at_refresh(arm, tick, base, palm, geom, tables=None):
    """Call once per refresh, on valid decoded [T,3] mm. Returns new array and audit data.
    tables from geometry07.hypotheses at r=24. Can be added offline on A/B/C snapshots.
    """
    if arm not in NAMES or tick not in REFRESH:
        raise ValueError("bad arm/tick")
    v = cross06.block(base)
    if not min(40, 89-tick) == len(v):
        raise ValueError("strip padding only, retain all valid rows")
    finite(palm, (3,))
    if tick != START:
        return cross06.constrain(v, palm, tick, "band", geom), None
    if geom is None:
        return v.copy(), dict(delta=0., errors=None, tables=None)
    err = palm_errors(palm, v, geom)
    u = decide(arm, err, tables)
    audit = dict(delta=u, errors=err.tolist(), tables=None)
    if tables is not None:
        audit["tables"] = {k:finite(tables[k], (len(GRID), 2)).tolist()
                           for k in ("current","preview")}
    return shift(v, axes(geom)[1][:,1], u, LENGTH), audit
