"""R is a separate 64-trial revolute paddle probe. Utilities for simulation only.
No learned swing skill or assumption that a sliding-door policy can turn a hinge.
"""
import argparse
import csv
import json
import random
import numpy as np
from audit07 import read, check, unique, idx, num, optional_tick
from preview07 import HERE, decide
from geometry07 import finite, shift, GRID, frame
from score07 import paired

RADIUS = 120.0
TARGET_DEG = 5.0
STEPS = 12
MODES = ('A','N','P','O')
NOMINAL = frame([0,1,0])
DEMOS = ('e000','e007','e014','e021','e029','e036','e046','e053')


def schedule():
    rng = random.Random(700709)
    jobs = []
    for j,demo in enumerate(DEMOS):
        a = f'R{j+1:02d}'
        for s in [-1,1]:
            jobs.append(dict(pair_id=a+('m' if s<0 else 'p'),anchor=a,demo=demo,
                            seed=99771+j, offset_n_mm=s*(3.0+1.5*(j%4)), yaw_deg=(-1)**j*3.0,
                            start=24+2*(j%3)))
    rng.shuffle(jobs)
    full = []
    for r in jobs:
        arms = list(MODES)
        rng.shuffle(arms)
        for arm in arms:
            full.append(dict(**r,arm=arm,job=len(full)+1))
    return full


def advance(last_raw_mm, delta_world_mm):
    """Fixed 10-degree arc from the UNCORRECTED final approach command, with held offset.
    Pass delta_world_mm = last_corrected_mm - last_raw_mm. Wrist rotation and hand stay fixed.
    No live object pose or contact signal is used to generate the stroke.
    """
    f = np.arange(1, STEPS+1)/STEPS
    a = np.deg2rad(10.)*(3*f*f-2*f*f*f)
    d = RADIUS*(np.outer(np.sin(a),NOMINAL[:,0])+np.outer(1-np.cos(a),NOMINAL[:,1]))
    return finite(last_raw_mm,(3,))+finite(delta_world_mm,(3,))+d


def intervene(arm, unmodified_mm, local_axes, tables):
    if arm not in MODES:
        raise ValueError("unexpected arm")
    u = decide(arm,None,tables)
    q = finite(unmodified_mm,(10,3))
    z = shift(q,finite(local_axes,(3,3))[:,1],u,10)
    return z, advance(q[-1],z[-1]-q[-1]),u


def score(rows,logs):
    jobs = unique(schedule(),idx)
    rr, ll = unique(rows,idx), unique(logs,idx)
    check(set(jobs)==set(rr)==set(ll),"incomplete R or duplicate arm")
    cases,obs,frames = {},{},{}
    ids = set()
    for (i,m),j in jobs.items():
        r, s = rr[i,m], ll[i,m]
        for k,v in j.items():
            check((num(r[k])==v if isinstance(v,(float,int)) else r[k]==v),k)
        cases[i] = j
        check(r['source'] in ('rgbd','fallback'),"R source")
        evidence = (r['source'],r['image_id'],r['reset_id'],r['noise_id'],s['plan_id'])
        check(all(evidence) and frames.setdefault(i,evidence)==evidence,"different paired input")
        check(s['tick']==j['start'] and s['pre_step'] is True and s['residual'] is False,
              "R time/adapter")
        ids.add((s['config_id'],s['template_id']))
        if r['source']=='rgbd':
            for src in ['current','preview']:
                finite(s['tables'][src],(len(GRID),2))
            u = decide(m,None,s['tables'])
        else:
            check(s['tables'] is None,"fallback")
            u=0.
        check(abs(u-num(s['delta']))<1e-6, "R wrong correction")
        bad=optional_tick(r['first_bad'])
        grip=optional_tick(r['first_grip'])
        check(all(t is None or t<j['start']+10+STEPS for t in (bad,grip)), "R event time")
        peak = num(r['max_deg'])
        ok = int(bad is None and grip is not None and peak>=TARGET_DEG)
        check(int(r['clean'])==ok and int(r['non_finite_count'])==0,"R label")
        obs[i,m] = dict(clean=ok, collision=int(bad is not None),miss=int(grip is None),
                        early=int(bad is not None and bad<j['start']+10), active=int(u!=0),
                        registered=int(r['source']=='rgbd'))
    check(len(ids)==1,"changing R adapter")
    return dict(stage="R",n_layouts=len(cases),n_anchors=8,
        counts={m:{f:sum(obs[i,m][f] for i in cases) for f in obs[next(iter(cases)),m]} for m in MODES},
        contrasts={'P-'+b:paired(cases,obs,sorted(cases),'P',b) for b in ('N','A','O')})


if __name__=='__main__':
    from pathlib import Path
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--write',action='store_true')
    ap.add_argument('--score',type=Path)
    a = ap.parse_args()
    if a.write:
        jobs = schedule()
        with (HERE/'swing.csv').open('w',encoding='utf8',newline='') as f:
            w = csv.DictWriter(f,fieldnames=list(jobs[0]),lineterminator=chr(10))
            w.writeheader()
            w.writerows(jobs)
    if a.score:
        with (a.score/'snapshots.jsonl').open(encoding='utf8') as f:
            logs = [json.loads(line) for line in f if line.strip()]
        print(json.dumps(score(read(a.score/'events.csv'),logs),allow_nan=False,indent=2))
