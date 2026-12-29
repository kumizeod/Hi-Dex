"""Exploratory signed offsets in the previous 005 archive. Not an estimate of gains."""
from pathlib import Path
from statistics import median
import argparse
import json
import numpy as np
from audit005 import HERE, read, unique, check
from cross06 import geometry,tangent,TARGET_MM


def inspect(folder):
    events=unique([r for r in read(folder/"H/events.csv") if r["arm"]=="off"],lambda r:r["pair_id"])
    trace=unique([r for r in read(folder/"H/trace.csv") if r["arm"]=="off"],
                 lambda r:(r["pair_id"],int(r["tick"])))
    profile=json.loads((folder/"M/profile_rgbd.json").read_bytes())
    check(round(median(profile["profile_mm"][34:75]),1)==TARGET_MM,"M profile")
    result={}
    for side in ("bm","b0","bp"):
        for k in (34,44,54,64,74):
            values=[]
            gaps=[]
            for i,e in events.items():
                if not i.endswith(side):
                    continue
                r=trace[i,k]
                h,a=geometry([float(e["est_handle_"+s+"_mm"]) for s in "xyz"],
                             [float(e["est_axis_"+s]) for s in "xy"],e["detection_valid"]=="1")
                t=tangent(a)
                p=np.array([float(r["palm_"+s+"_mm"]) for s in "xy"])
                values.append(float((p-h[:2])@[-t[1],t[0]]-TARGET_MM))
                gaps.append(float(r["middle_pane_clr_mm"]))
            check(len(values)==16,"missing layout")
            result[side+"_"+str(k)]=dict(median_inward_error_mm=round(median(values),4),
                                         median_middle_gap_mm=round(median(gaps),4))
    return result


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("archive",type=Path,nargs="?",default=HERE.parents[1]/"from-ubuntu"/"005-rail")
    print(json.dumps(inspect(cli.parse_args().archive),indent=2,allow_nan=False))
