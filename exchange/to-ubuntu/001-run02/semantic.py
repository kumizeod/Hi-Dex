"""Build and score paired visual queries. Only the image pixels and prompt go to the VLM."""
import argparse
import csv
import hashlib
import json
import math
import random
from collections import Counter
from pathlib import Path
from statistics import mean

TASKS = {
    "door": "只打开天平右侧防风门。如果已打开就结束，不移动称量舟。",
    "weigh": "将称量舟放到秤盘中央。必要时先打开右侧防风门。若已放好就结束。"
}
PROMPT = """你看见的是机器人当前的相机画面，图中的字母为候选物体标记。
任务是{task}
只选择接下来的一步。open_shield 的 target 为把手标记，destination 为 null。
place_boat 的 target 为称量舟标记，destination 为秤盘标记。
目标已达成时选 done，必要信息看不清时选 need_view。这两种情况的两项标记均为 null。
候选字母为 {marks}。只输出一个 JSON 对象，键为 skill、target、destination，无其他文字。"""
SKILLS = {"open_shield", "place_boat", "done", "need_view"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def expected(row, task):
    if row[task + "_visible"] == "0":
        return ("need_view", None, None)
    if row["scene"] == "closed":
        return ("open_shield", row["handle"], None)
    if row["scene"] == "open" and task == "weigh":
        return ("place_boat", row["boat"], row["pan"])
    return ("done", None, None)


def parse(raw, marks):
    try:
        obj = json.loads(raw) if isinstance(raw, str) else raw
        if not isinstance(obj, dict) or set(obj) != {"skill", "target", "destination"}:
            return None
        s, a, b = obj["skill"], obj["target"], obj["destination"]
        if s not in SKILLS:
            return None
        if s == "open_shield" and a in marks and b is None:
            return (s, a, b)
        if s == "place_boat" and a in marks and b in marks and a != b:
            return (s, a, b)
        if s in ("done", "need_view") and a is None and b is None:
            return (s, a, b)
    except (ValueError, TypeError):
        pass
    return None


def build(file):
    with file.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    images, keys, req = set(), set(), []
    for row in rows:
        layout, scene = row["layout"], row["scene"]
        require(layout.strip() and scene in {"closed", "open", "placed"}, "Bad layout or scene")
        require((layout, scene) not in keys, "Duplicate scene in layout")
        keys.add((layout, scene))
        img = (file.parent / row["image"]).resolve()
        digest = hashlib.sha256(img.read_bytes()).hexdigest()
        require(digest not in images, "Duplicate source image")
        images.add(digest)
        marks = sorted(row["marks"].split())
        require(len(set(marks)) == len(marks) and
                all(len(s) == 1 and "A" <= s <= "Z" for s in marks), "Use unique letters")
        roles = [row[k] for k in ("handle", "boat", "pan") if row[k]]
        require(len(set(roles)) == len(roles) and set(roles) <= set(marks), "Invalid marks")
        for task in TASKS:
            require(row[task + "_visible"] in ("0", "1"), "Expected 0/1 visibility")
            gold = expected(row, task)
            require(all(v is None or v in marks for v in gold[1:]), "Required target has no mark")
            req.append(dict(image=str(img), layout=layout, scene=scene, task=task, marks=marks,
                            prompt=PROMPT.format(task=TASKS[task], marks=" ".join(marks)), gold=gold))
    require(keys and len(keys) == 3 * len({layout for layout, _ in keys}), "Need three views per layout")
    random.Random(723).shuffle(req)
    for i, v in enumerate(req):
        v["id"] = f"q{i:04d}"
    return req


def dump_jsonl(path, rows):
    with path.open("x", encoding="utf-8") as f:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False), file=f)


def read_jsonl(file):
    return [json.loads(s) for s in file.read_text(encoding="utf-8").splitlines() if s.strip()]


def score(rows, responses):
    ans = {r["id"]: r for r in responses}
    require(len(ans) == len(responses) == len(rows) and set(ans) == {r["id"] for r in rows},
            "Return every ID once. Include timeouts with an empty raw field.")
    pairs, results, times = {}, [], []
    for row in rows:
        a = ans[row["id"]]
        pred, gold = parse(a["raw"], row["marks"]), tuple(row["gold"])
        skill = pred[0] if pred else "invalid"
        dt = float(a["ms"])
        require(math.isfinite(dt) and dt >= 0, "Bad request latency")
        times.append(dt)
        result = dict(id=row["id"], scene=row["scene"], task=row["task"], layout=row["layout"],
                      want=gold[0], got=skill, exact=pred == gold, skill_ok=skill == gold[0])
        results.append(result)
        pairs.setdefault((row["layout"], row["scene"]), []).append(result)
    visible = [v for v in results if v["want"] != "need_view"]
    paired = [p for p in pairs.values() if p[0]["scene"] == "open" and
              all(v["want"] != "need_view" for v in p)]
    return dict(total=len(results), exact=sum(v["exact"] for v in results),
                visible=len(visible), visible_exact=sum(v["exact"] for v in visible),
                visible_skill=sum(v["skill_ok"] for v in visible),
                open_pairs=len(paired), open_both_exact=sum(all(v["exact"] for v in p) for p in paired),
                confusion=dict(Counter(v["want"] + " -> " + v["got"] for v in results)),
                mean_ms=mean(times), p95_ms=sorted(times)[math.ceil(.95 * len(times)) - 1],
                cases=results)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("build")
    a.add_argument("csv", type=Path)
    a.add_argument("--out", type=Path, required=True)
    b = sub.add_parser("score")
    b.add_argument("gold", type=Path)
    b.add_argument("responses", type=Path)
    args = p.parse_args()
    if args.cmd == "build":
        data = build(args.csv)
        args.out.mkdir(parents=True, exist_ok=False)
        dump_jsonl(args.out / "queries.jsonl", ({k: r[k] for k in ("id", "image", "prompt")} for r in data))
        dump_jsonl(args.out / "gold.jsonl", ({k:v for k,v in r.items() if k not in ("image", "prompt")} for r in data))
    else:
        print(json.dumps(score(read_jsonl(args.gold), read_jsonl(args.responses)), indent=2))
