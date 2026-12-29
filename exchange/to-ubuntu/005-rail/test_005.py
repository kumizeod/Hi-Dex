import unittest
import numpy as np
import rail05 as ra
import score05 as s

plan = s.read(s.HERE/"pairs.csv")


def fake(stage):
    # In-memory schema examples. No measured results.
    rows=[]
    for p in plan:
        if p["stage"]!=stage:
            continue
        for arm in (("off",) if stage=="Y" else s.ARMS):
            for rep in (("1","2") if stage=="Y" else ("1",)):
                src = {"off":"none","nominal":"rgbd","rgbd":"rgbd","oracle":"oracle"}[arm]
                good = arm=="rgbd" or float(p["yaw_deg"])==0
                hit = not good and float(p["yaw_deg"])<0
                rows.append(dict(p,arm=arm,rep=rep,q0_id="q",noise_id=p["seed"],
                                 reset_id=p["pair_id"],track=s.TRACK,source=src,
                                 max_mm="120" if good or hit else "119.999",final_mm="102",
                                 clean=str(int(good)),collision=str(int(hit)),first_grip="32",
                                 first_bad="36" if hit else "none",first_bad_pair="pane" if hit else "none"))
    return rows


class Checks(unittest.TestCase):
    def test_pivot(self):
        v=np.array([90.,-60.,1.])
        np.testing.assert_allclose(ra.pivot_shift(v,90)+[60,90,1],v)
        np.testing.assert_allclose(ra.pivot_shift(v,0),np.zeros(3))

    def test_profile(self):
        p=np.zeros((3,89,3))
        p[:,:,1]=np.array([1.,10.,3.])[:,None]
        m=ra.fit_normal(p,np.zeros((3,3)),np.tile([1,0,0],(3,1)))
        np.testing.assert_allclose(m,3.)

    def test_only_normal(self):
        g=([1.,0.,3.],[1.,1.,0.])
        h,t,n=ra.frame(*g)
        p=np.array([h+12*t+32*n]*3)
        out=ra.project(p,[24,40,78],24,g,np.zeros(89))
        np.testing.assert_allclose(out[[0,2]],p[[0,2]])
        np.testing.assert_allclose(out[1]-p[1],-10*n)
        np.testing.assert_allclose((out-p)@t,0,atol=1e-10)
        np.testing.assert_allclose(out[:,2],p[:,2])

    def test_covariance(self):
        p=np.array([[45.,8.,7.],[50.,3.,5.]])
        h=np.array([1.,2.,4.])
        t=np.array([1.,0.,0.])
        q=np.array([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]])
        s0=np.array([3.,-12.,0.])
        a=ra.project(p,[44,45],44,(h,t),np.ones(89))
        b=ra.project(p@q.T+s0,[44,45],44,(q@h+s0,q@t),np.ones(89))
        np.testing.assert_allclose(a@q.T+s0,b)

    def test_fallback(self):
        p=np.array([[50.,7.,3.]],dtype=np.float32)
        for t,g in [(20,([0]*3,[1,0,0])),(24,None)]:
            self.assertEqual(ra.project(p,[40],t,g,None).tobytes(),p.tobytes())
        with self.assertRaises(ValueError):
            ra.frame([0]*3,[0,0,1])

    def test_mirror(self):
        out=s.analyze("Y",plan,fake("Y"))
        self.assertEqual(out["rows"],80)
        self.assertEqual(out["repeat_disagreements"],[])
        self.assertEqual(out["arms"]["off/1"]["handle"]["collision_minus_vs_plus"],8)

    def test_pairs(self):
        out=s.analyze("H",plan,fake("H"))
        self.assertEqual(out["rows"],192)
        d=out["paired"]["rgbd minus off"]
        self.assertEqual((d["large"]["W"],d["b0"]["D"]),(32,0))
        self.assertEqual(d["large"]["collision_delta"],-16)

    def test_reject(self):
        rows=fake("H")
        for bad in [rows[1:],rows+[rows[-1]]]+[[dict(rows[0],**{k:v})]+rows[1:]
                       for k,v in [("clean","0"),("noise_id","bad"),("source","oracle"),
                                   ("max_mm","nan"),("first_bad","37"),("track","old")]]:
            with self.assertRaises(ValueError):
                s.analyze("H",plan,bad)


if __name__=="__main__":
    unittest.main()
