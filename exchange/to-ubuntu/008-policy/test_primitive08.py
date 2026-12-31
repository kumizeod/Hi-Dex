"""No renderer or assets required. Tests cover the policy boundary and scoring."""
import unittest
import tempfile
from pathlib import Path
import numpy as np
from primitive08 import Primitive,fit,feature
from score08 import score


def image(x):
    rgb=np.zeros((65,84,3),np.uint8)
    rgb[14:40,x:x+28]=[17,130,214]
    return rgb


class TestPolicy(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        file=Path(tmp.name)/"policy.npz"
        a=np.zeros((4,80,13))
        a[:,:,8]=np.asarray([.1,.2,.3,.4])[:,None]
        fit([image(i) for i in [12,16,20,24]],a,np.zeros_like(a),file)
        self.net=Primitive(file)

    def test_camera_changes_hand(self):
        self.net.reset(image(16))
        a=self.net.step(np.zeros(13))
        self.net.reset(image(20))
        b=self.net.step(np.zeros(13))
        self.assertGreater(b[8]-a[8],.05)

    def test_no_image_and_stale_reset(self):
        self.net.reset(image(20))
        with self.assertRaises(ValueError):
            self.net.reset(np.zeros_like(image(20)))
        with self.assertRaises(ValueError):
            self.net.step(np.zeros(13))
        with self.assertRaises(ValueError):
            feature(image(20).astype(float))
        with self.assertRaises(ValueError):
            self.net.reset(image(53))

    def test_invalid_measurement(self):
        self.net.reset(image(16))
        for obs in [np.zeros(12),np.full(13,np.nan)]:
            with self.assertRaises(ValueError):
                self.net.step(obs)

    def test_wait_and_timeout(self):
        self.net.reset(image(16))
        self.net.step(np.zeros(13))
        self.net.step(np.ones(13))
        self.assertEqual(self.net.i,0)
        self.net.step(np.zeros(13))
        self.assertEqual(self.net.i,1)
        with self.assertRaises(ValueError):
            for _ in range(20):self.net.step(np.ones(13))

    def test_invalid_sample(self):
        with self.assertRaises(ValueError):
            fit([],np.zeros((1,61,13)),np.zeros((1,61,13)),None)

    def test_compulsory_unbroken_setdown(self):
        t=np.arange(52)
        up=(t>6)&(t<27)
        d=dict(time=t*.05,bottom_mm=45*up,goal_xy_err_mm=60*(t<24),tilt_deg=t*0,
               support=~up,touch_hand=(t>4)&(t<31),thumb=up,index=up,
               retreated=t>=34,forbidden=t*0,speed_mm_s=t*0,spin_deg_s=t*0)
        self.assertTrue(score(d)["success"])
        for q in [dict(support=(~up)&(t!=30)),dict(retreated=t*0),
                  dict(forbidden=t==1),dict(bottom_mm=29*up),dict(speed_mm_s=10*(t>30))]:
            self.assertFalse(score(dict(d,**q))["success"])
        with self.assertRaises(ValueError):
            score(dict(d,time=t*.025))


if __name__=="__main__":
    unittest.main()
