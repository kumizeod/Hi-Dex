"""Run008 single entry point. Simulation only. All files stay under the given root."""
import argparse
from pathlib import Path
import json
import os
import subprocess
import sys

HERE=Path(__file__).resolve().parent


def launch(script,*args):
    subprocess.run([sys.executable,"-B",str(HERE/script),*map(str,args)],check=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path,help="local run root outside the public checkout")
    parser.add_argument("--assets",type=Path,help="existing flat directory with the 27 verified assets")
    parser.add_argument("--jobs",type=int,default=2)
    parser.add_argument("--checkpoint",type=Path,help="check one existing simulation policy without training")
    parser.add_argument("--diagnostics",action="store_true")
    a=parser.parse_args()
    os.environ["OPENBLAS_NUM_THREADS"]="1"
    root=a.root.resolve()
    if root==HERE or HERE in root.parents or a.jobs<1:raise ValueError("check local root/jobs")
    assets=a.assets.resolve() if a.assets else root/"assets"
    if a.assets:launch("assets08.py",assets,"--check")
    else:launch("assets08.py",assets)
    out=root/"v2"
    if a.checkpoint:
        if a.diagnostics:raise ValueError("use --diagnostics with a fresh training run")
        ckpt=a.checkpoint
    else:
        if out.exists():raise FileExistsError("keep existing results, choose a fresh root")
        launch("width08.py",assets,out,"train","--jobs",a.jobs)
        ckpt=out/"fit.npz"

    from bench08 import Rig, mj, Primitive, trial
    rig=Rig(assets,42)
    net=Primitive(ckpt)
    with mj.Renderer(rig.m,height=240,width=320) as renderer:
        result,_=trial(rig,renderer,(5,-6,2),"learned",net)
    print("Simulation checkpoint check",json.dumps(result),flush=True)
    if not a.checkpoint:
        stages=["train","dev","confirm"]
        if a.diagnostics:stages+=["test","shift","diag"]
        for stage in stages[1:]:
            if stage=="diag":launch("stress08.py",assets,out,"--jobs",a.jobs)
            else:launch("width08.py",assets,out,stage,"--jobs",a.jobs)
        launch("audit08.py",out,*stages)
    if not result["success"]:raise SystemExit("checkpoint check failed, inspect traces")


if __name__=="__main__":
    main()
