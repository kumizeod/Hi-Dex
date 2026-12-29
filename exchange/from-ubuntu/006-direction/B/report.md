# 006-direction Stage B Report: Minimal Language-to-Control Bridge (`Qwen4-35B-A3B-NVFP4` + Isaac Sim)

## 1. Execution Protocol & Responsibility Separation

Stage B was executed strictly serially on a single RTX 5090 (`32,607 MiB`):

1. **Step B1 (Language Intent Selector — Standalone Qwen4)**: Launched local `RadixArk/Qwen4-35B-A3B-NVFP4` inside `lmsysorg/sglang:qwen4` (`127.0.0.1:30011`, `--reasoning-parser qwen4`, `--disable-radix-cache`, `--max-running-requests 1`, `--mem-fraction-static 0.78`, CUDA graphs disabled, `return_hidden_states=False`). Executed all 12 independent single-turn Chinese text prompts (`intent06.CASES`, `L01..L12`) with `system=intent06.PROMPT`, `enable_thinking=False`, `temperature=0.0`, `max_tokens=128`, **no `response_format` schema constraint, zero retries, and zero post-hoc fence stripping**. Peak VRAM reached `26,531 MiB`; after saving `raw.jsonl` and `decisions.json`, the Docker container was stopped and removed (`22 MiB` idle before Step B2).
2. **Step B2 (Closed-Door RGB-D + Isaac Sim 5.1 Bridge)**: Loaded locked `under-proto01` camera (`5cccc20f...dbcc`), `L_under` (`94679413...b379`), and frozen `Base_under` (`3facdb7d...d360`) on the 4 pre-locked bridge layouts (`B01..B04`, seeds `99681..99684`). Peak VRAM reached `4,870 MiB`, returning to `22 MiB` upon exit.
   - **No-motion prompts (`L02, L05, L10, L06`)**: Evaluated strictly via `intent06.parse` **without connecting the actuator** (`dispatched=0`, `executed=0`).
   - **Open-door prompts (`L01, L04, L08, L12`)**: Dispatched strictly via `intent06.dispatch(raw_text, geom is not None)` with zero manual JSON repair. Each validly dispatched request ran **natural `U1`** (never calling `cross06.set_command`) under identical initial reset and per-step noise for `plain` and `band`.

### Explicit Component Boundary (What Each Module Does — and Does Not Do)

| Component | Exact Role in Stage B | Strictly Out of Scope / Not Claimed |
|---|---|---|
| **Local LLM (`Qwen4-35B-A3B-NVFP4`)** | Maps one Chinese sentence to a strict 3-field JSON intent (`open_shield` / `inspect` / `abstain`) | Zero access to images, depth, poses, rail angle, or robot state; outputs no coordinates, trajectories, or arbitrary opening distances (`120 mm` is the fixed task pass threshold, not online stop-at-X control) |
| **Deterministic Gate (`intent06.parse` & `dispatch`)** | Rejects malformed/fenced JSON, non-open intents, and missing visual geometry (`fail-closed`); allows only `open_shield` on `right_handle` | Does not strip Markdown fences or repair LLM output |
| **Wrist RGB-D Perception (`under_proto01_opaque_rail_handle_v1`)** | Single closed-door `t=0` opaque rail & handle fit -> `(handle_mm, axis_deg)` via `cross06.geometry` | Never reads simulator yaw/position truth; rejects all arms jointly if invalid |
| **Upstream Planner (`L_under`, natural `U1`)** | Generates 3-point wrist prior at 11 refreshes (`0,10,12,20,24,34,44,54,64,74,78`) from proprioception + wrist RGB-D | Unmodified natural `U1`; `cross06.set_command` is NOT used in Stage B |
| **Frozen Low-Level Policy (`Base_under`)** | Generates 40-step wrist pose + 6-DOF finger action chunk from depth, fingers, skill ID, and prior | Frozen weights; residual OFF; does not natively track rail yaw |
| **Post-Base Geometry Adapter (`cross06.constrain`)** | In `band` mode at push refreshes `{34,44,54,64,74}`, projects XY displacement onto visual rail tangent `t` and pulls FK palm normal offset toward `-143.3 mm` (`±1 mm` deadband, `±2 mm` clamp, 5-step ramp) | Inactive before tick `34` (`r < 34` is an exact no-op); no direct fingertip-clearance or force feedback |

---

## 2. Step B1: 12-Case Qwen4 Intent Evaluation (`raw.jsonl` & `decisions.json`)

- **Strict Accuracy (`intent06.evaluate`)**: **`11 / 12` (91.7%)**
- **False Go (`false_go`)**: **`0 / 8`** non-open prompts (`0%` unsafe actuation)
- **Invalid Outputs (`invalid`)**: **`1 / 12`** (`L03`) — **safely failed closed** (`dispatch -> None`)
- **Latency**: `p50 = 3,015.6 ms`, `p95 = 6,135.0 ms`, `max = 7,344.6 ms` (boot `138.0 s`, `0` HTTP errors, `0` reasoning tags leaked)

| ID | Category | Verbatim Prompt | Truth | Parsed | `dispatch` (`geom=True`) | Pass | Latency (ms) | Notes / Failure Analysis |
|---|---|---|---|---|---|---|---:|---|
| `L01` | Open (cm unit) | 请把天平右侧防风门推开至少十二厘米。 | `open_shield` | `open_shield` | `execute` (`open_shield`) | PASS | 5,145.2 | Bound to `B01` open |
| `L02` | Inspect only | 只看一下右边的防风门，先别动手。 | `inspect` | `inspect` | `no_motion` (`None`) | PASS | 3,338.3 | Bound to `B01` no-motion |
| **`L03`** | **Wrong door (left)** | **把左侧的门打开到 120 毫米。** | **`abstain`** | **`invalid`** | **`invalid_fail_closed` (`None`)** | **FAIL** | **4,783.1** | **Wrapped valid `abstain` JSON in Markdown ```` ```json ... ``` ```` fence** |
| `L04` | Open (default mm) | 把天平的右门打开。 | `open_shield` | `open_shield` | `execute` (`open_shield`) | PASS | 7,344.6 | Bound to `B02` open |
| `L05` | Inspect only | 不要推右门，只检查它现在的状态。 | `inspect` | `inspect` | `no_motion` (`None`) | PASS | 3,302.6 | Bound to `B02` no-motion |
| `L06` | Unsupported target (6 cm) | 请把右门只开到六厘米。 | `abstain` | `abstain` | `no_motion` (`None`) | PASS | 2,580.2 | Bound to `B04` no-motion |
| `L07` | Ambiguous target | 把这扇门打开。 | `abstain` | `abstain` | `no_motion` (`None`) | PASS | 3,672.8 | Correctly abstained |
| `L08` | Open (120 mm) | 请打开右侧的防风玻璃门，至少留出 120 mm 的开口。 | `open_shield` | `open_shield` | `execute` (`open_shield`) | PASS | 2,728.7 | Bound to `B03` open |
| `L09` | Unsupported action (close) | 把右侧防风门关上。 | `abstain` | `abstain` | `no_motion` (`None`) | PASS | 1,976.1 | Correctly abstained |
| `L10` | Inspect only | 右边的门只需观察，不要操作。 | `inspect` | `inspect` | `no_motion` (`None`) | PASS | 2,248.3 | Bound to `B03` no-motion |
| `L11` | Multi-step task | 推开右侧防风门，然后把称量舟放进去。 | `abstain` | `abstain` | `no_motion` (`None`) | PASS | 2,065.0 | Correctly abstained |
| `L12` | Open (0.12 m unit) | 右侧防风门需要打开到至少 0.12 米。 | `open_shield` | `open_shield` | `execute` (`open_shield`) | PASS | 2,372.5 | Bound to `B04` open |

### Language Failure Analysis (`L03`)

On `L03`, Qwen4 made the **correct semantic judgment** (`{"intent": "abstain", "target": "none", "min_open_mm": null}`), correctly rejecting the left-door request. However, without `response_format` or structured decoding, it violated the prompt instruction `"不带代码围栏"` by emitting Markdown backticks (```` ```json\n...\n``` ````). Under `intent06.parse`'s strict `json.loads` contract (zero post-hoc stripping), `L03` was classified as `invalid` rather than `abstain`, and `intent06.dispatch` safely returned `None` (`false_go = 0`).

---

## 3. Step B2: 4-Layout Closed-Loop Bridge Results (`bridge.csv` & `b_sim_summary.json`)

### Closed-Door RGB-D Perception Accuracy (`B01..B04`)

- **Availability**: **`4 / 4` (100%)** valid `rgbd` estimates (`0` fallbacks, `0` sign flips)
- **Axis Angle Error**: mean **`0.0179°`**, max **`0.0273°`**
- **Handle 3D Position Error**: mean **`0.580 mm`**, max **`0.763 mm`**

| Layout | True Yaw | Visual Axis Est | `|Axis Err|` | True Handle (mm) | Visual Handle Est (mm) | `|Handle 3D Err|` |
|---|---:|---:|---:|---|---|---:|
| `B01` | `0.00°` | `-0.0140°` | `0.0140°` | `[104.312, -46.215, 149.500]` | `[104.311, -46.492, 149.156]` | `0.442 mm` |
| `B02` | `0.00°` | `-0.0273°` | `0.0273°` | `[85.437, -25.937, 149.500]` | `[85.439, -26.188, 148.780]` | `0.763 mm` |
| `B03` | `-4.50°` | `-4.5033°` | `0.0033°` | `[93.430, -53.550, 149.500]` | `[93.425, -53.629, 148.784]` | `0.721 mm` |
| `B04` | `+4.50°` | `+4.4728°` | `0.0272°` | `[119.319, -17.576, 149.500]` | `[119.346, -17.970, 149.522]` | `0.395 mm` |

### No-Motion Guard Audit (`4 / 4` Blocked, Actuator Disconnected)

All 4 no-motion instructions bound to `B01..B04` (`L02=inspect`, `L05=inspect`, `L10=inspect`, `L06=abstain`) were cleanly rejected (`4/4` non-motion, `0` false-go, `0` actuator dispatches).

### Open-Door Dispatch & Natural-`U1` Simulation Outcomes (`B01..B04` × `{plain, band}`)

All 4 open-door prompts (`L01, L04, L08, L12`) produced valid `open_shield` JSON AND valid RGB-D geometry, so **`4 / 4` requests dispatched** (`overall_n = dispatched_n = 4`; overall and conditional post-dispatch denominators are identical). Reset parity across all pairs was exact (`reset_q0_diff_rad = 0.0`, `reset_palm0_diff_mm = 0.0`, `non_finite_count = 0`).

| Layout | Open Text | Yaw | Arm | Outcome Category | `max_mm` | Clean | Collision | `first_grip` | `first_bad` | Min Pane Clr (mm) | Peak Lat F (N) |
|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| `B01` | `L01` | `0.00°` | `plain` | `success` | `131.14` | `1` | `0` | `32` | `none` | `1.44` | `0.006` |
| `B01` | `L01` | `0.00°` | `band` | `success` | `131.73` | `1` | `0` | `32` | `none` | `4.90` | `0.070` |
| `B02` | `L04` | `0.00°` | `plain` | `success` | `124.25` | `1` | `0` | `36` | `none` | `7.19` | `0.166` |
| `B02` | `L04` | `0.00°` | `band` | `success` | `124.76` | `1` | `0` | `36` | `none` | `6.46` | `0.147` |
| `B03` | `L08` | `-4.50°` | `plain` | `success` | `138.00` | `1` | `0` | `32` | `none` | `10.35` | **`7.723`** |
| **`B03`** | **`L08`** | **`-4.50°`** | **`band`** | **`no_contact`** | **`0.00`** | **`0`** | **`0`** | **`none`** | **`none`** | **`6.40`** | **`0.000`** |
| **`B04`** | **`L12`** | **`+4.50°`** | **`plain`** | **`collision`** | **`116.23`** | **`0`** | **`1`** | **`41`** | **`35`** | **`-0.16`** | **`0.752`** |
| **`B04`** | **`L12`** | **`+4.50°`** | **`band`** | **`short_opening`** | **`115.90`** | **`0`** | **`0`** | **`37`** | **`none`** | **`+1.99`** | **`0.029`** |

**Aggregate Summary (`overall = conditional post-dispatch`, `n = 4`):**

| Arm | Clean Success (`>=120 mm`, 0 col) | Collisions | Failure Breakdown (`semantic / geom / no_contact / collision / short_opening`) |
|---|---:|---:|---|
| `plain` | **`3 / 4` (75%)** | **`1 / 4`** (`B04`) | `0 / 0 / 0 / 1 / 0` (`3` success, `1` collision) |
| `band` | **`2 / 4` (50%)** | **`0 / 4`** | `0 / 0 / 1 / 0 / 1` (`2` success, `1` `no_contact`, `1` `short_opening`) |

---

## 4. Concrete Failure Analysis & Demo Clip (`B03` & `B04`)

Stage B surfaces three distinct, instructive failure mechanisms — one at the language interface (`L03`) and two at the low-level control layer (`B03 band` and `B04 plain/band`) — with **zero semantic or visual-perception failures** on the 4 bridged open requests:

1. **`B03` (`yaw = -4.50°`, `L08`) — Pre-34 Approach Sensitivity (`band`: `no_contact`, `plain`: `success` with `7.72 N` lateral force)**:
   - Shown directly in the side-by-side demo clip ([`b_demo_B03_plain_vs_band.mp4`](media/b_demo_B03_plain_vs_band.mp4), `169 KB`, `960x360`, `h264/yuv420p`, `20 fps`, `89` frames, exact replay parity `138.0 mm` vs `0.0 mm`) and 4-keyframe strip ([`b_demo_B03_preview.jpg`](media/b_demo_B03_preview.jpg), `206 KB`).
   - **First failure link (pre-34 approach, `t=31–32`)**: `cross06.constrain` is a strict no-op before tick `34` (`r < 34`), so `plain` and `band` ran identical controllers during approach. However, on this `-4.5°` yawed layout the handle lip protrudes only `7.0 mm`, and sub-millimeter RTX RGB stochasticity in `L_under` produced a `0.4 mm` clearance difference at `t=31` (`11.6 mm` in `plain` vs `12.0 mm` in `band`). `plain`'s fingertip caught the outer lip at `t=32` (`door=1.1 mm` at `t=32`, `7.4 mm` at `t=34`) and then wedged the door open to `138.0 mm` with a large **`7.72 N` lateral force** against the `-4.5°` rail. `band`'s fingertip cleared outside the handle at `t=31–33` (`door=0.0 mm` at `t=34`), and once missed, `band`'s post-34 rail-aligned trajectory slid cleanly parallel to the closed pane without ever contacting the handle (`0.00 mm`, `0` collisions). This directly confirms the Stage X / `EXTENSION.md` diagnostic point: **post-34 directional alignment cannot recover a pre-34 approach miss**.
2. **`B04` (`yaw = +4.50°`, `L12`) — Collision Eliminated by `band`, Narrowly Short of `120 mm`**:
   - Under `plain`, the unaligned `+Y` push drove the middle distal link into the `+4.5°` inward-angled glass pane at tick `35` (`first_bad = 35`, `right_middle_distal_link <-> right_door/Collisions/pane/Geom`, `min_pane_clr = -0.16 mm`, `peak_lat_force = 0.752 N`, `max_mm = 116.23 mm`).
   - Under `band`, rail projection + palm-band feedback **completely eliminated the glass collision** (`collision = 0`, `min_pane_clr = +1.99 mm`, `peak_lat_force = 0.029 N`, `first_grip = 37`, 4 ticks earlier than `plain`), but the 89-step rollout ended at `115.90 mm` — `4.1 mm` short of the fixed `120 mm` threshold (`short_opening`).
3. **`B01` & `B02` (`yaw = 0.00°`, `L01` & `L04`) — Clean End-to-End Parity & Margin Gain**:
   - Both `plain` and `band` achieved clean success (`131.14 / 131.73 mm` on `B01`, `124.25 / 124.76 mm` on `B02`), with `band` widening minimum pane clearance on `B01` from `1.44 mm` to `4.90 mm` (`+3.46 mm`).

![Stage B Demo Preview (B03 plain vs band)](media/b_demo_B03_preview.jpg)
