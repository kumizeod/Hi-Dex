"""Artificial records for validating the audit and cluster statistics. Never use as outcomes."""
import json
import unittest
import numpy as np
from audit07 import audit, read, stage_plan
from geometry07 import grid_distance, box_distance, GRID, hypotheses
from preview07 import HERE, TRACK, REFRESH, at_refresh, axes
from score07 import summarize
from swing07 import schedule, score, intervene, NOMINAL
from test_geometry07 import simple


def fake(stage):
    _,cases,jobs=stage_plan(stage,False)
    events,trace,logs=[],[],[]
    tabs=hypotheses(*simple(-4.))
    for (i,m),id_ in jobs.items():
        c=cases[i]
        fail = m=='N' and i.endswith(('t','bp'))
        fallback = i in ('G01s','M01b0')
        geom=None if fallback else (np.zeros(3),float(c['yaw_deg']))
        s='none' if fallback else '0'
        events.append(dict(**c,job=str(id_),arm=m,rep='1',track=TRACK,camera_id='under-proto01',
            q0_id=c['anchor'],noise_id=c['seed'],reset_id=i,image_id=i,source='fallback' if fallback else 'rgbd',
            axis_deg='none' if fallback else c['yaw_deg'],handle_x_mm=s,handle_y_mm=s,handle_z_mm=s,
            max_mm='120.0',final_mm='120.0',clean='0' if fail else '1',collision='1' if fail else '0',
            first_grip='32',first_bad='33' if fail else 'none',first_bad_pair='mock' if fail else 'none',
            never_gripped='0',peak_lat_force_N='1.',non_finite_count='0'))
        origin=np.array([148.,0.,0.])
        for r,e in zip(REFRESH,(*REFRESH[1:],89)):
            v=np.repeat(np.array([[144.,0.,0.]]),min(40,89-r),axis=0)
            cmd,rec=at_refresh(m,r,v,origin,geom,tabs)
            if rec is not None:
                logs.append(dict(pair_id=i,arm=m,tick=24,slot=6,pre_step=True,**rec,preview_source='decoded_r24',
                    residual=False,pose_edit_rad=0,hand_edit_rad=0,prior_edit_mm=0,plan_id='synthetic',state_id='synthetic',
                    config_id='synthetic',template_id='synthetic',control_ms=1.))
            for k in range(r,e):
                tr=dict(pair_id=i,arm=m,tick=str(k),replan_tick=str(r),bad='1' if fail and k==33 else '0',grip='1' if k>=32 else '0',
                        open_mm='120.0' if k>=75 else '0.0',abs_lat_N='1.')
                for name,x in zip(('origin','base','cmd','palm'),(origin,v[k-r],cmd[k-r],origin)):
                    tr.update({name+'_'+a+'_mm':str(b) for a,b in zip('xyz',x)})
                trace.append(tr)
    return events,trace,logs


class TestScore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.events,cls.steps,cls.logs=fake("G")

    def test_order(self):
        self.assertEqual(len(stage_plan('M',False)[-1]),432)
        self.assertEqual(len(stage_plan('M',True)[-1]),216)
        self.assertEqual(len(stage_plan('G',False)[-1]),64)
        self.assertEqual(read(HERE/'swing.csv'),[{k:str(x) for k,x in j.items()} for j in schedule()])

    def test_audit_and_pairing(self):
        res=summarize(*audit("G",self.events,self.steps,self.logs))
        json.dumps(res,allow_nan=False)
        c=res["groups"]["guard2"]["comparisons"]["P-N"]
        self.assertEqual((c["anchors"],len(c["wins"]),c["net"]),(8,8,1.))
        self.assertEqual(res["shadow"]["stock"]["fallback"],1)
        self.assertEqual(res["groups"]["stock"]["counts"]["A"]["clean"],8)

    def test_corruption(self):
        for k,v in [('pre_step',False),('slot',7),('prior_edit_mm',.1),('delta',-9)]:
            with self.assertRaises(ValueError):
                audit('G',self.events,self.steps,[dict(self.logs[0],**{k:v})]+self.logs[1:])
        bad=[dict(self.steps[0],cmd_y_mm='8')]+self.steps[1:]
        with self.assertRaises(ValueError):
            audit('G',self.events,bad,self.logs)
        for rows in [self.events[:-1],self.events+[self.events[0]]]:
            with self.assertRaises(ValueError):
                audit('G',rows,self.steps,self.logs)

    def test_sdf_equivalence(self):
        rng=np.random.default_rng(700)
        x=rng.normal(size=(20,50,3))
        y=np.arange(1,21)/20
        b=[1.,0.,-1.,4.,2.,3.]
        base=np.stack([box_distance(x+np.outer(y*u,[0.,1.,0.])[:,None,:],b) for u in GRID])
        np.testing.assert_allclose(grid_distance(x,y,b),base,atol=1e-10)

    def test_paddle(self):
        rows,logs=[],[]
        tables={k:t.tolist() for k,t in hypotheses(*simple(-4.)).items()}
        for j in schedule():
            rows.append(dict(**j,source='rgbd',reset_id=j['pair_id'],image_id=j['pair_id'],
                noise_id=j['seed'],clean='1',first_grip='32',first_bad='none',max_deg='5',non_finite_count='0'))
            _,_,u=intervene(j['arm'],np.zeros((10,3)),NOMINAL,tables)
            logs.append(dict(**j,tick=j['start'],pre_step=True,residual=False,delta=u,tables=tables,
                 plan_id='synthetic',template_id='synthetic',config_id='synthetic'))
        self.assertEqual(score(rows,logs)['counts']['P']['clean'],16)
        logs[-1]['delta']=888
        with self.assertRaises(ValueError):
            score(rows,logs)


if __name__=='__main__':
    unittest.main()
