"""Local overfit policy: regress joint-space spline coefficients from one RGB view.
Only inputs after reset are measured arm and hand positions. No physics or teacher.
"""
import numpy as np
from scipy.interpolate import BSpline

ARM=7
HAND=6
DOF=ARM+HAND


def feature(rgb):
    if rgb.ndim!=3 or rgb.shape[-1]!=3 or rgb.dtype!=np.uint8:
        raise ValueError("RGB")
    r,g,b=rgb.astype(float).transpose(2,0,1)
    # Specific to the BLUE simulation tray and this background. Use a validated
    # site-specific ROI/descriptor for another appearance. Never pass a seg ID.
    y,x=np.nonzero((b>r*1.7+12)&(g>r*1.6+8)&(b>g+4))
    if not .018*rgb.shape[0]*rgb.shape[1] < len(x) < .5*rgb.shape[0]*rgb.shape[1]:
        raise ValueError("tray not visible")
    xc=x-x.mean()
    yc=y-y.mean()
    return np.array([x.mean(),y.mean(),(xc*xc).mean(),(yc*yc).mean(),(xc*yc).mean()])


def basis(length,k=42):
    knots=np.r_[np.zeros(3),np.linspace(0,1,k-2),np.ones(3)]
    return BSpline(knots,np.eye(k),3)(np.linspace(0,1,length))


def fit(rgb, action, measured, output):
    """Inputs N images, NxTx13 commands and corresponding pre-action observations."""
    if (action.shape!=measured.shape or action.ndim!=3 or action.shape[-1]!=DOF
        or len(action)!=len(rgb) or len(rgb)<4 or action.shape[1]<42):
        raise ValueError("independent successful demos required")
    if not np.isfinite(measured).all() or not np.isfinite(action).all():
        raise ValueError("nonfinite demo")
    f=np.asarray([feature(x) for x in rgb])
    mu=f.mean(0)
    sd=f.std(0).clip(min=1e-6)
    B=basis(action.shape[1])
    coeff=np.einsum("kt,ntd->nkd",np.linalg.pinv(B),np.concatenate([action,measured],axis=2))
    x=(f-mu)/sd
    mean=coeff.mean(0)
    reg=np.linalg.solve(x.T@x+.05*np.eye(x.shape[1]),x.T)
    weights=np.einsum("fn,nkd->fkd",reg,coeff-mean)
    with open(output,"xb") as file:
        np.savez(file,version="primitive08-r1",mu=mu,sd=sd,weights=weights,mean=mean,
                 length=action.shape[1],shape=rgb[0].shape)


class Primitive:
    """Progress governor aligns to predicted proprioception on every call."""
    def __init__(self,path):
        with np.load(path,allow_pickle=False) as d:
            if str(d["version"])!="primitive08-r1":raise ValueError("version")
            self.par=dict(d)
        self.B=basis(int(self.par["length"]))
        self.path=None

    def reset(self,rgb,mean_only=False):
        self.path=None
        self.waits=0
        p=self.par
        if not np.array_equal(p["shape"],rgb.shape):raise ValueError("camera size")
        f=np.zeros_like(p["mu"]) if mean_only else (feature(rgb)-p["mu"])/p["sd"]
        if not np.isfinite(f).all() or abs(f).max()>4:raise ValueError("outside calibration")
        self.path=self.B@(p["mean"]+np.einsum("f,fkd->kd",f,p["weights"]))
        if not np.isfinite(self.path).all():raise ValueError("nonfinite")
        self.i=-1

    def step(self,measured):
        if self.path is None or measured.shape!=(DOF,) or not np.isfinite(measured).all():
            raise ValueError("observation")
        j=min(self.i+1,len(self.path)-1)
        if self.i>=0:
            # Stop advancing if actual q trails the predicted response. Do not
            # compare fingers with the commanded tightening position in contact.
            dist=abs(measured-self.path[j,DOF:])
            if dist[:ARM].max()>.040 or dist[ARM:].max()>.055:
                self.waits+=1
                if self.waits>20:raise ValueError("tracking timeout")
                j=self.i
        self.i=j
        return self.path[j,:DOF].copy()
