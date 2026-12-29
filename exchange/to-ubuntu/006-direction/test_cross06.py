"""Synthetic fixtures only. Never report them as robot experiments."""
import json
import unittest
import numpy as np
from audit005 import HERE,read,heading,sc
from axis06 import REFRESH, probes, rms
import cross06 as x
import scoreX06 as score
import intent06 as lang

P=np.array([248.3,12.,130.])
V=P+np.outer(np.arange(1.,41.),[.3,3.,.1])


class Tests(unittest.TestCase):
    def test_command(self):
        for a in (0.,-4.5,4.5):
            v=x.set_command(V,34,a)
            self.assertAlmostEqual(heading(v[9,:2]-v[0,:2]),a)
            np.testing.assert_array_equal(v[0],V[0])
            np.testing.assert_array_equal(v[:,2],V[:,2])
        v=x.set_command(V[:15],74,-4.5)
        np.testing.assert_allclose(v[4:]-v[3],V[4:15]-V[3])
        with self.assertRaises(ValueError):
            x.set_command(V,74,0.)
        np.testing.assert_array_equal(x.set_command(V,24,4.5),V)

    def test_projection_idempotent(self):
        for a in (4.5,-4.5):
            t=x.tangent(a)
            g=x.geometry(P,t)
            v=x.constrain(V,P,34,"axis",g)
            self.assertAlmostEqual(heading(v[9,:2]-P[:2]),a)
            np.testing.assert_allclose(x.constrain(v,P,34,"axis",g),v)
            np.testing.assert_allclose((v[:,:2]-P[:2])@t,(V[:,:2]-P[:2])@t)
            np.testing.assert_array_equal(v[:,2],V[:,2])

    def test_bounded_feedback(self):
        h=np.array([105.,3.,145.])
        for offset,sign in ((0.,0),(.9,0),(6.,-1),(-6.,1)):
            p=P+[offset,0,0]
            v=x.constrain(V,p,34,"band",x.geometry(h,[0,1]))
            self.assertAlmostEqual(v[0,0]-p[0],sign*.4)
            self.assertAlmostEqual(v[9,0]-p[0],sign*2.)
            np.testing.assert_allclose(v[:,1:],V[:,1:])
        shift=np.array([-2.,5.,7.])
        np.testing.assert_allclose(x.constrain(V+shift,p+shift,34,"band",x.geometry(h+shift,[0,1])),v+shift)

    def test_fallback(self):
        for g in (x.geometry(P,[0,-1]),x.geometry(None,None,False),x.geometry([0,np.nan,0],[0,1])):
            self.assertIsNone(g)
            np.testing.assert_array_equal(V,x.constrain(V,P,34,"band",g))
        for r in (0,20,24,78):
            v=V[:min(len(V),89-r)]
            np.testing.assert_array_equal(v,x.constrain(v,P,r,"band",x.geometry(P,[0,1])))

    def test_progress_gain(self):
        p=probes(V,P,34)
        w=x.progress_probes(V,34,p["turn_plus"],p["turn_minus"])
        self.assertAlmostEqual(rms((w["more"]-w["less"])[:10]),
                               rms((p["turn_plus"]-p["turn_minus"])[:10]))
        self.assertAlmostEqual(x.progress_gain(w,w["more"],w["less"],0.)["gain"],1.)
        self.assertAlmostEqual(x.progress_gain(w,V,V,0.)["gain"],0.)
        self.assertIsNone(x.progress_probes(V*0,34,V,V))

    def test_dispatch(self):
        def response(tag):
            target,goal=lang.VALID[tag]
            return json.dumps(dict(intent=tag,target=target,min_open_mm=goal))
        go=response("open_shield")
        self.assertIsNotNone(lang.dispatch(go,True))
        self.assertIsNone(lang.dispatch(go,False))
        for raw in [response("abstain"),response("inspect"),None,"[]",go+" .",go.replace("120","20"),
                    go.replace("120","120.0"),go.replace("right_handle","left_handle"),
                    go.replace("{",'{"intent":"open_shield",')]:
            self.assertIsNone(lang.dispatch(raw,True))
        records={i:response(tag) for i,_,tag in lang.CASES}
        self.assertEqual(lang.evaluate(records)["correct"],12)
        self.assertEqual(len(lang.evaluate(dict.fromkeys(records,go))["false_go"]),8)


class Schema(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows,cls.trace=[],[]
        for p in read(HERE/"cross.csv"):
            e,b=float(p["yaw_deg"]),float(p["command_deg"])
            for mode in x.MODES:
                ok=mode!="plain" or e==b
                rec=dict(p,arm=mode,rep="1",q0_id="q",noise_id=p["anchor"],reset_id=p["scene"],
                         track=sc.TRACK,source="rgbd",axis_deg=str(e),handle_x_mm="105",
                         handle_y_mm="3",handle_z_mm="145",image_id=p["scene"],
                         max_mm="127" if ok else "87",final_mm="85",clean="1" if ok else "0",
                         collision="0",first_grip="32",first_bad="none",first_bad_pair="none",
                         min_pane_clr_mm="3",peak_lat_force_N="4",non_finite_count="0")
                cls.rows.append(rec)
                for r,end in zip(REFRESH,(*REFRESH[1:],89)):
                    raw=V[:end-r]
                    sent=x.set_command(raw,r,b)
                    edited=x.constrain(raw,P,r,mode,x.geometry([105.,3.,145.],x.tangent(e)))
                    for j in range(end-r):
                        k=r+j
                        palm=P.copy()
                        palm[:2]+=3*k*x.tangent(b if mode=="plain" else e)
                        row=dict(pair_id=p["pair_id"],arm=mode,tick=k,replan_tick=r)
                        for f,v in zip(("origin",*score.PARTS),(P,raw[j],sent[j],raw[j],edited[j],palm)):
                            for d,n in zip("xyz",v):
                                row[f+"_"+d+"_mm"]=f"{n:.6f}"
                        cls.trace.append(row)

    def test_factorial(self):
        out=score.analyze(self.rows,self.trace)
        self.assertEqual(out["rows"],96)
        self.assertEqual(out["paired"]["axis_minus_plain"]["mismatch"]["W"],16)
        self.assertEqual(out["arms"]["band"]["sent_audit"]["within_1deg"],160)
        for a in x.MODES:
            d=out["arms"][a]["direction"]["palm"]["medians"]
            self.assertAlmostEqual(d["env"],int(a!="plain"),places=5)
            self.assertAlmostEqual(d["command"],int(a=="plain"),places=5)
            self.assertAlmostEqual(d["interaction"],0.,places=5)
        json.dumps(out,allow_nan=False)

    def test_invalid_rows(self):
        for patch in (dict(source="oracle"),dict(image_id="different"),dict(command_deg="3"),dict(clean="0")):
            with self.assertRaises(ValueError):
                score.analyze([dict(self.rows[0],**patch)]+self.rows[1:],self.trace)
        with self.assertRaises(ValueError):
            score.analyze(self.rows[:-1],self.trace)
        with self.assertRaises(ValueError):
            score.analyze(self.rows,self.trace[:-1])
        with self.assertRaises(ValueError):
            score.analyze(self.rows,[dict(self.trace[0],cmd_x_mm="10")]+self.trace[1:])


if __name__=="__main__":
    unittest.main()
