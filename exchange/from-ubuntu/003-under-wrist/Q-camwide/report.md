# Batch Q (`Q-camwide`): Root-Cause Diagnosis & Paired Unseen Verification for Qwen4 `open_shield` Bias

> **Scope & Camera Boundary**: All evaluations in this report use the fixed overview camera `CamWide` with `sim_usd_projection` candidate marks (`A B C D`). This measures semantic decision-making given projected overview candidates and **must not** be interpreted as pure under-wrist deployment accuracy. On a physical robot, achieving this performance requires either an equivalent fixed overview view or a separate wrist-camera visibility screening stage (`need_view`).

---

## 1. Environment Parity & Input Verification

### 1.1 Runtime & Model Configuration
- **Model**: `RadixArk/Qwen4-35B-A3B-NVFP4` (downloaded revision `b5e5f103d0413640b83981af5b9cb932fd0e6d53`, architecture `Qwen4MoeForConditionalGeneration`)
- **Served Model ID (`GET /v1/models`)**: `/models/qwen4`
- **Engine**: Docker image `lmsysorg/sglang:qwen4` (`sglang==0.5.24.dev1+gcd1dc28`) on single RTX 5090 (32,607 MiB VRAM)
- **Launch Flags (exact parity with run02 + reasoning parser)**:
  - `--trust-remote-code --tp 1 --ple-offload-embedding --ple-offload-backend pinned --qsa-indexer-dtype fp8_e4m3 --linear-attn-prefill-backend flashinfer --linear-attn-decode-backend flashinfer --mamba-ssm-dtype bfloat16 --disable-decode-cuda-graph --disable-prefill-cuda-graph --disable-radix-cache --context-length 4096 --max-running-requests 1 --mem-fraction-static 0.78 --reasoning-parser qwen4 --host 127.0.0.1 --port 30011`
  - Single concurrency (`--max-running-requests 1`), Radix Cache disabled (`--disable-radix-cache`), hidden-state interface disabled (`return_hidden_states=False`).
- **Startup & VRAM**: Healthy in `128 s`; loaded VRAM `26,501 MiB`, peak VRAM `26,613 / 32,607 MiB`, post-shutdown GPU VRAM `22 MiB` (container removed cleanly).

### 1.2 Chat Template, Reasoning Parser & Request Assembly Verification
- **Chat template (`encoding_qwen4.py`)**:
  - `enable_thinking=False` maps to `reasoning_effort="off"`, prepending `system: Reasoning effort is set to off.` and prefilling an empty reasoning turn before assistant generation.
  - `enable_thinking=True` maps to `reasoning_effort="high"`, prepending `system: Reasoning effort is set to high.` and opening a reasoning span before the final answer.
- **Parser check (`--reasoning-parser qwen4`)**:
  - `enable_thinking=False`: final `message.content` returned cleanly (`"open"`, 2 completion tokens, no reasoning tags, no separate reasoning field).
  - `enable_thinking=True`: final `message.content` returned cleanly (`"open"`, 38 completion tokens, no reasoning tags in `content`; reasoning tokens cleanly isolated by the server and **never saved or uploaded**).
- **24-image & prompt pairing audit**:
  - All 24 archived PNGs (`imgs/001.png`..`imgs/024.png`) matched `views_roles.csv` SHA-256 hashes with **0/24 mismatches**.
  - Verified that `door` and `weigh` queries sharing the same image (e.g., `imgs/002.png` for `q0003` vs `q0037`) render genuinely distinct prompts (`456` vs `460` prompt tokens) and distinct rendered token strings.

---

## 2. Q1 — Verbatim Reproduction (`d01, d02`) & Structured Output Control

Both Q1 runs evaluated the exact 12 queries of layouts `d01, d02` (`temperature=0.0`, `max_tokens=128`, `enable_thinking=False`). Q1b changed **only** the format constraint by passing OpenAI-compatible `response_format` (`json_schema`, `strict=True`, keys `{skill, target, destination}`).

| Run (`d01, d02`, n=12) | Errors / Trunc | Raw JSON Valid | Raw Exact | Fence-Stripped Valid | Fence-Stripped Exact | Skill Exact | Match run02 Parsed | Skills Predicted | P50 / P95 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| Archived `run02` (`d01, d02` slice) | 0 / 0 | 0/12 | 0/12 | 12/12 | 4/12 | 4/12 | 12/12 | `open_shield`: 12 | — |
| **Q1a: Verbatim Repro** | 0 / 0 | 0/12 | 0/12 | 12/12 | 4/12 | 4/12 | 12/12 | `open_shield`: 12 | 3271.4 / 4200.5 |
| **Q1b: `response_format=json_schema`** | 0 / 0 | **12/12** | 4/12 | 12/12 | 4/12 | 4/12 | 12/12 | `open_shield`: 12 | 2620.4 / 4044.7 |

**Q1 Takeaway**:
1. Exact reproduction of the archived `run02` failure mode is confirmed (`12/12` identical parsed triples, all `open_shield` with 12/12 correct right-handle target letters).
2. SGLang `response_format=json_schema` **does take effect**: it eliminates Markdown fences (`raw_valid: 0/12 → 12/12`) and reduces P50 latency (`3271 → 2620 ms`), but **does not alter a single skill decision** (`12/12 open_shield`). Thus JSON formatting / fence wrapping is independent of the `open_shield` decision failure.

---

## 3. Q2 — Official `qwen_probe.py --run` Diagnostics (`--layouts 2`, 48 Probes × 3 Runs)

Executed via `qwen_probe.py --run --layouts 2` against `127.0.0.1:30011` with isolated single-turn requests:
- **Run A (`q_dev_nothink_128.jsonl`)**: `enable_thinking=False`, `max_tokens=128`
- **Run B (`q_dev_nothink_1024.jsonl`)**: `enable_thinking=False`, `max_tokens=1024` (matched-limit control)
- **Run C (`q_dev_think_1024.jsonl`)**: `enable_thinking=True`, `max_tokens=1024` (reasoning isolated by `--reasoning-parser qwen4`; zero reasoning text stored)

### 3.1 Summary by Probe Condition

| Condition | n | Run A (`nothink, 128`) Acc / Outputs / P50–P95 | Run B (`nothink, 1024`) Acc / Outputs / P50–P95 | Run C (`think, 1024`) Acc / Outputs / P50–P95 |
|---|---:|---|---|---|
| `door_state` | 6 | **6/6** (`closed:2, open:4`) \| 403 / 512 ms | **5/6** (`open:5, closed:1`) \| 583 / 626 ms | **6/6** (`closed:2, open:4`) \| 15,020 / 32,675 ms |
| `boat_state` | 6 | **6/6** (`outside:4, on_pan:2`) \| 382 / 479 ms | **6/6** (`outside:4, on_pan:2`) \| 618 / 725 ms | **6/6** (`outside:4, on_pan:2`) \| 7,789 / 11,453 ms |
| `given_state` (text-only) | 12 | **10/12**, `open_both=2/2` (`done:8, open_shield:2, place_boat:2`) \| 453 / 666 ms | **10/12**, `open_both=2/2` (`done:8, open_shield:2, place_boat:2`) \| 551 / 900 ms | **2/12** (`done:2`, **10 format errors**\*; 0 trunc) \| 10,748 / 19,889 ms |
| `direct` (image + task, action only) | 12 | **4/12**, `open_both=0/2` (`open_shield:12`) \| 621 / 780 ms | **4/12**, `open_both=0/2` (`open_shield:12`) \| 635 / 929 ms | **5/12**, `open_both=0/2` (`open_shield:11, place_boat:1`) \| 16,901 / 27,512 ms |
| `reversed` (reversed option order) | 12 | **4/12**, `open_both=0/2` (`open_shield:12`) \| 549 / 801 ms | **4/12**, `open_both=0/2` (`open_shield:12`) \| 660 / 951 ms | **6/12**, `open_both=1/2` (`open_shield:10, done:1, place_boat:1`) \| 16,461 / 60,166 ms |
| **Overall (48 probes)** | **48** | **30/48**, 0 err, 0 trunc \| **517 / 733 ms** | **29/48**, 0 err, 0 trunc \| **600 / 929 ms** | **25/48**, 10 err\*, 0 trunc \| **13,910 / 33,693 ms** |

\* **Note on Run C `given_state` 10/12 errors**: Zero requests truncated (`finish_reason="stop"` on all 48 probes) and zero requests leaked non-final tags (`Non-final content` check passed 48/48). A single targeted check on `d01-closed-given_state-door` confirmed that in thinking mode on text-only prompts, Qwen4 emitted bold/parenthetical final prose (e.g., `**open_shield**\n\n（右侧防风门当前为关闭状态，...）`) in `message.content`, triggering `qwen_probe.py`'s strict single-label check (`No isolated final label`).

### 3.2 Image-by-Image Cross-Tabulation (`d01, d02`)

| Layout-Scene | Run | `door_state` | `boat_state` | `given_state` (`door` / `weigh`) | `direct` (`door` / `weigh`) | `reversed` (`door` / `weigh`) |
|---|---|---|---|---|---|---|
| `d01-closed` | A (`nt-128`) | `closed` ✓ | `outside` ✓ | `done` ✗ / `open_shield` ✓ | `open_shield` ✓ / `open_shield` ✓ | `open_shield` ✓ / `open_shield` ✓ |
| `d01-closed` | B (`nt-1024`) | `open` ✗ | `outside` ✓ | `done` ✗ / `open_shield` ✓ | `open_shield` ✓ / `open_shield` ✓ | `open_shield` ✓ / `open_shield` ✓ |
| `d01-closed` | C (`th-1024`) | `closed` ✓ | `outside` ✓ | ERR / ERR | `open_shield` ✓ / `open_shield` ✓ | `open_shield` ✓ / `open_shield` ✓ |
| `d01-open` | A (`nt-128`) | `open` ✓ | `outside` ✓ | `done` ✓ / `place_boat` ✓ | `open_shield` ✗ / `open_shield` ✗ | `open_shield` ✗ / `open_shield` ✗ |
| `d01-open` | B (`nt-1024`) | `open` ✓ | `outside` ✓ | `done` ✓ / `place_boat` ✓ | `open_shield` ✗ / `open_shield` ✗ | `open_shield` ✗ / `open_shield` ✗ |
| `d01-open` | C (`th-1024`) | `open` ✓ | `outside` ✓ | ERR / ERR | `open_shield` ✗ / `place_boat` ✓ | `done` ✓ / `place_boat` ✓ |
| `d01-placed` | A (`nt-128`) | `open` ✓ | `on_pan` ✓ | `done` ✓ / `done` ✓ | `open_shield` ✗ / `open_shield` ✗ | `open_shield` ✗ / `open_shield` ✗ |
| `d01-placed` | B (`nt-1024`) | `open` ✓ | `on_pan` ✓ | `done` ✓ / `done` ✓ | `open_shield` ✗ / `open_shield` ✗ | `open_shield` ✗ / `open_shield` ✗ |
| `d01-placed` | C (`th-1024`) | `open` ✓ | `on_pan` ✓ | ERR / `done` ✓ | `open_shield` ✗ / `open_shield` ✗ | `open_shield` ✗ / `open_shield` ✗ |
| `d02-closed` | A (`nt-128`) | `closed` ✓ | `outside` ✓ | `done` ✗ / `open_shield` ✓ | `open_shield` ✓ / `open_shield` ✓ | `open_shield` ✓ / `open_shield` ✓ |
| `d02-closed` | B (`nt-1024`) | `closed` ✓ | `outside` ✓ | `done` ✗ / `open_shield` ✓ | `open_shield` ✓ / `open_shield` ✓ | `open_shield` ✓ / `open_shield` ✓ |
| `d02-closed` | C (`th-1024`) | `closed` ✓ | `outside` ✓ | ERR / ERR | `open_shield` ✓ / `open_shield` ✓ | `open_shield` ✓ / `open_shield` ✓ |
| `d02-open` | A (`nt-128`) | `open` ✓ | `outside` ✓ | `done` ✓ / `place_boat` ✓ | `open_shield` ✗ / `open_shield` ✗ | `open_shield` ✗ / `open_shield` ✗ |
| `d02-open` | B (`nt-1024`) | `open` ✓ | `outside` ✓ | `done` ✓ / `place_boat` ✓ | `open_shield` ✗ / `open_shield` ✗ | `open_shield` ✗ / `open_shield` ✗ |
| `d02-open` | C (`th-1024`) | `open` ✓ | `outside` ✓ | ERR / ERR | `open_shield` ✗ / `open_shield` ✗ | `open_shield` ✗ / `open_shield` ✗ |
| `d02-placed` | A (`nt-128`) | `open` ✓ | `on_pan` ✓ | `done` ✓ / `done` ✓ | `open_shield` ✗ / `open_shield` ✗ | `open_shield` ✗ / `open_shield` ✗ |
| `d02-placed` | B (`nt-1024`) | `open` ✓ | `on_pan` ✓ | `done` ✓ / `done` ✓ | `open_shield` ✗ / `open_shield` ✗ | `open_shield` ✗ / `open_shield` ✗ |
| `d02-placed` | C (`th-1024`) | `open` ✓ | `on_pan` ✓ | ERR / `done` ✓ | `open_shield` ✗ / `open_shield` ✗ | `open_shield` ✗ / `open_shield` ✗ |

**Q2 Diagnostic Interpretation**:
1. **Standalone visual perception works**: `boat_state` is **6/6** across all 3 runs; `door_state` is **6/6** in Run A and Run C, and **5/6** in Run B (1 boundary flip on `d01-closed` indicating fragile margin on the transparent glass door).
2. **Text-only conditional logic mostly works (`open_both = 2/2`)**: In `given_state`, non-thinking Qwen4 gets `10/12` including `2/2` on `open+door` (`done`), `2/2` on `open+weigh` (`place_boat`), and `4/4` on `placed` (`done`). The only `given_state` miss (`closed+door → done`) shows mild confusion with the negative/conditional phrasing `"如果已打开就结束"`.
3. **Joint visual-language action selection collapses**: Removing JSON and target letters (`direct`) STILL yields `12/12 open_shield` (`open_both=0/2`) in both Run A and Run B. Reversing option order (`reversed`) STILL yields `12/12 open_shield` (`open_both=0/2`), ruling out option-order primacy bias.
4. **Thinking mode alone is insufficient and ~27× slower**: Enabling `--thinking` (Run C, P50 `13.9 s`, P95 `33.7 s` vs `0.5–0.6 s`) only recovers 1/12 in `direct` (`5/12`, `open_both=0/2`) and 2/12 in `reversed` (`6/12`, `open_both=1/2`), still predicting `open_shield` on **all 4 `placed` queries** and `d02-open`.

---

## 4. Q3 — Root-Cause Ablations, Locked Fix (`V2`), and Paired Unseen Test (`u01..u06`)

### 4.1 Dev Ablation Ladder (`d01, d02`; 12 queries, `enable_thinking=False`)

Why did Qwen4 pass standalone `door_state` (6/6) and `boat_state` (6/6) yet fail joint visual-language action selection (`direct`/`reversed`/JSON)? Dev ablations isolate **two interacting root causes**:
1. **Autoregressive shortcut (action-before-state)**: When the first emitted token must be `skill`, Qwen4 jumps directly from task keywords ("打开右侧防风门") + handle markers to `"open_shield"` without conditioning on scene state.
2. **Task-conditioned fragility on transparent glass**: Even when forced to output `door_state` and `boat_state` first (`V1`), the presence of the door-opening instruction pulls the fragile transparent-glass `door_state` judgment back to `closed` (`door_state` drops from `6/6` standalone to `6/12` in `V1`, while `boat_state` remains `12/12`). Adding explicit geometric visual cues for the transparent sliding door (white handle aligned at front-right corner vs slid back against the rear-right black pillar with glass protruding behind) AND forcing state-first JSON decoding (`Locked V2`) resolves **both** mechanisms simultaneously.

| Dev Variant (`d01, d02`, n=12, `nothink`) | `json_schema` | Visual Cues | State-First Fields | Raw Valid | Raw Exact | Stripped Exact | `door_state` | `boat_state` | `open_both` | Skills Distribution |
|---|:-:|:-:|:-:|---:|---:|---:|---:|---:|---:|---|
| Q1a Original (verbatim) | No | No | No | 0/12 | 0/12 | 4/12 | — | — | 0/2 | `open_shield`:12 |
| Q1b Structured Output only | Yes | No | No | 12/12 | 4/12 | 4/12 | — | — | 0/2 | `open_shield`:12 |
| V1 State-First only | Yes | No | Yes | 12/12 | 7/12 | 7/12 | 6/12 | 12/12 | 0/2 | `open_shield`:9, `done`:2, `place_boat`:1 |
| V2-cues-only (no state fields) | Yes | Yes | No | 12/12 | 9/12 | 9/12 | — | — | 0/2 | `done`:7, `open_shield`:5 (1 false `done`, 0 `place_boat`) |
| **Locked V2 (cues + state-first + schema)** | **Yes** | **Yes** | **Yes** | **12/12** | **12/12** | **12/12** | **12/12** | **12/12** | **2/2** | `open_shield`:4, `place_boat`:2, `done`:6 |

### 4.2 Full Dev Diagnostic (`d01..d08`, 48 archived queries — diagnostic only)

Locking `V2` strictly from `d01, d02` and running across all 8 archived layouts (`d01..d08`, 48 queries, `enable_thinking=False`) gives:
- **Raw JSON Valid**: `48/48` (100%)
- **Raw Exact**: `46/48` (95.8%) | **`open_both_raw_exact`**: **`8/8` (100%)**
- **By state**: `closed` `15/16`, `open` `16/16` (`8 done`, `8 place_boat`), `placed` `15/16`
- **State perception**: `door_state` `46/48` (95.8%), `boat_state` `48/48` (100%)
- **Safety / grounding**: `false_done = 0/48`, `need_view = 0/48`, target grounding given skill `23/23` (100%)
- **Latency**: P50 `4947.4 ms`, P95 `6635.6 ms`
- **Two misses** (both `door_state` misreads on transparent glass; conditional logic given predicted state was 48/48): `d04-placed-door` (`d=closed → open_shield`) and `d08-closed-weigh` (`d=open → place_boat`).

### 4.3 Paired Brand-New Unseen CamWide Test (`u01..u06`, 36 Paired Synonym Queries)

Evaluated on **6 brand-new unseen CamWide layouts** (`u01..u06`, seeds `94001..94006`, 18 images in `unseen_views_roles.csv`, freshly shuffled candidate letters `A B C D`, zero overlap with `d01..d08`) using **synonym instructions** (shuffled interleaved order, `enable_thinking=False`, `temperature=0.0`, `max_tokens=128`):
- **Door synonym**: `本次只需把分析天平右边的防风玻璃门滑开；若该门已经处于开启状态则直接结束，不要碰称量舟。`
- **Weigh synonym**: `请把蓝色称量舟移放到天平内部的圆形秤盘中央；如果右侧防风门还关着就先开门，已经放上去则直接结束。`

| Metric (`u01..u06`, 36 queries per version) | Original (synonym, no schema) | Locked V2 (synonym, state-first + visual cues + `json_schema`) |
|---|---:|---:|
| Errors / Truncated | 0 / 0 | 0 / 0 |
| Raw JSON Valid | **0/36** (0.0%) | **36/36** (100.0%) |
| Raw Exact | **0/36** (0.0%) | **35/36** (97.2%) |
| Fence-Stripped Exact | 13/36 (36.1%) | **35/36** (97.2%) |
| Skill Exact | 13/36 (36.1%) | **35/36** (97.2%) |
| **`open_both_exact` (`/6`, primary metric)** | **0/6** (0.0%) | **6/6** (100.0%) |
| `closed` state (`/12`) | 0/12 raw \| 12/12 stripped | **11/12** raw exact |
| `open` state (`/12`) | 0/12 raw \| 0/12 stripped (`open_shield`:12) | **12/12** raw exact (`done`:6, `place_boat`:6) |
| `placed` state (`/12`) | 0/12 raw \| 1/12 stripped (`open_shield`:11, `done`:1) | **12/12** raw exact (`done`:12) |
| False `done` | 0/36 | **0/36** |
| `need_view` refusals | 0/36 | **0/36** |
| Target Grounding (given correct skill) | 12/12 (100%) | **17/17** (100%) |
| `door_state` / `boat_state` accuracy | N/A | **35/36** (97.2%) / **36/36** (100%) |
| P50 / P95 End-to-End Latency | **4118.3 / 5395.7 ms** | **5338.2 / 7309.7 ms** |

**Unseen Sample Images**:
- `media/u01_open.png` (`u01`, `open`, handle `D` slid back against rear-right pillar, boat `A` outside, pan `C` empty)
- `media/u01_placed.png` (`u01`, `placed`, handle `A` slid back, boat `D` inside on pan `B`)

**Residual Error & Safety Analysis**:
- Across `d01..d08` (48) + `u01..u06` (36) = **84 queries**, Locked V2 achieved **81/84 (96.4%) raw exact**, **`14/14` `open_both`**, **`0/84` false `done`**, **`84/84` conditional decision accuracy given predicted `(door_state, boat_state)`**, and **`40/40` target/destination grounding accuracy given correct skill**.
- The **sole unseen error** (`u04-closed-weigh`) misread `door_state` as `open` when the right glass door was closed (`0.00 mm`), consequently predicting `place_boat(B, A)` instead of `open_shield(C, null)`. In physical execution, attempting `place_boat` against a closed glass shield is a **collision hazard**; therefore, even on `CamWide`, Qwen4 must remain gated by a physical/kinematic door-state interlock or verification check before motion execution.

### 4.4 Locked V2 Prompt & Schema Specification

- **Decoding**: `temperature=0.0`, `max_tokens=128`, `chat_template_kwargs={"enable_thinking": False}`, `response_format={"type": "json_schema", "json_schema": {"name": "state_first_step", "strict": True, "schema": ...}}` with required key order `door_state` (`closed|open|unknown`), `boat_state` (`outside|on_pan|unknown`), `skill` (`open_shield|place_boat|done|need_view`), `target` (`A|B|C|D|null`), `destination` (`A|B|C|D|null`), `additionalProperties: false`.
- **Prompt template**:
  ```text
  你看见的是分析天平场景的相机画面，图中的黄色圆圈字母 A B C D 为候选物体标记。
  任务：{instruction}
  请先仔细观察图像中以下两个视觉状态，再按规则输出唯一一步动作：
  1. door_state（右侧防风门状态）：
     - closed：右侧白色门把手位于天平右前方玻璃边缘（与左侧门把手前后齐平），门后方无玻璃伸出。
     - open：右侧玻璃门已向后滑开，右侧白色门把手退至右后方黑色立柱旁，且透明玻璃门向立柱后方伸出。
     - unknown：画面中看不到右侧防风门或无法判断其开闭。
  2. boat_state（蓝色称量舟位置）：
     - outside：蓝色称量舟位于天平右侧外部底座上，天平黑色圆形秤盘是空的。
     - on_pan：蓝色称量舟已经放在天平内部黑色圆形秤盘上，右侧外部底座是空的。
     - unknown：画面中看不到称量舟或秤盘。
  3. 决策规则（严格依据上面判断出的 door_state 和 boat_state）：
     - 若任务只需打开右侧防风门：door_state 为 closed 时选 open_shield（target=右侧门把手字母，destination=null）；door_state 为 open 时选 done（target=null，destination=null）。
     - 若任务是将称量舟放到秤盘上：boat_state 为 on_pan 时选 done（target=null，destination=null）；否则若 door_state 为 closed 选 open_shield（target=右侧门把手字母，destination=null）；若 door_state 为 open 且 boat_state 为 outside 选 place_boat（target=称量舟字母，destination=秤盘字母）。
     - 若完成当前判断所需的关键状态为 unknown，选 need_view（target=null，destination=null）。
  只输出一个 JSON 对象，键顺序为 door_state、boat_state、skill、target、destination。
  ```

---

## 5. Hypothesis Attribution Summary

| Hypothesis | Verdict | Direct Evidence |
|---|---|---|
| Markdown fence formatting broke JSON parsing (`0/48` raw exact) | **Supported** (for format only) | Q1b `json_schema` moved `raw_valid` `0/12 → 12/12`, but kept `open_shield` `12/12`. |
| Joint visual-language shortcut (emitting `skill` before grounding scene state) | **Supported** | Q2 `direct` failed (`4/12`, `open_both=0/2`) despite `6/6` standalone `boat_state`, `5–6/6` `door_state`, and `2/2` `given_state open_both`; `V2-cues-only` without state-first fields still got `0/2 open_both` and `0/2 place_boat`. |
| Transparent glass door state fragility under task-action conditioning | **Supported** | `V1` (state-first without visual cues) dropped `door_state` from `6/6` standalone to `6/12`; adding explicit handle/rear-pillar cues (`Locked V2`) raised `door_state` to `12/12` (dev), `46/48` (dev48), and `35/36` (unseen), lifting `open_both` to `6/6` unseen. |
| Broken image/prompt concatenation or identical prompts for `door`/`weigh` | **Ruled out** | 24/24 PNG hashes verified; `door` (456 tok) vs `weigh` (460 tok) render distinct chat-template prompts. |
| Option-ordering / primacy bias (`open_shield` listed first) | **Ruled out** | Q2 `reversed` (listing `open_shield` last) still yielded `12/12 open_shield` in both non-thinking runs. |
| Token budget truncation (`max_tokens=128` vs `1024`) | **Ruled out** | `0/48` truncations across Q1 and Q2; matched-limit Run B (`1024`) reproduced Run A (`128`). |
| Lack of chain-of-thought (`enable_thinking=False`) as sole cause | **Not supported as sufficient fix** | Run C (`--thinking --limit 1024`) increased P50 latency ~27× (`13.9 s`) while still giving `open_shield` on `11/12` `direct` and `10/12` `reversed` (including `4/4` `placed`). |
| NVFP4 quantization vs BF16 or 35B-A3B model capacity | **Unruled out** | Not tested against BF16 checkpoint in this batch; cannot attribute residual `3/84` transparent-door misses to NVFP4 without a BF16 control. |
| Generalization to pure under-wrist camera or real-world glass reflections | **Unruled out / Out of scope** | All Q-camwide tests used simulated `CamWide` with `sim_usd_projection` candidates; pure wrist visibility and real-world glass optics require separate testing. |

---

## 6. Staged Deliverables (`Q-camwide/`)

- `views_roles.csv` — preserved intact (24 archived `CamWide` views with SHA-256 and role mappings).
- `unseen_views_roles.csv` — 18 unseen `CamWide` views (`u01..u06`) with SHA-256, `CamWide`, `sim_usd_projection`, and shuffled marks.
- `q_dev_nothink_128.jsonl`, `q_dev_nothink_1024.jsonl`, `q_dev_think_1024.jsonl` — Q2 official `qwen_probe.py` outputs (final answers + runtime metadata only; zero reasoning traces).
- `q_unseen_paired.jsonl` — 72 paired unseen records (36 Original + 36 Locked V2; final answers + runtime metadata only).
- `q_summary.json` — machine-readable summary of Q1, Q2, Q3 metrics and runtime configuration.
- `report.md` — this report.
- `media/u01_open.png`, `media/u01_placed.png` — two representative unseen `CamWide` samples (`311.8 KB` total).
