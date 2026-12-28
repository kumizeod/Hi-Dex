"""CPU audit and local-only probes for the archived CamWide questions. Python 3.10+."""
import argparse
import base64
import collections
import hashlib
import http.client
import json
import random
import re
import time
from pathlib import Path


def rows(path):
    return [json.loads(s) for s in path.read_text(encoding="utf-8").splitlines() if s.strip()]


def indexed(seq):
    m = {r["id"]: r for r in seq}
    if len(m) != len(seq):
        raise ValueError("duplicate ID")
    return m


def clean(s):
    m = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", s.strip(), re.DOTALL)
    return m[1] if m else s.strip()


def dataset(src):
    gold = indexed(rows(src / "gold.jsonl"))
    queries = indexed(rows(src / "queries_sanitized.jsonl"))
    if len(gold) != 48 or set(gold) != set(queries):
        raise ValueError("expected 48 paired question IDs")
    groups = collections.defaultdict(dict)
    for k, g in gold.items():
        groups[g["layout"], g["scene"]][g["task"]] = k
    if len(groups) != 24 or any(set(p) != {"door","weigh"} or
        queries[p["door"]]["image"] != queries[p["weigh"]]["image"] for p in groups.values()):
        raise ValueError("invalid image pairs")
    return gold, queries, groups


def audit(src):
    gold, queries, groups = dataset(src)
    ans = indexed(rows(src / "answers.jsonl"))
    if set(ans) != set(gold):
        raise ValueError("answer IDs do not match")
    def parse(s):
        try:
            v = json.loads(s)
            if isinstance(v,dict) and set(v) == {"skill","target","destination"}:
                return [v["skill"], v["target"], v["destination"]]
        except ValueError:
            pass
        return ["invalid", None, None]
    y = {k:parse(clean(a["raw"])) for k,a in ans.items()}
    return dict(questions=len(ans), raw_exact=sum(parse(a["raw"]) == gold[k]["gold"] for k,a in ans.items()),
                stripped_exact=sum(y[k] == g["gold"] for k,g in gold.items()),
                skills=collections.Counter(v[0] for v in y.values()),
                identical_answers_on_same_image=sum(y[p["door"]] == y[p["weigh"]] for p in groups.values()),
                open_both_exact=sum(all(y[k]==gold[k]["gold"] for k in p.values())
                                    for (_,s),p in groups.items() if s=="open"),
                open_pairs=sum(s=="open" for _,s in groups))


def build(src, n):
    gold, queries, groups = dataset(src)
    chosen = sorted({l for l,_ in groups})[:n]
    jobs = []
    for (layout,scene), pair in sorted(groups.items()):
        if layout not in chosen:
            continue
        door, boat = {"closed":("closed","outside"),"open":("open","outside"),
                      "placed":("open","on_pan")}[scene]
        pic = queries[pair["door"]]["image"]
        def add(kind, task, prompt, expected, image=pic):
            jobs.append(dict(id=f"{layout}-{scene}-{kind}-{task}", layout=layout, scene=scene,
                             kind=kind, task=task, prompt=prompt, image=image, expected=expected))
        add("door_state","view","只看图。天平右侧防风门现在是打开还是关闭？只答 open、closed 或 unknown。",door)
        add("boat_state","view","只看图。蓝色称量舟在天平外还是秤盘上？只答 outside、on_pan 或 unknown。",boat)
        for task,k in pair.items():
            intent = queries[k]["prompt"].split("任务是",1)[1].splitlines()[0]
            facts = "右侧防风门已"+("打开" if door=="open" else "关闭")+"，称量舟"+("已放在秤盘中央。" if boat=="on_pan" else "在天平外。")
            goal = gold[k]["gold"][0]
            opts = ["open_shield","place_boat","done","need_view"]
            for name,order in [("direct",opts),("reversed",opts[::-1])]:
                prompt = "任务："+intent+" 只答一个下一步动作。可选 "+", ".join(order)+"。"
                add(name,task,prompt,goal)
                if name=="direct":
                    add("given_state",task,"已知当前状态："+facts+prompt,goal,None)
    random.Random(304).shuffle(jobs)
    return jobs


def ask(job, root, args):
    content = []
    image_hash = None
    if job["image"]:
        f = (root / job["image"]).resolve()
        if not f.is_relative_to(root) or f.suffix.lower() != ".png":
            raise ValueError("expected local PNG under --images")
        data = f.read_bytes()
        image_hash = hashlib.sha256(data).hexdigest()
        url = "data:image/png;base64,"+base64.b64encode(data).decode()
        content.append({"type":"image_url","image_url":{"url":url}})
    content.append({"type":"text","text":job["prompt"]})
    body = dict(model=args.model, messages=[dict(role="user",content=content)], temperature=0,
                max_tokens=args.limit,
                chat_template_kwargs=dict(enable_thinking=args.thinking))
    c = http.client.HTTPConnection("127.0.0.1",args.port,timeout=120)
    t = time.perf_counter()
    raw, finish, err = "", None, None
    try:
        c.request("POST","/v1/chat/completions",json.dumps(body).encode(),{"Content-Type":"application/json"})
        response = c.getresponse()
        if response.status != 200:
            raise ValueError("HTTP "+str(response.status))
        v = json.loads(response.read())["choices"][0]
        raw = v["message"].get("content") or ""
        finish = v.get("finish_reason")
        if not isinstance(raw,str) or re.search(r"</?(think|reasoning|analysis)\b",raw,re.I):
            raw = ""
            raise ValueError("Non-final content. Check server output parser")
        if args.thinking and clean(raw) not in {"closed","open","outside","on_pan","unknown",
                                                "open_shield","place_boat","done","need_view"}:
            raw = ""
            raise ValueError("No isolated final label. Check server output parser")
    except Exception as e:
        err = str(e)[:150]
    finally:
        c.close()
    return dict(job,raw=raw,finish=finish,error=err,image_sha=image_hash,ms=round(1000*(time.perf_counter()-t),2),
                limit=args.limit,thinking_requested=args.thinking,correct=(not err and finish=="stop" and clean(raw)==job["expected"]))


def summary(records):
    if not records:
        raise ValueError("no data")
    indexed(records)
    result = {}
    for name in sorted({r["kind"] for r in records}):
        subset=[r for r in records if r["kind"]==name]
        counts=collections.Counter(clean(r["raw"])[:36] for r in subset)
        res=dict(n=len(subset),correct=sum(r["correct"] for r in subset),outputs=counts,
                 errors=sum(bool(r["error"]) for r in subset),truncated=sum(r["finish"]=="length" for r in subset))
        if name in ("direct","reversed","given_state"):
            pairs=collections.defaultdict(list)
            for r in subset:
                if r["scene"]=="open":
                    pairs[r["layout"]].append(r)
            res["open_pairs"]=len(pairs)
            res["open_both"]=sum(len(p)==2 and all(r["correct"] for r in p) for p in pairs.values())
        result[name]=res
    return result


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("src",type=Path)
    ap.add_argument("--run",action="store_true")
    ap.add_argument("--model")
    ap.add_argument("--port",type=int,default=30011)
    ap.add_argument("--images",type=Path)
    ap.add_argument("--out",type=Path)
    ap.add_argument("--layouts",type=int,choices=[2,8],default=2)
    ap.add_argument("--thinking",action="store_true")
    ap.add_argument("--limit",type=int,choices=(128,1024))
    a=ap.parse_args()
    if a.limit is None:
        a.limit = 1024 if a.thinking else 128
    jobs=build(a.src,a.layouts)
    print(json.dumps(dict(archive=audit(a.src),planned=len(jobs)),ensure_ascii=False,indent=2))
    if a.run:
        if not (a.images and a.out and a.model):
            ap.error("--run needs --images, --model and a new --out")
        root=a.images.resolve()
        if any(not (root/j["image"]).is_file() for j in jobs if j["image"]):
            raise ValueError("missing local source images")
        results=[]
        with a.out.open("x",encoding="utf-8") as f:
            for j in jobs:
                r=ask(j,root,a)
                print(json.dumps(r,ensure_ascii=False),file=f,flush=True)
                results.append(r)
                if len(results)>=3 and all(x["error"] for x in results[-3:]):
                    raise RuntimeError("Three consecutive service errors. Inspect local server settings.")
        print(json.dumps(summary(results),ensure_ascii=False,indent=2))
