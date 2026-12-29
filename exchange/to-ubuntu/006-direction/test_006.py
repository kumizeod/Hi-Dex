"""Synthetic units and C schema. No simulator or policy inference."""
import unittest
import numpy as np
import axis06 as ax
import probe06
import score06 as sc
from audit005 import HERE, read, heading, rotate, sc as old

P = np.array([301.,-141.,91.])
X = P + np.outer(np.arange(1,41),[0.,3.,.25])


class Unit(unittest.TestCase):
    def test_yaw(self):
        self.assertEqual(ax.axis_angle([0.,1.]),0.)
        self.assertAlmostEqual(ax.axis_angle(rotate([0.,1.],-4.5)),-4.5)
        for axis in (None,[np.nan,1],[0,0],[0,-1],[1,1]):
            self.assertIsNone(ax.axis_angle(axis))

    def test_pivot_world(self):
        y = ax.turn(X,P,34,4.5)
        np.testing.assert_allclose(y[:,2],X[:,2])
        self.assertAlmostEqual(heading(y[-1,:2]-P[:2]),4.5)
        np.testing.assert_allclose(ax.turn(y,P,34,-4.5),X,atol=1.e-10)
        np.testing.assert_allclose(ax.turn(X+P,P+P,34,4.5),y+P)
        self.assertFalse(np.shares_memory(X,y))
        self.assertTrue(np.allclose(X[:,0],P[0]))

    def test_guards_and_suffix(self):
        for t in [0,10,12,20,24,78]:
            np.testing.assert_array_equal(ax.turn(X,P,t,4.5),X)
        for a in ax.ARMS:
            for s in ('pre','post'):
                np.testing.assert_array_equal(ax.apply(a,s,X,P,34,None),X)
                np.testing.assert_array_equal(ax.apply(a,s,X,P,34,0.),X)
        y = ax.turn(X,P,74,4.5)
        np.testing.assert_allclose(np.diff(y[3:],axis=0),np.diff(X[3:],axis=0),atol=1e-10)
        with self.assertRaises(ValueError):
            ax.turn(X,P,34,45.)

    def test_one_site(self):
        for arm in ax.ARMS:
            y = ax.apply(arm,'pre',X,P,34,4.5)
            z = ax.apply(arm,'post',y,P,34,4.5)
            deg = {"off":0,"post":4.5,"pre":4.5,"reverse":-4.5}[arm]
            self.assertAlmostEqual(heading(z[-1,:2]-P[:2]),deg)
            self.assertEqual(np.array_equal(y,X),arm!="pre")

    def test_contrasts(self):
        p = ax.probes(X,P,44)
        a,b = p["turn_plus"],p["turn_minus"]
        c,d = p["shift_plus"],p["shift_minus"]
        self.assertAlmostEqual(ax.rms((a-b)[:10]),ax.rms((c-d)[:10]))
        for k,g in ((1,0.),(4,-.25),(10,.2)):
            self.assertAlmostEqual(ax.contrast(a,b,X+g*(a-X),X+g*(b-X),k)["gain"],g)
        self.assertIsNone(ax.contrast(a,a,b,b,10)["gain"])

    def test_probe(self):
        for t in [24,34,74]:
            inputs = dict(raw=X,duplicate=X.copy(),rgbd05=X+np.array([2.,0.,0.]))
            if t!=24:
                inputs.update(ax.probes(X,P,t))
            flow = {k:np.stack([X+(v-X)*(1-j/10.) for j in range(9)]) for k,v in inputs.items()}
            r = probe06.measure(t,inputs,flow)
            self.assertEqual(len(r),18 if t==24 else 54)
            for row in r:
                self.assertAlmostEqual(row["gain"],1-row["step"]/10.)
                self.assertAlmostEqual(row["orth_mm"],0.)


class TestScore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ev,cls.tr = [],[]
        for r in read(HERE/"pairs.csv"):
            yaw = float(r["yaw_deg"])
            for a,g in (("off",0),("pre",1),("post",1),("reverse",-1)):
                ok = a=="post" or yaw==0.
                row = dict(r,arm=a,rep="1",q0_id="q",noise_id=r["anchor"],reset_id=r["pair_id"],
                           track=old.TRACK,source="rgbd",max_mm="125" if ok else "115", final_mm="113",
                           clean=str(int(ok)),collision="0",first_grip="32",first_bad="none",
                           first_bad_pair="none",axis_deg=str(yaw),applied_deg=str(yaw*g),non_finite_count="0")
                cls.ev.append(row)
                for t in range(89):
                    u = max(b for b in ax.REFRESH if b<=t)
                    d = (0.,(t-u+1)*3.)
                    v = rotate(d,yaw*g) if u in ax.PUSH else d
                    z = dict(r,arm=a,rep="1",tick=str(t),replan_tick=str(u),origin_x_mm="0",origin_y_mm=str(u*3.))
                    for field in sc.PARTS:
                        if field=="palm":
                            x,y = rotate((0.,3.*t),yaw*g if a=="post" else 0.)
                        else:
                            x,y = v if (field=="ref_in" and a=="pre") or (field=="cmd" and a in ("post","reverse")) else d
                            y += 3.*u
                        z.update({field+"_x_mm":str(x),field+"_y_mm":str(y),field+"_z_mm":"1."})
                    cls.tr.append(z)

    def test_score(self):
        d = sc.analyze(self.ev,self.tr)
        self.assertEqual(d["n"],192)
        self.assertAlmostEqual(d["arms"]["post"]["follow_34_64"]["palm"]["median_K"]["palm"],1.)
        self.assertEqual(d["paired"]["post_minus_off"]["large"]["W"],32)
        self.assertEqual(d["arms"]["post"]["predicted_34_74"]["closer_to_original"],0)

    def test_reject(self):
        with self.assertRaises(ValueError):
            sc.analyze(self.ev[:-1],self.tr)
        with self.assertRaises(ValueError):
            sc.analyze(self.ev+[self.ev[0]],self.tr)
        for patch in (dict(source="oracle"),dict(applied_deg="3"),dict(clean="0"),dict(rep="2")):
            with self.assertRaises(ValueError):
                sc.analyze([dict(self.ev[0],**patch)]+self.ev[1:],self.tr)
        with self.assertRaises(ValueError):
            sc.analyze(self.ev,[dict(self.tr[0],cmd_x_mm="8")]+self.tr[1:])
        with self.assertRaises(ValueError):
            sc.analyze(self.ev,self.tr[:-1])


if __name__ == "__main__":
    unittest.main()
