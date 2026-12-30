"""Audit a complete simulated stage against the locked generation, not just its final success rates."""
import json
import csv
from collections import defaultdict
from pathlib import Path
import numpy as np
from geometry07 import finite, choose, GRID, shift
from preview07 import START, SLOT, LENGTH, HERE, ARMS, REFRESH, TRACK, decide, axes, palm_errors, cross06
from plan07 import plans, FIELDS

EVENTS = FIELDS + ("arm job rep track camera_id q0_id noise_id reset_id image_id source axis_deg "
                   "handle_x_mm handle_y_mm handle_z_mm max_mm final_mm clean collision first_grip "
                   "first_bad first_bad_pair never_gripped peak_lat_force_N non_finite_count").split()
PARTS = ('origin','base','cmd','palm')
TRACE = "pair_id arm tick replan_tick bad grip open_mm abs_lat_N".split()+[
    f"{part}_{d}_mm" for part in PARTS for d in "xyz"]


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(path):
    with Path(path).open(encoding="utf-8-sig", newline='') as f:
        return list(csv.DictReader(f))


def idx(r):
    return r['pair_id'], r['arm']


def unique(rows, key):
    d = {}
    for r in rows:
        k = key(r)
        check(k not in d, f"duplicate {k}")
        d[k] = r
    return d


def nonempty(r, fields):
    check(all(str(r.get(k) or '').strip() for k in fields), f"empty field {idx(r)}")


def num(x):
    y = float(x)
    check(np.isfinite(y), "nonfinite")
    return y


def optional_tick(x):
    if x == 'none':
        return None
    v = int(x)
    check(0 <= v < 89, "invalid event time")
    return v


def vector(r, part):
    return np.array([num(r[f'{part}_{d}_mm']) for d in "xyz"])


def stage_plan(stage, palm_only):
    for file, expected in plans().items():
        check((HERE/file).read_text(encoding="utf8")==expected, "changed schedule")
    check(stage in ARMS and (not palm_only or stage=='M'), "stage")
    arms = ARMS[stage][:3] if palm_only else ARMS[stage]
    cases = {r['pair_id']:r for r in read(HERE/'pairs.csv') if r['stage']==stage}
    jobs = {idx(r):int(r['job']) for r in read(HERE/'order.csv') if r['stage']==stage and r['arm'] in arms}
    check(set(jobs)=={(i,m) for i in cases for m in arms}, "bad schedule")
    return arms, cases, jobs


def audit(stage, events, traces, snapshots, palm_only=False):
    arms, cases, jobs = stage_plan(stage, palm_only)
    ev, logs = unique(events, idx), unique(snapshots, idx)
    check(set(ev)==set(logs)==set(jobs), "missing or extra pair, snapshot or arm")
    grouped = defaultdict(list)
    for t in traces:
        nonempty(t, TRACE)
        grouped[idx(t)].append(t)
    check(set(grouped)==set(ev), "unexpected trace keys")
    states, resets, nominal, contract, observations = {}, {}, set(), set(), {}
    for (i,m), row in ev.items():
        nonempty(row, EVENTS)
        plan = cases[i]
        for f in FIELDS:
            if f in ['nom_x_mm','nom_y_mm','yaw_deg']:
                check(abs(num(row[f])-num(plan[f])) < 1e-6, f)
            else:
                check(row[f]==plan[f], f)
        check(int(row["job"])==jobs[i,m] and row["rep"]=="1", "job or repeat")
        check(row["track"]==TRACK and row["camera_id"]=="under-proto01", "track")
        check(int(row["non_finite_count"])==0, "nonfinite episode")
        state = row['q0_id'], row['noise_id']
        check(states.setdefault(row['anchor'], state)==state, "unpaired initial state/noise")
        source = row['source']
        check(source in ('rgbd','fallback'), "unsupported source")
        geom = None
        if source=='rgbd':
            geom = vector(row,'handle'), num(row['axis_deg'])
            axes(geom)
        else:
            check(all(row[k]=='none' for k in ('axis_deg','handle_x_mm','handle_y_mm','handle_z_mm')), "fallback fields")
        ref = tuple(row[k] for k in ("reset_id","image_id","source","axis_deg","handle_x_mm","handle_y_mm","handle_z_mm"))
        check(resets.setdefault(i,ref)==ref, "different image, pose or reset recipe")
        t = sorted(grouped[i,m], key=lambda x:int(x['tick']))
        check([int(y['tick']) for y in t]==list(range(89)), f"invalid steps {i} {m}")
        for r in t:
            check(r['bad'] in ('0','1') and r['grip'] in ('0','1'), "per-step binary labels")
        bad = next((k for k,y in enumerate(t) if int(y['bad'])),None)
        grip = next((k for k,y in enumerate(t) if int(y['grip'])),None)
        check(optional_tick(row['first_bad'])==bad and optional_tick(row['first_grip'])==grip, "first event mismatch")
        check((row['first_bad_pair']=='none')==(bad is None), "collision pair")
        mx = num(row['max_mm'])
        check(abs(max(num(y['open_mm']) for y in t)-mx)<1e-4 and abs(num(t[-1]['open_mm'])-num(row['final_mm']))<1e-4, "door mismatch")
        forces = [num(y['abs_lat_N']) for y in t]
        peak = num(row['peak_lat_force_N'])
        check(min(forces)>=0 and abs(max(forces)-peak)<1e-4, "force mismatch")
        clean = int(bad is None and mx>=120.)
        check(int(row['clean'])==clean and int(row['collision'])==int(bad is not None)
              and int(row['never_gripped'])==int(grip is None), "bad outcome label")
        pos = {p:np.stack([vector(y,p) for y in t]) for p in PARTS}
        s = logs[i,m]
        check(s['tick']==START and s['slot']==SLOT and s['pre_step'] is True, "decision time")
        check(s['preview_source']=='decoded_r24' and s['residual'] is False, "unexpected adapter")
        check(s['control_ms']>=0 and np.isfinite(s['control_ms']),"runtime")
        check(s['pose_edit_rad']==0 and s['hand_edit_rad']==0 and s['prior_edit_mm']==0, "unauthorized edits")
        for k in ['plan_id','state_id','config_id']:
            check(isinstance(s[k],str) and len(s[k])>=8 and s[k]!='none', "missing snapshot fingerprint")
        contract.add(s["config_id"])
        info = {}
        if geom is None:
            check(s['tables'] is None and s['errors'] is None, "fallback uses predictions")
            u = 0.
        else:
            err = palm_errors(pos['origin'][START],pos['base'][START:],geom)
            check(np.max(abs(err-finite(s['errors'],(2,))))<.002, "time, units or reference frame mismatch")
            info['now'], info['plan'] = map(float,err)
            tables = s['tables']
            if not palm_only:
                check(isinstance(tables,dict) and set(tables)=={'current','preview'}, "both shadow tables required")
                for tag,tab in tables.items():
                    info[tag] = choose(tab)
                info['avoid'] = choose(tables['preview'],False)
                nominal.add(s["template_id"])
            u = decide(m,err,tables)
        check(abs(u-num(s['delta']))<1e-6, "incorrect treatment")
        for a,b in zip(REFRESH,(*REFRESH[1:],89)):
            origin = pos['origin'][a]
            check(all(int(x['replan_tick'])==a for x in t[a:b]),"refresh cursor")
            check(np.max(abs(pos['origin'][a:b]-origin))<.001, "moving reference")
            if a:
                check(np.linalg.norm(origin-pos['palm'][a-1])<.05,"origin must use pre-action measured FK")
            v = pos['base'][a:b]
            if a==START and geom is not None:
                expected = shift(v, axes(geom)[1][:,1], u, LENGTH)
            else:
                expected = cross06.constrain(v, origin, a, 'band', geom)
            check(np.max(abs(pos['cmd'][a:b]-expected))<.002, f"wrong intervention {i} {m} at {a}")
        observations[i,m] = dict(clean=clean,collision=int(bad is not None),miss=int(grip is None),
            early=int(bad is not None and bad<=34),pre=int(bad is not None and bad<24),
            inside=int(bad is not None and 24<=bad<=33),at34=int(bad==34),
            late=int(bad is not None and bad>34),opened=int(mx>=120),max_mm=mx,peak=peak,
            first_bad=bad,first_grip=grip,peak_tick=int(np.argmax(forces)),bad_steps=sum(int(x['bad']) for x in t),
            u=u,latency=float(s['control_ms']),info=info,prefix=pos['palm'][:24],block=pos['base'][24:34],
            plan_id=s['plan_id'], state_id=s['state_id'])
    check(len(set(s[0] for s in resets.values()))==len(cases), "duplicate reset recipe")
    check(len(set(s[1] for s in states.values()))==len(states), "duplicate noise across anchors")
    check(len(contract)==1 and (not nominal or (len(nominal)==1 and len(next(iter(nominal)))>=8)), "changing adapter or training template")
    return arms, cases, observations


def load(root, stage, palm_only=False):
    p = Path(root)
    with (p/'snapshots.jsonl').open(encoding='utf8') as f:
        logs = [json.loads(line) for line in f if line.strip()]
    return audit(stage,read(p/'events.csv'),read(p/'trace.csv'),logs,palm_only)
