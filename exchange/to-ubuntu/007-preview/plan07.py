"""Reproduce the locked layout and randomized order tables with Python 3.10+."""
import csv
import io
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIELDS = 'stage pair_id anchor range nom_x_mm nom_y_mm pivot yaw_deg seed fixture'.split()
SEED = 700174


def draw():
    rng = random.Random(SEED)
    pairs = []
    for stage, count, start in (("M",24,99701), ("G",8,99751)):
        for j in range(count):
            a = f"{stage}{j+1:02d}"
            far = (j//4)%2
            mag = 15. if far else 3.
            x = (1-2*((j//2)%2))*(mag + 1.5*rng.random())
            y = (1-2*(j%2))*(mag + 1.5*rng.random())
            amplitude = (4.15,4.80)[(j+j//2+j//8)%2]
            g = (1-2*((j+j//2+j//4)%2))*4.5
            cells = ([("b0",0.,"stock"),("bm",-amplitude,"stock"),("bp",amplitude,"stock")]
                     if stage=="M" else [("s",g,"stock"),("t",g,"guard2")])
            for suffix,deg,fixture in cells:
                pairs.append([stage,a+suffix,a,"far" if far else "near",
                              f"{x:.3f}",f"{y:.3f}","body",f"{deg:.2f}",str(start+j),fixture])
    return pairs


def csv_text(fields, rows):
    s = io.StringIO()
    w = csv.writer(s,lineterminator=chr(10))
    w.writerows([fields]+rows)
    return s.getvalue()


def order(rows):
    jobs = []
    rng = random.Random(SEED+1)
    for stage, arms in (('M','ABCNPO'),('G','ANPO')):
        items = [r[1] for r in rows if r[0]==stage]
        rng.shuffle(items)
        for pid in items:
            seq = list(arms)
            rng.shuffle(seq)
            for m in seq:
                jobs.append([len(jobs)+1,stage,pid,m])
    return jobs


def plans():
    rows = draw()
    return {'pairs.csv':csv_text(FIELDS,rows),
            'order.csv':csv_text(['job','stage','pair_id','arm'],order(rows))}


if __name__=='__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--write',action='store_true',help='maintainer use only')
    args = parser.parse_args()
    for name, expected in plans().items():
        p = ROOT/name
        if args.write:
            p.write_bytes(expected.encode())
        if p.read_text(encoding='utf8') != expected:
            raise ValueError("plan mismatch "+name)
        print(name, len(expected.splitlines())-1, "OK")
