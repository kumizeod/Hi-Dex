"""Independent, post-rollout Isaac scorer. No access from the policy process."""
import argparse
import json
import numpy as np

# Per-tick evaluation signals, not inputs. Millimetres. Fixed 20 Hz.
def score(d):
    keys = ("time","bottom_mm","goal_xy_err_mm","tilt_deg","support",
            "touch_hand","thumb","index","retreated","forbidden",
            "speed_mm_s","spin_deg_s")
    v = {k: np.asarray(d[k],float) for k in keys}
    n=len(v["time"])
    if n<11 or any(x.shape!=(n,) or not np.isfinite(x).all() for x in v.values()):
        raise ValueError("trace length or non-finite values")
    if not np.allclose(np.diff(v["time"]),.05,atol=1e-4):
        raise ValueError("requires regular 20Hz log")
    for k in ("support","touch_hand","thumb","index","retreated","forbidden"):
        if not np.isin(v[k],(0,1)).all():
            raise ValueError(k)
        v[k]=v[k].astype(bool)
    if (not v["support"][0] or v["touch_hand"][0] or abs(v["bottom_mm"][0])>2 or
            v["goal_xy_err_mm"][0]<=15 or
            any(np.any(v[k]<0) for k in ("goal_xy_err_mm","tilt_deg","speed_mm_s","spin_deg_s")) or
            np.any((v["thumb"]|v["index"]) & ~v["touch_hand"])):
        raise ValueError("check initial reset and labels")
    airborne = (~v["support"]) & (v["bottom_mm"]>=30) & v["touch_hand"]
    held=np.flatnonzero(np.convolve(airborne.astype(int),np.ones(11,dtype=int),"valid")==11)
    lifted=bool(len(held))
    dual=bool(np.any(airborne & v["thumb"] & v["index"]))
    clean=not bool(np.any(v["forbidden"]))
    put=v["support"] & (v["goal_xy_err_mm"]<=15) & (v["tilt_deg"]<=10)
    stable=put & (~v["touch_hand"]) & v["retreated"] & (v["speed_mm_s"]<=5) & (v["spin_deg_s"]<=10)
    released=False
    transported=False
    if lifted:
        start=int(held[0])+10
        landed=np.flatnonzero(v["support"][start+1:])+start+1
        if len(landed):
            land=int(landed[0])
            transported=bool(put[land] and v["touch_hand"][start:land].all())
            released=bool(transported and land<=n-11 and stable[-11:].all()
                          and v["support"][land:].all())
    return dict(lift=lifted,carry=transported,release= released,clean=clean,
                success=bool(clean and released),dual_seen_in_air=dual,
                final_error_mm=float(v["goal_xy_err_mm"][-1]),
                max_bottom_mm=float(v["bottom_mm"].max()))


if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("traces",nargs="+")
    for f in a.parse_args().traces:
        with np.load(f,allow_pickle=False) as d:
            print(json.dumps(dict(trace=f,**score(d))))
