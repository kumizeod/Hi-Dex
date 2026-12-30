"""All fixtures here are synthetic, unconnected to any robot or Isaac."""
import unittest
import tempfile
from pathlib import Path
import numpy as np
from numpy.testing import assert_allclose
from geometry07 import frame, local, choose, table, shift, template, hypotheses, GRID
from fk07 import rot, Subtree
from preview07 import at_refresh, cross06, D_NOW, D_PLAN, decide
from swing07 import advance, RADIUS


def simple(z=0.):
    # local Y inward, glass starts at 5, target region centred on y=2.
    current=np.array([[-2.,z,0.]])
    ref=np.zeros((10,1,3))
    plan=np.repeat(current[None,:,:],10,axis=0)
    box = [[0,10,0,50,5,30]]
    target=[0,2,0,4,1,5]
    return current,ref,plan,[0],[True],box,target


class Kernel(unittest.TestCase):
    def test_valid_plan_unchanged(self):
        h = hypotheses(*simple(2))
        self.assertEqual(choose(h['preview'])['delta'],0)
        self.assertEqual(choose(h['current'])['delta'],0)

    def test_avoid_and_reach(self):
        v = simple(-4.)
        tab = hypotheses(*v)['preview']
        self.assertEqual(choose(tab,False)['delta'],0.)
        self.assertEqual(choose(tab,True)['delta'],4.)
        _,_,plan,*args = simple(2.)
        plan[5:,0,1]=7.
        tab=table(np.concatenate(([[[-2.,2.,0.]]],plan)),*args)
        self.assertEqual(choose(tab)['delta'],-3.)
        self.assertEqual(choose(tab)['clear1'],1.)

    def test_midpoint(self):
        v = np.zeros((3,1,3))
        v[:,0,0] = [-5.,5.,5.]
        c = table(v,[0],[1],[[0.,0,0,1,1,1]],[4.,0,0,1,1,1])
        self.assertEqual(c[12,0],-1.)

    def test_infeasible(self):
        x=np.zeros((25,2))
        self.assertEqual(choose(x)['infeasible'],1)
        self.assertEqual(choose(x)['delta'],0)
        with self.assertRaises(ValueError):
            choose(x*np.nan)
        with self.assertRaises(ValueError):
            frame([0,0,1])

    def test_independence_and_reference(self):
        v=simple(-5.)
        x=template(np.repeat(np.concatenate([v[0][None], v[2]])[None],3,axis=0))
        assert_allclose(x,v[1])
        a=hypotheses(*v)
        v[2][:,:,1]=2.
        b=hypotheses(*v)
        self.assertEqual(decide('N',None,a),decide('N',None,b))
        self.assertNotEqual(decide('P',None,a),decide('P',None,b))
        self.assertEqual(decide('B',[-9,None]),4.)
        self.assertEqual(decide('C',[None,7]),-2.)

    def test_frame_and_rotary(self):
        rng=np.random.default_rng(34)
        x=rng.normal(size=(11,5,3))
        q=rot([1.,4.,9.],np.linspace(.1,.7,11))
        p=rng.normal(size=(11,3))
        y=x@q.transpose(0,2,1)+p[:,None]
        assert_allclose(local(y,p,q),x,atol=1e-10)
        d=shift(y[1:,0],q[1:,:,1],2.,10)
        assert_allclose(local(d[:,None],p[1:],q[1:])[-1,0],x[-1,0]+[0,2,0],atol=1e-10)
        z=advance(np.zeros(3),np.zeros(3))
        assert_allclose(np.linalg.norm(z+[RADIUS,0,0],axis=1),RADIUS,atol=1e-9)

    def test_pre_step_origin_and_slot(self):
        geom=(np.zeros(3),0.)
        v=np.zeros((40,3))
        v[6,0]=-(D_PLAN+7.)
        p=np.array([-(D_NOW-8.),0.,0.])
        saved=v.copy()
        cmd,r=at_refresh('C',24,v,p,geom)
        assert_allclose(r['errors'],[-8.,7.])
        assert_allclose(cmd[:4,0],[.5,1.,1.5,2.])
        assert_allclose(cmd[4:,0],v[4:,0]+2)
        assert_allclose(cmd[:,1:],v[:,1:])
        assert_allclose(saved,v)
        b,_=at_refresh('B',24,v,p,geom)
        self.assertEqual(b[9,0],-3.)
        for name in 'ABCNPO':
            a,_=at_refresh(name,34,v,p,geom)
            assert_allclose(a,cross06.constrain(v,p,34,'band',geom))
            f,_=at_refresh(name,24,v,p,None)
            assert_allclose(f,v)
        with self.assertRaises(ValueError):
            at_refresh("P",24,v,p,geom)
        with self.assertRaises(ValueError):
            at_refresh("A",24,v[:6],p,geom)

    def test_passive_joint_and_units(self):
        data = """<robot name="test">
        <link name="p"/><link name="a"/><link name="b"/>
        <joint name="q" type="revolute"><parent link="p"/><child link="a"/>
        <axis xyz="0 0 1"/><origin xyz=".01 0 0"/></joint>
        <joint name="m" type="revolute"><parent link="a"/><child link="b"/>
        <axis xyz="0 0 1"/><origin xyz=".01 0 0"/><mimic joint="q" multiplier="1"/></joint></robot>"""
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"test.urdf"
            path.write_text(data,encoding="utf8")
            model=Subtree(path,'p')
            p,r=np.zeros((1,3)),np.eye(3)[None]
            pts={'b':[[10.,0.,0.]]}
            q={'q':[np.pi/2]}
            assert_allclose(model.cloud(p,r,q,pts)[0,0],[0,10,0],atol=1e-9)
            q['m']=[0]
            assert_allclose(model.cloud(p,r,q,pts)[0,0],[10,20,0],atol=1e-9)


if __name__=='__main__':
    unittest.main()
