"""Reconstruct 006-X Band actuation and the exploratory palm signal. No 007 outcomes."""
import argparse
import hashlib
import json
import numpy as np
from audit07 import read, unique, check, vector
from preview07 import HERE, D_NOW, D_PLAN, REFRESH, at_refresh, SLOT, START


def run(xdir, profile):
    for name, wanted in [('axis06.py','5ad50edf0fa2a73d5f0652c4effebd6df735f8dd764ff5cf465466e9ec8f0808'),
                         ('cross06.py','2c3463484d6f2c53a34b8c718bcc1c529ef2c294188d0ee8fb8e21812c4197eb')]:
        code = (HERE.parent/'006-direction'/name).read_text(encoding='utf8')
        check(hashlib.sha256(code.encode()).hexdigest()==wanted, 'different 006 code')
    p = json.loads(profile.read_bytes())
    check(p['n_train_valid']==48 and abs(p['profile_mm'][23]-D_NOW)<1e-5 and
          abs(p['profile_mm'][30]-D_PLAN)<1e-5, '005 M template')
    trials = unique([r for r in read(xdir/'events.csv') if r['arm']=='band'],lambda r:r['pair_id'])
    tr = unique([r for r in read(xdir/'trace.csv') if r['arm']=='band'],lambda r:(r['pair_id'],int(r['tick'])))
    check(len(trials)==32 and len(tr)==32*89,'X data')
    flags, hits, deviations = [set(),set()],set(),[]
    for i,r in trials.items():
        geom = (vector(r,'handle'),float(r['axis_deg']))
        if r['first_bad']!='none' and int(r['first_bad'])<=34:
            hits.add(i)
        for a,b in zip(REFRESH, (*REFRESH[1:],89)):
            segment = [tr[i,k] for k in range(a,b)]
            check(all(int(s['replan_tick'])==a for s in segment),'wrong cursor')
            palm = vector(segment[0],'origin')
            base = np.stack([vector(s,'base') for s in segment])
            # Only the prefix was logged. Unexecuted tail cannot affect this check.
            arr = np.pad(base,((0,min(40,89-a)-len(base)),(0,0)),mode='edge')
            cmd,log = at_refresh('A',a,arr,palm,geom)
            deviations.append(float(np.max(abs(cmd[:len(base)]-np.stack([vector(s,'cmd') for s in segment])))))
            if a==START:
                check(np.linalg.norm(palm-vector(tr[i,23],'palm'))<.05 and a+SLOT==30,'time convention')
                for k,x in enumerate(log['errors']):
                    if x>6.:
                        flags[k].add(i)
    check(max(deviations)<.002 and len(hits)==4 and flags[1]==hits and flags[0]-hits=={'X06e1u0','X06e1u1'}
          and not hits-flags[0], '006 reproduction')
    print('006-X Band 32 episodes, 352 refreshes, maximum prefix error (mm)',max(deviations))
    print('Exploratory >6 mm toward glass, through tick 34: now 4 TP / 2 FP, plan 4 TP / 0 FP.')
    print('16 scenes with two commands each, 8 anchors. No FK efficacy inferred.')


if __name__=='__main__':
    from pathlib import Path
    returns = HERE.parents[1]/'from-ubuntu'
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--x',type=Path,default=returns/'006-direction/X')
    ap.add_argument('--profile',type=Path,default=returns/'005-rail/M/profile_rgbd.json')
    args = ap.parse_args()
    run(args.x,args.profile)
