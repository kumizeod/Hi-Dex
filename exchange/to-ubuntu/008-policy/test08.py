"""Synthetic I/O and training checks. No simulation, hardware or trained robot weights."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
import numpy as np
import torch
from scipy.spatial.transform import Rotation
from boat_data import Record,DT,H,episode,observe,targets,validate
import policy08 as p


def fixture(path,g,phase=0.,hand=True):
    rec=Record("synthetic",g,"example-v1")
    for i in range(41):
        t=i*DT
        x=t+phase
        rgb=np.zeros((48,64,3),np.uint8)
        x0=int(7+x*20)
        rgb[20:30,x0:x0+5]=[200,60,120]
        pose=np.r_[.3+.01*x,0,.2,Rotation.from_euler("x",.3*x).as_quat()]
        q=np.r_[pose,np.zeros(7)]
        fingers=np.clip(np.array([1,.9,.7,0,0,0])*(1-abs(x-1)),0,1)
        rec.add("arm",t,t,q)
        if hand:
            rec.add("hand",t,t,.95*fingers)
        rec.add("rgb",t,t+.008,rgb)
        rec.add("hand_cmd",t,t,fingers)
        rec.add("arm_cmd",t,t,pose)
    rec.save(path)


class Tests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.a=self.root/"a.npz"
        fixture(self.a,"train")
        with np.load(self.a,allow_pickle=False) as d:
            self.d=dict(d)

    def test_no_future(self):
        d=self.d
        t=np.array([.605])
        x,s,ok,ref,ages=observe(d,t)
        self.assertTrue(ok[0])
        # Camera t=.600 was captured but not yet available.
        self.assertAlmostEqual(ages["rgb"][0,-1],.055)
        for k in ("arm","hand","rgb","hand_cmd","arm_cmd"):
            d[k][d["r_"+k]>.605]=0
        u,v,*_=observe(d,t)
        np.testing.assert_array_equal(x,u)
        np.testing.assert_array_equal(s,v)

    def test_units_and_rotation(self):
        d=self.d
        t=np.array([.605])
        _,_,_,ref,_=observe(d,t)
        ref[0,3:7]=Rotation.from_euler("z",.8).as_quat()
        y,valid=targets(d,t,ref)
        self.assertTrue(valid[0])
        self.assertAlmostEqual(y[0,0,0],.5,places=4)
        self.assertAlmostEqual(y[0,-1,0],5.,places=4)
        rr=Rotation.from_rotvec(y[0,-1,3:6])*Rotation.from_quat(ref[0,3:7])
        np.testing.assert_allclose(rr.as_matrix(),Rotation.from_euler("x",.33).as_matrix(),atol=1e-6)
        np.testing.assert_allclose(y[0,-1,6:],d["hand_cmd"][22],atol=1e-6)

    def test_stale_and_reverse(self):
        d=self.d
        self.assertFalse(observe(d,np.array([2.25]))[2][0])
        d["t_rgb"][3]=d["t_rgb"][2]
        with self.assertRaises(ValueError):
            validate(d,False)

    def test_missing_hand(self):
        b=self.root/"b.npz"
        fixture(b,"b",hand=False)
        with self.assertRaises(KeyError):
            episode(b)
        self.assertEqual(episode(b,True)[0]["hand_input"],"last_cmd")

    def test_unit_and_order_guards(self):
        with self.assertRaises(ValueError):
            validate(dict(self.d,order=self.d["order"][::-1]),False)
        self.d["hand_cmd"][0,0]=2
        with self.assertRaises(ValueError):
            validate(self.d,False)

    def test_split(self):
        info=episode(self.a)[0]
        with self.assertRaises(ValueError):
            p.check_split([info],[info])

    def test_score_release_drop_and_collision(self):
        from score08 import score
        t=np.arange(40)
        up=(t>=5)&(t<24)
        d=dict(time=t*.05,bottom_mm=40*up,goal_xy_err_mm=60*(t<18),tilt_deg=t*0,
               support=~up,touch_hand=(t>2)&(t<=24),thumb=up,index=up,
               retreated=t>=28,forbidden=t*0,speed_mm_s=t*0,spin_deg_s=t*0)
        self.assertTrue(score(d)["success"])
        self.assertTrue(score(dict(d,index=t*0))["success"])
        self.assertFalse(score(dict(d,forbidden=t==7))["success"])
        self.assertFalse(score(dict(d,retreated=t*0))["success"])
        self.assertFalse(score(dict(d,thumb=t*0,index=t*0,touch_hand=(t>2)&(t<21)))["success"])
        self.assertFalse(score(dict(d,bottom_mm=29*up))["success"])

    def test_train_reload_shadow(self):
        torch.set_num_threads(2)
        for name in ("train","dev"):
            (self.root/name).mkdir()
            fixture(self.root/name/"0.npz",name,phase=.01*(name=="dev"))
        args=SimpleNamespace(data=self.root,out=self.root/"out",last_cmd=False,
                             epochs=2,batch=16,seed=8,init=None,lr=3e-4,device="cpu")
        p.train(args)
        net,meta=p.load(args.out/"best.pt")
        obs={k:v for k,v in self.d.items() if "cmd" not in k}
        anchor,z=p.shadow(net,meta,obs,1.015)
        self.assertEqual(z.shape,(H,12))
        self.assertEqual(meta["domain"],"synthetic")
        import shadow08
        res=shadow08.replay(args.out/"best.pt",self.a)
        self.assertGreater(res["500ms"]["moving_ticks"],0)
        self.assertGreater(res["500ms"]["hold_mae"],0)
        with self.assertRaises(ValueError):
            p.shadow(net,meta,obs,2.25)
        args.init=args.out/"best.pt"
        args.out=self.root/"second"
        args.epochs=1
        p.train(args)


if __name__=="__main__":
    unittest.main()
