"""Optional independent CPU transfer rig. MuJoCo only, no robot access.
Uses the operator's local FR3 Menagerie and Revo2 description files.
"""
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
from scipy.spatial.transform import Rotation as R
from scipy.optimize import least_squares
import mujoco as mj

ACT=("thumb_metacarpal","thumb_proximal","index_proximal","middle_proximal","ring_proximal","pinky_proximal")
def vec(x):
    return np.fromstring(x,sep=" ")
def fmt(v):
    return " ".join(map(str,v))
def wxyz(rot):
    return fmt(np.roll(rot.as_quat(),1))

TOP=.12
X0=np.array([.52,-.025,TOP])
GOAL=X0+np.array([0,.06,0])
def make(path,width_mm=57.3):
    root=ET.parse(path/"fr3.xml").getroot()
    root.find("compiler").set("meshdir",str(path.resolve()))
    root.find("option").attrib.update(timestep=".001", cone="elliptic",impratio="10",iterations="35")
    root.remove(root.find("keyframe"))
    wb=root.find("worldbody")
    asset=root.find("asset")
    for g in list(asset.findall("mesh")):
        if "_coll" not in g.get("name",""):asset.remove(g)
    for b in wb.iter("body"):
        b.set("gravcomp","1")
        for g in list(b.findall("geom")):
            if g.get("class")=="visual":b.remove(g)
            else:g.attrib.update(rgba=".77 .78 .84 1",group="0")
    ET.SubElement(wb,"light",pos=".48 -.3 1.3",dir="0 .2 -1")
    ET.SubElement(wb,"geom",type="box",size=".15 .18 .01",pos=f".525 0 {TOP-.01}",name="bench",rgba=".22 .28 .35 1")
    parent=wb.find(".//body[@name='fr3_link7']")
    base=ET.SubElement(parent,"body",name="right_hand_base_link",pos="0 0 .107",gravcomp="1")
    ET.SubElement(base,"camera",name="under",pos=".046 -.040 .006",xyaxes="0 -1 .5 -.88 .2 .39",fovy="61")
    ET.SubElement(wb,"geom",type="box",pos=fmt(GOAL+[0,0,.0001]),size=".033 .045 .0001",
                  rgba=".24 .48 .32 1",contype="0",conaffinity="0",name="mark")
    ET.SubElement(wb,"light",pos=".62 .3 1",dir="0 -.3 -1",castshadow="false",diffuse=".48 .48 .48")
    ET.SubElement(root,"visual")
    ET.SubElement(root.find("visual"),"global",offwidth="960",offheight="640")
    ET.SubElement(root.find("visual"),"map",znear=".001")
    # The mount coincides with the FR3 attachment site in this proxy.
    bodies={"right_hand_base_link":base}
    eq=ET.SubElement(root,"equality")
    hand=ET.parse(path/"revo2_right.urdf").getroot()
    todo=[j for j in hand.findall("joint") if j.find("parent").get("link")!="world"]
    while todo:
        j=next(j for j in todo if j.find("parent").get("link") in bodies)
        todo.remove(j)
        par=bodies[j.find("parent").get("link")]
        name=j.find("child").get("link")
        orig=j.find("origin")
        b=ET.SubElement(par,"body",name=name,pos=orig.get("xyz"),quat=wxyz(R.from_euler("xyz",vec(orig.get("rpy","0 0 0")))),gravcomp="1")
        bodies[name]=b
        if j.get("type")!="fixed":
            lim=j.find("limit")
            jn=j.get("name")
            ET.SubElement(b,"joint",name=jn,axis=j.find("axis").get("xyz"),range=lim.get("lower")+" "+lim.get("upper"),
                          damping=".016",armature=".00012",frictionloss="0")
            mim=j.find("mimic")
            if mim is not None:
                ET.SubElement(eq,"joint",joint1=jn,joint2=mim.get("joint"),
                              polycoef="0 "+mim.get("multiplier")+" 0 0 0",solref=".003 1")
            else:
                ET.SubElement(root.find("actuator"),"position",joint=jn,name=jn,kp="7",kv=".075",
                              forcerange="-"+lim.get("effort")+" "+lim.get("effort"))
    for name,b in bodies.items():
        link=hand.find(f"link[@name='{name}']")
        col=link.find("collision")
        if col is None:continue
        orig=col.find("origin")
        mesh=Path(col.find("geometry/mesh").get("filename")).name
        ET.SubElement(asset,"mesh",name=name,file=mesh,maxhullvert="100")
        mass=link.find("inertial/mass")
        ET.SubElement(b,"geom",type="mesh",mesh=name,name=name,pos=orig.get("xyz"),
                      quat=wxyz(R.from_euler("xyz",vec(orig.get("rpy","0 0 0")))),
                      mass=mass.get("value") if mass is not None else ".004",friction="1 .004 .0001",
                      condim="4",solref=".004 1",solimp=".95 .99 .001",
                      rgba=".13 .21 .26 1" if "touch" in name else ".84 .85 .83 1")
    # Light empty *rigid* open tray, 57.3 x 80 x 24 mm. Five boxes, no weld.
    boat=ET.SubElement(wb,"body",name="tray",pos=fmt(X0))
    ET.SubElement(boat,"freejoint",name="tray")
    w=width_mm/2000.
    for i,(pos,half,mass) in enumerate([
        ((0,0,.0006),(w,.04,.0006),.004),
        *[((u*(w-.0006),0,.0126),(.0006,.04,.0114),.002) for u in [-1,1]],
        *[((0,u*.0394,.0126),(w-.0012,.0006,.0114),.002) for u in [-1,1]]]):
        ET.SubElement(boat,"geom",name="tray"+str(i),type="box",pos=fmt(pos),size=fmt(half),
                      mass=str(mass),rgba=".1 .69 .9 1",solref=".004 1",solimp=".95 .99 .001")
    model=mj.MjModel.from_xml_string(ET.tostring(root,encoding="unicode"))
    return model


def rotation(a=.56):
    c,s=np.cos(a),np.sin(a)
    return np.array([[-s,0,c],[0,1,0],[-c,0,-s]])


class Rig:
    def __init__(self,path,width_mm=57.3):
        self.width_mm=width_mm
        m=self.m=make(Path(path),width_mm)
        self.d=mj.MjData(m)
        self.tmp=mj.MjData(m)
        self.palm=m.body("right_hand_base_link").id
        self.aid=[m.actuator("right_"+k+"_joint").id for k in ACT]
        self.idx=[m.joint("right_"+k+"_joint").qposadr[0] for k in ACT]
        self.gnames=[m.geom(i).name for i in range(m.ngeom)]
        self.q0=np.array([0.,-.45,0.,-2.25,0.,1.9,.75])
    def ik(self,p,rot,q=None):
        m,d=self.m,self.tmp
        if q is None:q=self.q0
        def err(z):
            d.qpos[:7]=z
            mj.mj_kinematics(m,d)
            return np.r_[(d.xpos[self.palm]-p)*10,R.from_matrix(d.xmat[self.palm].reshape(3,3)@rot.T).as_rotvec(),.003*(z-q)]
        out=least_squares(err,q,bounds=(m.jnt_range[:7,0],m.jnt_range[:7,1]),max_nfev=60,gtol=1e-9)
        if np.linalg.norm(out.fun[:6])>.002:raise ValueError(("IK",out.x,out.fun[:6]))
        return out.x
    def start(self,q,h,offset=(0,0,0)):
        d,m=self.d,self.m
        mj.mj_resetData(m,d)
        d.ctrl[:7]=d.qpos[:7]=q
        d.ctrl[self.aid]=d.qpos[self.idx]=h
        for k,v in zip(ACT[1:],h[1:]):
            d.joint("right_"+k.split("_")[0]+"_distal_joint").qpos[0]=v*(1 if k.startswith("thumb") else 1.155)
        d.qpos[-7:-5]=X0[:2]+np.array(offset[:2])*.001
        d.qpos[-5]=TOP+.0001
        d.qpos[-4:]=np.roll(R.from_euler("z",offset[2],degrees=True).as_quat(),1)
        mj.mj_forward(m,d)
    def contacts(self):
        return {tuple(sorted([self.gnames[i],self.gnames[j]])) for i,j in self.d.contact.geom}
    def advance(self,u):
        d=self.d
        d.ctrl[:7]=u[:7]
        d.ctrl[self.aid]=u[7:]
        mj.mj_step(self.m,d,nstep=50)
    def report(self):
        d=self.d
        return np.r_[(d.xpos[self.palm]-X0)*1000,d.qpos[self.idx][:3],(d.qpos[-7:-4]-X0)*1000,
                     R.from_quat(np.roll(d.qpos[-4:],-1)).as_euler("xyz",degrees=True)]
