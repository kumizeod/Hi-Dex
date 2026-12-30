"""Paired summaries. P minus N is primary. Confidence intervals resample anchors."""
from collections import defaultdict
import argparse
import json
from statistics import median
import numpy as np
from audit07 import load
from geometry07 import MARGIN, REACH

BOOTSTRAP = 10000
OUTPUTS = ('clean','collision','early','pre','inside','at34','late','miss','opened')


def ratio(a,b):
    return a/b if b else None


def paired(cases, obs, ids, a, b):
    da = defaultdict(list)
    wins, losses, prevented, caused = [], [], [], []
    old_success, old_fail = 0,0
    for i in ids:
        x,y = obs[i,a],obs[i,b]
        old_success += y['clean']
        old_fail += 1-y['clean']
        if x['clean']>y['clean']:
            wins.append(i)
        if x['clean']<y['clean']:
            losses.append(i)
        if x['collision']<y['collision']:
            prevented.append(i)
        if x['collision']>y['collision']:
            caused.append(i)
        da[cases[i]['anchor']].append([x[k]-y[k] for k in ('clean','collision','miss','early')])
    mat = np.array([np.mean(da[k],axis=0) for k in sorted(da)])
    rng = np.random.default_rng(700707)
    means = np.mean(mat[rng.integers(0,len(mat),(BOOTSTRAP,len(mat)))],axis=1)
    bounds = np.quantile(means,[.025,.975],axis=0).T
    return dict(n=len(ids),anchors=len(da),wins=wins,losses=losses,
                rescue_rate=ratio(len(wins),old_fail),damage_rate=ratio(len(losses),old_success),
                net=(len(wins)-len(losses))/len(ids),prevented=prevented,caused=caused,
                improved_anchors=int(sum(mat[:,0]>0)),worse_anchors=int(sum(mat[:,0]<0)),
                paired_cluster={k:[float(np.mean(mat[:,j])),*bounds[j].tolist()]
                                for j,k in enumerate(('clean','collision','miss','early'))})


def shadow(obs,ids):
    """Evaluate both estimates ONLY on A (unchanged) outcomes. No post-treatment filtering."""
    rows = [(i,obs[i,'A']) for i in ids if obs[i,'A']['info']]
    result = dict(n=len(ids),estimated=len(rows),fallback=len(ids)-len(rows))
    for field in ('now','plan','current','preview'):
        if not rows or field not in rows[0][1]['info']:
            continue
        def pred(v):
            x = v['info'][field]
            if field in ('now','plan'):
                return x>6., x< -6., x
            return x['clear0']<MARGIN, x['gap0']>REACH, -x['clear0']
        def confusion(event,j):
            tp,fp,tn,fn = [],[],[],[]
            for i,v in rows:
                pos = bool(v[event])
                hit = bool(pred(v)[j])
                dest = (tp if hit else fn) if pos else (fp if hit else tn)
                dest.append(i)
            return dict(tp=len(tp),fp=len(fp),tn=len(tn),fn=len(fn),
                        recall=ratio(len(tp),len(tp)+len(fn)),precision=ratio(len(tp),len(tp)+len(fp)),
                        false_alarm_ids=fp,missed_ids=fn)
        # 24..33 is inside the selected prefix. Tick 34 is a separate extension.
        rankpos = [pred(v)[2] for _,v in rows if v['inside']]
        rankneg = [pred(v)[2] for _,v in rows if not v['inside']]
        auc = ratio(sum((x>y)+.5*(x==y) for x in rankpos for y in rankneg),len(rankpos)*len(rankneg))
        lead = [50*(v['first_bad']-24) for _,v in rows if v['inside'] and pred(v)[0]]
        result[field] = dict(hit24_33=confusion('inside',0),early_through34=confusion('early',0),
             never_grip=confusion('miss',1),auc_inside=auc,
             flags_on_clean=sum(bool(pred(v)[0] or pred(v)[1]) for _,v in rows if v['clean']),
             median_lead_ms_if_hit=median(lead) if lead else None)
    if rows and 'preview' in rows[0][1]['info']:
        for name in ('current','preview','avoid'):
            result[name+'_shadow'] = dict(
                active_on_clean=[i for i,v in rows if v['clean'] and v['info'][name]['delta']!=0],
                active_on_fail=[i for i,v in rows if not v['clean'] and v['info'][name]['delta']!=0],
                infeasible=sum(v['info'][name]['infeasible'] for _,v in rows))
        result['disagree'] = [i for i,v in rows if v['info']['preview']['delta']!=v['info']['current']['delta']]
    return result


def summarize(arms,cases,obs):
    main = next(iter(cases.values()))['stage']=='M'
    groups = (['all','zero','negative','positive','near','far'] if main else ['stock','guard2'])
    res = dict(stage='M' if main else 'G',arms=arms,groups={},shadow={},prefix={})
    for m in arms:
        # Paired drift before the intervention, independent of outcome.
        pre,base,identity = [],[],[]
        for i in cases:
            x,y = obs[i,m],obs[i,'A']
            pre.append(float(np.max(np.linalg.norm(x['prefix']-y['prefix'],axis=1))))
            base.append(float(np.max(np.linalg.norm(x['block']-y['block'],axis=1))))
            identity.append(x['plan_id']==y['plan_id'] and x['state_id']==y['state_id'])
        res['prefix'][m] = dict(same_snapshot=sum(identity),n=len(cases),
                               pre_max_mm=max(pre),pre_p95_mm=float(np.quantile(pre,.95)),
                               plan_max_mm=max(base),plan_p95_mm=float(np.quantile(base,.95)))
    contrasts = [('P','N'),('P','A'),('P','O'),('P','C'),('C','B'),('C','A'),('B','A'),('N','A'),('O','A')]
    for g in groups:
        def member(i):
            p = cases[i]
            sign = np.sign(float(p['yaw_deg']))
            return g in ('all',p['range'],p['fixture']) or {'zero':0,'positive':1,'negative':-1}.get(g)==sign
        ids = sorted(i for i in cases if member(i))
        if g in ('all','stock','guard2'):
            res['shadow'][g]=shadow(obs,ids)
        sums = {}
        for m in arms:
            vs = [obs[i,m] for i in ids]
            record = {k:sum(v[k] for v in vs) for k in OUTPUTS}
            record.update(n=len(ids),active=sum(v['u']!=0 for v in vs),
                 peak_lat_max_N=max(v['peak'] for v in vs),peak_lat_p95_N=float(np.quantile([v['peak'] for v in vs],.95)),
                 near_threshold=[i for i in ids if abs(obs[i,m]['max_mm']-120.)<=1.],
                 bad_steps=sum(v['bad_steps'] for v in vs),median_door_mm=median(v['max_mm'] for v in vs),
                 avg_abs_correction_mm=sum(abs(v['u']) for v in vs)/len(vs),
                 control_ms_p50_p95=np.quantile([v['latency'] for v in vs],[.5,.95]).tolist())
            sums[m] = record
        paired_stats = {f'{a}-{b}':paired(cases,obs,ids,a,b) for a,b in contrasts if a in arms and b in arms}
        res['groups'][g] = dict(counts=sums,comparisons=paired_stats)
    if not main:
        res['paired_guard_change']={}
        for m in arms:
            res['paired_guard_change'][m] = {a:obs[a+'t',m]['clean']-obs[a+'s',m]['clean']
                                               for a in sorted(set(p['anchor'] for p in cases.values()))}
    return res


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=['M','G'])
    parser.add_argument('root')
    parser.add_argument('--palm-only',action='store_true',help='incomplete M diagnostic, exactly A/B/C')
    a = parser.parse_args()
    print(json.dumps(summarize(*load(a.root,a.stage,a.palm_only)),ensure_ascii=False,allow_nan=False,indent=2))
