"""MuJoCo-only physical smoke test and rollout collection for Run008."""
import argparse
import csv
from pathlib import Path
from time import perf_counter_ns

import numpy as np
import mujoco as mj
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation as R

from mj08 import Rig,TOP,X0,GOAL,rotation
from primitive08 import Primitive,fit
from score08 import score

TRAIN=[(x,y,0) for x in (0,-9,9) for y in (0,-9,9)]+[(x,y,a) for x,y in ((-5,5),(5,-5),(0,0)) for a in (-5,5)]
DEV=[(1,-1,0),(-5,3,3),(7,4,-2)]
TEST=[(-1,2,1),(2,1,-1),(0,-2,2),(-2,-1,-2),(-7,2,0),(8,-3,0),(3,7,0),(-4,-8,0),
      (7,6,4),(-8,6,-4),(6,-7,-3),(-7,-6,3)]
OPEN=np.array([1.25,.245,.06,.05,.06,.08])
CLOSE=np.array([1.25,.405,.305,.05,.06,.08])
SEED=[1.6,.55,-1.55,-2.35,2.4,2.55,1.2]


def reset_q(rig):
    return rig.ik(X0+[-.052,-.028,.165],rotation(),SEED)


def expert(rig,offset):
    # Only the training demonstrator knows the object placement.
    x,y,yaw=offset
    r=R.from_euler("z",yaw,degrees=True).as_matrix()
    p=X0+np.array([x,y,0])*.001+r@[-.052,-.028,.115]
    qs=reset_q(rig)
    q=rig.ik(p,r@rotation(),qs)
    q1=rig.ik(p+[0,0,.05],r@rotation(),q)
    q2=rig.ik(GOAL+[-.052,-.028,.165],rotation(),q1)
    q3=rig.ik(GOAL+[-.052,-.028,.115],rotation(),q2)
    knots=[(0,qs,OPEN),(8,qs,OPEN),(24,q,OPEN),(32,q,OPEN),(46,q,CLOSE),(53,q,CLOSE),
           (69,q1,CLOSE),(75,q1,CLOSE),(96,q2,CLOSE),(100,q2,CLOSE),(116,q3,CLOSE),
           (123,q3,CLOSE),(137,q3,OPEN),(145,q3,OPEN),(162,q2,OPEN),(180,q2,OPEN)]
    return PchipInterpolator([k for k,_,_ in knots],np.stack([np.r_[a,h] for _,a,h in knots]))(np.arange(181))


def measure(rig):
    return np.r_[rig.d.qpos[:7],rig.d.qpos[rig.idx]]


def observe(rig,renderer):
    renderer.update_scene(rig.d,camera="under")
    return renderer.render().copy()


def snapshot(rig,forbidden):
    d=rig.d
    ids=np.array([i for i,n in enumerate(rig.gnames) if n.startswith("right_")])
    box=rig.m.geom_aabb[ids]
    z=d.geom_xmat[ids,6:]
    lower=d.geom_xpos[ids,2]+(z*box[:,:3]-np.abs(z)*box[:,3:]).sum(1)
    c=rig.contacts()
    q=d.qpos[-7:].copy()
    mat=R.from_quat(np.roll(q[3:],-1)).as_matrix()
    bottom=q[2]-TOP-abs(mat[2,0])*rig.width_mm/2000-abs(mat[2,1])*.04+min(0,.024*mat[2,2])
    parts=[a for a,b in c if b.startswith("tray")]
    return dict(time=d.time,bottom_mm=1000*bottom,goal_xy_err_mm=1000*np.linalg.norm(q[:2]-GOAL[:2]),
                tilt_deg=np.rad2deg(np.arccos(np.clip(mat[2,2],-1,1))),
                support="bench" in parts,touch_hand=any(s.startswith("right_") for s in parts),
                thumb=any(s.startswith("right_thumb") for s in parts),
                index=any(s.startswith("right_index") for s in parts),
                retreated=lower.min()-TOP>.030,forbidden=forbidden,
                speed_mm_s=1000*np.linalg.norm(d.qvel[-6:-3]),spin_deg_s=np.rad2deg(np.linalg.norm(d.qvel[-3:])))


def illegal_matrix(rig):
    names=rig.gnames
    bad=np.zeros((len(names),len(names)),bool)
    for i,a in enumerate(names):
        for j,b in enumerate(names):
            x,y=sorted((a,b))
            ok=(y.startswith("tray") and (x=="bench" or x.startswith(("right_thumb","right_index"))))
            bad[i,j]=not ok
    return bad


def trial(rig,renderer,offset,mode,pol=None,comparison=None,teacher=expert):
    m,d=rig.m,rig.d
    bad=illegal_matrix(rig)
    u0=reset_q(rig)
    rig.start(u0,OPEN,offset)
    mj.mj_step(m,d,nstep=350)
    img=observe(rig,renderer)
    times=[]
    error=""
    reset_ms=0.
    if mode=="expert":
        demo=teacher(rig,offset)
    elif mode not in ("open","swap"):
        t=perf_counter_ns()
        try:pol.reset(img,mode=="mean")
        except ValueError as e:error=str(e)
        reset_ms=(perf_counter_ns()-t)/1e6
    log=[snapshot(rig,any(bad[a,b] for a,b in d.contact.geom))]
    inputs,commands,states=[],[],[d.qpos.copy()]
    peak_force=0.
    force=np.zeros(6)
    finger=np.array([k.startswith(("right_thumb","right_index")) for k in rig.gnames])
    tray=np.array([k.startswith("tray") for k in rig.gnames])
    joint_bounds=m.jnt_range[np.r_[np.arange(7),[m.actuator_trnid[i,0] for i in rig.aid]]]
    n=181 if mode=="expert" else 202
    for i in range(n):
        obs=measure(rig)
        t=perf_counter_ns()
        if not error:
            try:
                if mode=="open":
                    u=np.r_[comparison[i,:7],OPEN]
                elif mode=="swap":
                    u=comparison[i].copy()
                else:
                    u=demo[i] if mode=="expert" else pol.step(obs)
                    if mode=="script":u[7:]=comparison[min(i,len(comparison)-1),7:]
                if not np.isfinite(u).all() or (u<joint_bounds[:,0]).any() or (u>joint_bounds[:,1]).any():
                    raise ValueError("invalid joint proposal")
            except ValueError as e:error=str(e)
        if error:u=np.r_[d.ctrl[:7],d.ctrl[rig.aid]]
        times.append((perf_counter_ns()-t)/1e6)
        inputs.append(obs)
        commands.append(u.copy())
        d.ctrl[:7]=u[:7]
        d.ctrl[rig.aid]=u[7:]
        forbidden=bool(error)
        for _ in range(50):
            mj.mj_step(m,d)
            for j,(a,b) in enumerate(d.contact.geom):
                if bad[a,b]:forbidden=True
                if (finger[a] and tray[b]) or (finger[b] and tray[a]):
                    mj.mj_contactForce(m,d,j,force)
                    peak_force=max(peak_force,force[0])
        states.append(d.qpos.copy())
        log.append(snapshot(rig,forbidden))
    trace={k:np.array([s[k] for s in log]) for k in log[0]}
    s=score(trace)
    s.update(peak_point_normal_N=float(peak_force),error=error,waits=0 if pol is None or mode=="open" else pol.waits,reset_ms=reset_ms,
             step_p95_ms=float(np.percentile(times,95)),forbidden_ticks=int(trace["forbidden"].sum()),
             dual_frames=int((trace["thumb"]&trace["index"]).sum()),peak_tilt_deg=float(trace["tilt_deg"].max()))
    return s,dict(rgb=img,obs=np.asarray(inputs),u=np.asarray(commands),qpos=np.asarray(states),**trace)


def run(assets,out,stage):
    rig=Rig(assets)
    out.mkdir(exist_ok=True,parents=True)
    if (out/(stage+".csv")).exists():raise FileExistsError(stage)
    with mj.Renderer(rig.m,height=240,width=320) as renderer:
        def batch(name,cases,mode,pol=None):
            for i,o in enumerate(cases):
                comparison=None
                if mode=="open":
                    with np.load(out/f"{name}_learned_{i:02d}.npz") as f:comparison=f["u"]
                if mode=="script":
                    with np.load(out/"train_expert_00.npz") as f:comparison=f["u"]
                s,data=trial(rig,renderer,o,mode,pol,comparison)
                code=f"{name}_{mode}_{i:02d}"
                np.savez_compressed(out/(code+".npz"),**data)
                row=dict(id=code,dx=o[0],dy=o[1],yaw=o[2],mode=mode,**s)
                with (out/(stage+".csv")).open("a",newline="") as f:
                    w=csv.DictWriter(f,list(row))
                    if f.tell()==0:w.writeheader()
                    w.writerow(row)
                print(code,"LCRS","".join(str(int(s[k])) for k in ("lift","carry","release","success")),
                      "mm %.1f/%.2f"%(s["max_bottom_mm"],s["final_error_mm"]),
                      "bad",s["forbidden_ticks"],s["error"],flush=True)
                if s["success"]:yield data
        if stage=="train":
            ready=list(batch("train",TRAIN,"expert"))
            fit([x["rgb"] for x in ready],np.stack([x["u"] for x in ready]),
                np.stack([x["obs"] for x in ready]),out/"fit.npz")
        else:
            pol=Primitive(out/"fit.npz")
            for mode in ("learned","mean","script","open"):
                list(batch(stage,TEST if stage=="test" else DEV,mode,pol))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("assets",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("stage",choices=["train","dev","test"])
    args=parser.parse_args()
    run(args.assets,args.out,args.stage)
