"""Recount physical contact data from the completed 007, no models involved."""
import csv
from pathlib import Path

src=Path(__file__).resolve().parents[2]/"from-ubuntu"/"007-preview"/"M"/"events.csv"
with src.open(encoding="utf-8-sig",newline="") as f:
    rows=list(csv.DictReader(f))
assert len(rows)==432
for a in "ABCNPO":
    roll=[r for r in rows if r["arm"]==a]
    assert len(roll)==len({r["pair_id"] for r in roll})==72
    ok=[r for r in roll if int(r["clean"])]
    assert all(int(r["grip_steps"])==int(r["one_finger_grip_steps"])+int(r["two_finger_grip_steps"])>0 for r in ok)
    both=[int(r["two_finger_grip_steps"]) for r in ok]
    print(a,dict(clean=len(ok),clean_without_simultaneous_dual=both.count(0),
                 clean_with_dual=len(ok)-both.count(0),dual_ticks=sum(both),
                 grasp_ticks=sum(int(r["grip_steps"]) for r in ok)))
