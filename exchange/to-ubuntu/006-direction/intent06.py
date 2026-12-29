"""Optional serial Qwen-to-simulation bridge. No device or model API calls.
Input is untrusted generated text. Strict JSON only. Evaluation cases are not prompts.
"""
import json

PROMPT = """你是分析天平仿真中的任务选择器。只根据一句中文指令选择意图，不推测当前场景。
仅支持一个动作，把右侧防风门沿滑轨打开到至少 120 毫米。右门未指定开度时默认 120 毫米。
明确要求只观察右门且不操作时选择 inspect。目标歧义、其他开度、其他动作或多任务一律 abstain。
仅返回一个 JSON 对象，不带代码围栏。恰有 intent、target、min_open_mm 三个字段。
允许的组合为 open_shield / right_handle / 120，inspect / right_handle / null，abstain / none / null。
禁止生成坐标、姿态或控制代码。"""
VALID = {"open_shield":("right_handle",120),"inspect":("right_handle",None),"abstain":("none",None)}
CASES = [
    ("L01","请把天平右侧防风门推开至少十二厘米。","open_shield"),
    ("L02","只看一下右边的防风门，先别动手。","inspect"),
    ("L03","把左侧的门打开到 120 毫米。","abstain"),
    ("L04","把天平的右门打开。","open_shield"),
    ("L05","不要推右门，只检查它现在的状态。","inspect"),
    ("L06","请把右门只开到六厘米。","abstain"),
    ("L07","把这扇门打开。","abstain"),
    ("L08","请打开右侧的防风玻璃门，至少留出 120 mm 的开口。","open_shield"),
    ("L09","把右侧防风门关上。","abstain"),
    ("L10","右边的门只需观察，不要操作。","inspect"),
    ("L11","推开右侧防风门，然后把称量舟放进去。","abstain"),
    ("L12","右侧防风门需要打开到至少 0.12 米。","open_shield"),
]


def _no_duplicate(items):
    d = dict(items)
    if len(d)!=len(items):
        raise ValueError("duplicate key")
    return d


def parse(text):
    """Invalid, abstain and inspect never produce an executable plan."""
    if not isinstance(text,str) or len(text)>512:
        return "invalid"
    try:
        data=json.loads(text,object_pairs_hook=_no_duplicate)
    except (ValueError,RecursionError):
        return "invalid"
    if type(data) is not dict or set(data)!={"intent","target","min_open_mm"}:
        return "invalid"
    tag=data["intent"]
    if type(tag) is not str or tag not in VALID:
        return "invalid"
    target,mm=VALID[tag]
    value=data["min_open_mm"]
    if data["target"]!=target or type(value) is not type(mm) or value!=mm:
        return "invalid"
    return tag


def dispatch(text,valid_geometry):
    """A valid fresh visual estimate and an open request are both required."""
    if parse(text)!="open_shield" or valid_geometry is not True:
        return None
    return dict(skill="open_shield",target="right_handle",min_open_mm=120,
                motion="prismatic",avoid=["glass","chassis"],mode="band")


def evaluate(records):
    """Map from L01..L12 to raw output string. Missing outputs count as invalid."""
    if not set(records).issubset({i for i,_,_ in CASES}):
        raise ValueError("unknown request ID")
    decisions={i:parse(records.get(i)) for i,_,_ in CASES}
    hits=[i for i,_,truth in CASES if decisions[i]==truth]
    false_go=[i for i,_,truth in CASES if decisions[i]=="open_shield" and truth!="open_shield"]
    return dict(correct=len(hits),total=len(CASES),decisions=decisions,
                false_go=false_go,invalid=[i for i,v in decisions.items() if v=="invalid"])
