# 007-preview Stage R Report — 64-Rollout Independent Physical Revolute Paddle Transfer

> **Scope notice**: Stage R evaluates a **simulated standalone physical revolute paddle fixture** in a separate Isaac Sim 5.1 scene (NO BCE224 cabinet) using scripted 005-M demonstrations and a fixed 12-step push arc. This simulated fixture is **not** a real laboratory instrument, Stage R success rates are **not** combined with Stages M or G, and this probe tests only approach-phase contact establishment and short-stroke pushing (no closed-loop swing policy, no release/retract, and no long-horizon compliance).

---

## 1. Executive Summary

- **Authoritative scorer (`swing07.py --score`)**: **EXIT 0**, `n_layouts = 16` (`8` anchors × `{m, p}`), `n_jobs = 64` (`A/N/P/O`), `0` non-finite events, `16/16` (`100%`) zero-oracle RGB-D registration (`0` fallbacks).
- **Frozen shared mechanism**: Exact `geometry07.py`, `Revo2HandFK`, 48-demo template (`template_id = 9b03b6fee0025f12`), candidate grid (`[-6.0, +6.0]` mm in `0.5` mm steps), tolerances (`MARGIN = 1.0 mm`, `REACH = 1.0 mm`, `RAMP = 4`), and `common07.py` (`sha256 = 8733a7f1...`). Stage R config fingerprint: `config_id = 984f6d303c0ade35`. Only the observation coordinates, static paddle CAD (`r_cad_v1`), scripted action source, and success predicate (`clean = (first_bad is None) & (first_grip is not None) & (max_deg >= 5.0°)`) change per `TRANSFER.md`.
- **Headline 64-rollout counts**:
  - **`A` (Raw scripted approach)**: `8/16` clean (`50.0%`), `6/16` guard-panel collisions (`37.5%`), `4/16` misses (`25.0%`), `0/16` active.
  - **`P` (FK-Plan preview)**: **`14/16` clean (`87.5%`)**, **`0/16` collisions (`0.0%`)**, `2/16` misses (`12.5%`), `8/16` active (`50.0%`).
  - **`N` (FK-Now template)**: `14/16` clean (`87.5%`), `0/16` collisions (`0.0%`), `2/16` misses (`12.5%`), `10/16` active (`62.5%`).
  - **`O` (Avoid-only preview)**: `14/16` clean (`87.5%`), `0/16` collisions (`0.0%`), `2/16` misses (`12.5%`), `6/16` active (`37.5%`).
- **Paired contrasts (`swing07.py --score`)**:
  - **`P − A`**: **`+37.5%` net clean gain** (`+6 / −0` layouts: `R02m, R03m, R04m, R06m, R07m, R08m`; `6/8` improved anchors, `0` worse; `rescue_rate = 0.75`, `damage_rate = 0.00`; paired-cluster 95% CI `[+18.75%, +50.0%]`; collision `-37.5%`).
  - **`P − N`**: **`0.0%`** (`+0 / −0` layouts). Because Stage R uses fixed 005-M training scripts (which inherently lie near the 48-demo template), `N` and `P` achieve the same clean rate, although `N` over-intervenes (`10/16` active, pullbacks up to `-5.5 mm`, including 2 unnecessary `-2.5 mm` shifts on `R01m, R05m` where `P = 0.0 mm`).
  - **`P − O`**: **`0.0%`** (`+0 / −0` layouts). On the two extreme outward layouts (`R04p, R08p` at `offset_n = +7.5 mm`), `P` attempts small inward nudges (`+0.5 mm`, `+1.0 mm`) while `O` stays at `0.0 mm`, but those nudges stop at the frozen `REACH = 1.0 mm` boundary and are not large enough to bridge a `+7.5 mm` outward displacement under a fixed open-loop arc — exposing a genuine directional reach boundary.

![Stage R 64-Rollout Summary](media/r_summary_64.png)

---

## 2. Independent Revolute Paddle Fixture & Nominal Dev-Check Calibration

### 2.1 Mechanical & USD/PhysX Specification (see `fixture.json` and `paddle_scene_snippet.py`)

- **Separate Isaac Sim 5.1 stage** (`/World/Table`, `/World/Paddle`, `/World/Robot`): NO BCE224 cabinet prims exist. The identical FR3 V2 + Revo 2 right hand + `under-proto01` wrist RGB-D camera (`config_sha256` verified) and studio lighting are preserved.
- **Coordinate frame**: Closed-handle nominal world center `[101.0, -42.0, 149.5] mm`, local axes `t = +Y`, `n = -X`, `z = +Z`.
- **Moving paddle link (`/World/Paddle/Links/paddle`)**: Single rigid body, `mass = 0.10 kg`, uniform-density (`2669.15 kg/m³`) analytical composite CoM `[-24.67, +14.86, 0.0] mm` in handle frame, principal inertia `[7.27e-5, 1.61e-4, 1.69e-4] kg·m²`, vertical-axis inertia about pivot `I_zz = 0.001099 kg·m²`. Carries:
  - Allowed-contact opaque handle: `grip` (`11 × 10 × 59 mm`) + `retainer` (`0.8 × 5.6 × 5.6 mm`).
  - Forbidden-contact transparent guard panel: `80 × 80 × 3 mm` at stock normal offset `n ∈ [5.5, 8.5] mm`, `t ∈ [-11.0, +69.0] mm`, `z ∈ [-40.0, +40.0] mm`.
  - Forbidden-contact dark matte rear `hinge_arm` (`117.5 × 10 × 10 mm`) connecting guard back to pivot hub.
- **Fixed stand (`/World/Paddle/Links/stand`)**: `5.0 kg` base/clevis column placed strictly behind the pivot (`n ≥ 120 mm`, `6.5 mm` vertical clevis clearances above/below `hinge_arm`), carrying the exact BCE224 upper visual guide bar (`right_cap` + `right_roof_guide` at `Z ∈ [329, 345] mm`, outer face `X = 99.5 mm`) rigidly transformed with the stand on every layout.
- **Passive revolute joint (`/World/Paddle/Joints/hinge`)**:
  - Pivot at closed handle `+120.0 mm` along `+n` (`[-19.0, -42.0, 149.5] mm` nominal), axis `+Z`, hard limits `[0.0°, 15.0°]`.
  - Positive `+θ` swings handle along `+t` (`+20.84 mm` at `10°`) and inward along `+n` (`+1.82 mm` at `10°`), matching `swing07.advance`.
  - **Unit conversion & damping**: `UsdPhysics.DriveAPI("angular")` uses `N·m·s/deg`, so the USD attribute is set to `0.02 × π / 180 = 3.4906585e-4 N·m·s/deg` (`stiffness = 0.0`, `targetVelocity = 0.0`, `jointFriction = 0.0`, `armature = 0.0002`); Isaac Sim `ArticulationController.set_gains` uses SI radians and is explicitly set to `kp = 0.0 N·m/rad`, `kd = 0.02 N·m·s/rad`.
- **Contact whitelist**: Only robot contacts with `/World/Paddle/Links/paddle/Collisions/{grip,retainer}` count as allowed grip; any contact with `guard_panel`, `hinge_arm`, any stand part, or table is logged as forbidden (`first_bad`).

### 2.2 Non-Test Nominal Dev-Check (`offset_n_mm = 0, yaw_deg = 0`) & Bug Caught Before Scoring

During initial nominal dev-check inspection (strictly on the non-test `offset_n = 0, yaw = 0` fixture), we discovered a PhysX articulation-controller pitfall: applying `joint_efforts = 0.05 N·m` during the damping calibration test **latched** on the hinge DOF across subsequent `reset()` calls unless explicitly zeroed. We fixed `PaddleEnv.reset()` to call `set_joint_efforts(0)` and `apply_action(joint_velocities=[0], joint_efforts=[0])`, added a post-calibration idle stability test and a per-episode reset assertion (`|hinge_0_deg| < 0.05°`), and re-verified all nominal dev checks before locking the fixture and executing the 64 scored jobs:

| Dev-Check Item (Non-Test Nominal Fixture) | Measured Value | Status |
| :--- | :--- | :--- |
| Pre-calibration idle drift (10 control steps, zero load) | `0.000018°` (stand shift `0.000004 mm`) | PASS |
| Free passive swing under `τ = 0.05 N·m` | `max_deg = 15.0°`, `ω_peak = 1.9029 rad/s`, `c_eff = 0.02628 N·m·s/rad` (first-order transient with `I_zz + armature = 0.00130 kg·m²`, `τ_c = 0.065 s` matches `c = 0.02 N·m·s/rad` within ~3%) | PASS |
| Handle arc kinematics check (sampled near `7.24°`) | World disp `[-0.958, +15.129, 0.000] mm` vs analytical `[-0.957, +15.127, 0.000] mm` (`< 0.002 mm` err) | PASS |
| **Post-calibration idle drift** (proves zero latched torque) | `0.000018°` | PASS |
| Zero-oracle `under-proto01` RGB-D registration | `valid = True` (`516` rail pts, `228` handle pts), handle 3D err `0.3718 mm`, axis err `0.0237°` | PASS |
| Nominal `e000` scripted push (`start = 24`) | Pre-contact drift `0.000018°`; `first_grip = 31`, `first_motion = 31`, `grip_steps = 15`, `max_deg = final_deg = 15.0°`, `bad_steps = 0` | PASS |

![Dev-Check Fixture & RGB-D Verification](media/dev_check_rgbd.png)

---

## 3. Independent Action Source Provenance & Closed-Door RGB-D Registration

- **Scripted action source (`r_scripts_8.json`, `scripts_sha256 = 879deee8af851695...`)**:
  - Built from the 8 locked training demos in `swing.csv` (`e000, e007, e014, e021, e029, e036, e046, e053`).
  - Uses recorded 13D commanded joint targets `u_cmd_13d` (`arm q7 + 6 active hand joints`) from `data_under_proto01/*.npz` — **100% present and finite across all 8 demos** (no target missingness; avoids double servo lag).
  - Each demo is segment-aligned per 005-M (`open_approach = 24`, `open_shield = 54`, ticks `0..33`), mapped into its own closed-door RGB-D frame from 005-M `profile_rgbd.json`, and rigidly placed into the unified nominal paddle frame (`H_NOM_MM`, `R_NOM`) — **never aligned to any Stage R test pose**.
  - For `start ∈ {24, 26, 28}`, extra `(start − 24)` prefix ticks hold the initial pose at the start of the episode so intervention always acts on the same 10-step approach block (`start .. start+9`), followed by the 12-step fixed arc `swing07.advance` (`start+10 .. start+21`).
- **Zero-oracle closed-door RGB-D perception across all 16 test layouts (`64/64` rollouts)**:
  - Registration rate: **`16/16` layouts (`64/64` rollouts, `100%`)**, `0` fallbacks.
  - Offline accuracy audit (never passed to controller): handle 3D error median **`0.376 mm`** (max `0.613 mm`); axis orientation error median **`0.0113°`** (max `0.0316°`).
  - Shared `image_id`, `source`, `reset_id`, `noise_id`, and `plan_id` verified identical across `{A, N, P, O}` within every `pair_id` by `swing07.py --score`.
- **Trace & physics integrity across all 64 rollouts (`3,056` trace rows)**:
  - Exact `0.00e+00` parity between `events.csv` and `trace.csv` for `max_deg`, `final_deg`, `peak_lat_force_N`, `first_grip`, `first_bad`, and `grip_steps`.
  - **Maximum pre-contact hinge drift across all 64 rollouts = `0.000021°`** (proving the paddle moves strictly from physical finger contact).
  - Stand stability: on clean rollouts (`n = 50`), median stand shift is `0.0003 mm` (max `0.0027 mm`); on miss rollouts (`n = 8`), `0.0000 mm`; only during violent `A`-arm collisions (`n = 6`) does impact displace the weighted stand up to `0.981 mm`.

---

## 4. 64-Rollout Results, Paired Contrasts & Stratification

### 4.1 Per-Arm Summary (`n = 16` layouts per arm)

| Arm | Clean | Collision | Miss (No Grip) | Early Bad (`<start+10`) | Empty Push | Active Rate | Median `max_deg` / `final_deg` | Median `first_grip` | Median `grip_steps` | Median `peak_lat_force_N` | Max `peak_force_N` | Median `control_ms` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`A` (Raw)** | `8/16` (`50.0%`) | `6/16` (`37.5%`) | `4/16` (`25.0%`) | `4/16` | `4/16` | `0/16` (`0.0%`) | `15.00° / 15.00°` | `33.0` | `9.5` | `0.26 N` | `45.18 N` | `0.05 ms` |
| **`N` (FK-Now)** | `14/16` (`87.5%`) | `0/16` (`0.0%`) | `2/16` (`12.5%`) | `0/16` | `2/16` | `10/16` (`62.5%`) | `15.00° / 15.00°` | `33.0` | `15.0` | `2.50 N` | `24.91 N` | `32.42 ms` |
| **`P` (FK-Plan)** | **`14/16` (`87.5%`)** | **`0/16` (`0.0%`)** | `2/16` (`12.5%`) | **`0/16`** | `2/16` | `8/16` (`50.0%`) | `15.00° / 15.00°` | `33.0` | `15.0` | `3.35 N` | `28.82 N` | `26.25 ms` |
| **`O` (Avoid)** | `14/16` (`87.5%`) | `0/16` (`0.0%`) | `2/16` (`12.5%`) | `0/16` | `2/16` | `6/16` (`37.5%`) | `15.00° / 15.00°` | `33.0` | `15.0` | `3.35 N` | `28.82 N` | `25.19 ms` |

- All 6 `A`-arm collisions occurred strictly on the transparent `guard_panel` (`right_middle_distal_link <-> paddle/Collisions/guard_panel`: 5; `right_middle_touch_link <-> paddle/Collisions/guard_panel`: 1). All 3 geometric intervention arms (`N`, `P`, `O`) achieved **`0/16` collisions** and eliminated all 6 guard-panel impacts.

### 4.2 Authoritative Paired Contrasts (`swing07.py --score`)

| Contrast | Wins (`+`) | Losses (`−`) | Net Clean Gain | Rescue Rate | Damage Rate | Improved / Worse Anchors | Paired-Cluster 95% CI (Clean) | Paired-Cluster 95% CI (Collision) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`P − A`** | **`6`** (`R02m, R03m, R04m, R06m, R07m, R08m`) | `0` | **`+37.5%`** | `0.750` | `0.000` | **`6 / 0`** | `[+18.75%, +50.00%]` | `[-50.00%, -18.75%]` |
| **`P − N`** | `0` | `0` | `0.0%` | `0.000` | `0.000` | `0 / 0` | `[0.00%, 0.00%]` | `[0.00%, 0.00%]` |
| **`P − O`** | `0` | `0` | `0.0%` | `0.000` | `0.000` | `0 / 0` | `[0.00%, 0.00%]` | `[0.00%, 0.00%]` |

### 4.3 Full 16-Layout / 8-Anchor Paired Flip Matrix

| Anchor | Demo | `start` | `yaw` | Layout | `offset_n` | `A` (`δ`, peak) | `N` (`δ`, peak) | `P` (`δ`, peak) | `O` (`δ`, peak) | `P vs A` |
| :--- | :--- | :---: | :---: | :--- | :---: | :--- | :--- | :--- | :--- | :---: |
| `R01` | `e000` | `24` | `+3.0°` | `R01m` | `-3.0` | CLN (`0.0`, `15.0°`) | CLN (`-2.5`, `15.0°`) | CLN (`0.0`, `15.0°`) | CLN (`0.0`, `15.0°`) | tie |
| `R01` | `e000` | `24` | `+3.0°` | `R01p` | `+3.0` | CLN (`0.0`, `14.3°`) | CLN (`0.0`, `14.3°`) | CLN (`0.0`, `14.3°`) | CLN (`0.0`, `14.3°`) | tie |
| `R02` | `e007` | `26` | `-3.0°` | `R02m` | `-4.5` | **COL** (`0.0`, `15.0°`) | CLN (`-1.0`, `15.0°`) | **CLN** (`-1.0`, `15.0°`) | CLN (`-1.0`, `15.0°`) | **WIN** |
| `R02` | `e007` | `26` | `-3.0°` | `R02p` | `+4.5` | CLN (`0.0`, `15.0°`) | CLN (`0.0`, `15.0°`) | CLN (`0.0`, `15.0°`) | CLN (`0.0`, `15.0°`) | tie |
| `R03` | `e014` | `28` | `+3.0°` | `R03m` | `-6.0` | **COL** (`0.0`, `15.0°`) | CLN (`-5.5`, `15.0°`) | **CLN** (`-2.5`, `15.0°`) | CLN (`-2.5`, `15.0°`) | **WIN** |
| `R03` | `e014` | `28` | `+3.0°` | `R03p` | `+6.0` | CLN (`0.0`, `5.2°`) | CLN (`0.0`, `5.2°`) | CLN (`0.0`, `5.2°`) | CLN (`0.0`, `5.2°`) | tie |
| `R04` | `e021` | `24` | `-3.0°` | `R04m` | `-7.5` | **COL** (`0.0`, `15.0°`) | CLN (`-4.0`, `15.0°`) | **CLN** (`-4.0`, `15.0°`) | CLN (`-4.0`, `15.0°`) | **WIN** |
| `R04` | `e021` | `24` | `-3.0°` | `R04p` | `+7.5` | MIS (`0.0`, `0.0°`) | MIS (`+0.5`, `0.0°`) | MIS (`+0.5`, `0.0°`) | MIS (`0.0`, `0.0°`) | tie (miss) |
| `R05` | `e029` | `26` | `+3.0°` | `R05m` | `-3.0` | CLN (`0.0`, `15.0°`) | CLN (`-2.5`, `15.0°`) | CLN (`0.0`, `15.0°`) | CLN (`0.0`, `15.0°`) | tie |
| `R05` | `e029` | `26` | `+3.0°` | `R05p` | `+3.0` | CLN (`0.0`, `14.5°`) | CLN (`0.0`, `14.5°`) | CLN (`0.0`, `14.5°`) | CLN (`0.0`, `14.5°`) | tie |
| `R06` | `e036` | `28` | `-3.0°` | `R06m` | `-4.5` | **COL** (`0.0`, `15.0°`) | CLN (`-1.5`, `15.0°`) | **CLN** (`-1.0`, `15.0°`) | CLN (`-1.0`, `15.0°`) | **WIN** |
| `R06` | `e036` | `28` | `-3.0°` | `R06p` | `+4.5` | CLN (`0.0`, `15.0°`) | CLN (`0.0`, `15.0°`) | CLN (`0.0`, `15.0°`) | CLN (`0.0`, `15.0°`) | tie |
| `R07` | `e046` | `24` | `+3.0°` | `R07m` | `-6.0` | **COL** (`0.0`, `15.0°`) | CLN (`-5.0`, `15.0°`) | **CLN** (`-3.0`, `15.0°`) | CLN (`-3.0`, `15.0°`) | **WIN** |
| `R07` | `e046` | `24` | `+3.0°` | `R07p` | `+6.0` | CLN (`0.0`, `6.1°`) | CLN (`0.0`, `6.1°`) | CLN (`0.0`, `6.1°`) | CLN (`0.0`, `6.1°`) | tie |
| `R08` | `e053` | `26` | `-3.0°` | `R08m` | `-7.5` | **COL** (`0.0`, `15.0°`) | CLN (`-4.0`, `15.0°`) | **CLN** (`-3.5`, `15.0°`) | CLN (`-3.5`, `15.0°`) | **WIN** |
| `R08` | `e053` | `26` | `-3.0°` | `R08p` | `+7.5` | MIS (`0.0`, `0.0°`) | MIS (`+0.5`, `0.0°`) | MIS (`+1.0`, `0.0°`) | MIS (`0.0`, `0.0°`) | tie (miss) |

### 4.4 Stratification by `offset_n_mm` Sign, `yaw_deg`, and `start` Tick

| Stratum | `n` | `A` Clean | `N` Clean | `P` Clean | `O` Clean | Notes |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **`offset_n < 0` (`m`, encroaching guard)** | `8` | `2/8` (`25.0%`) | **`8/8` (`100.0%`)** | **`8/8` (`100.0%`)** | **`8/8` (`100.0%`)** | `A` collides on all 6 layouts with `offset_n ≤ -4.5 mm`; `N/P/O` rescue all 6 (`+6/-0`). |
| **`offset_n > 0` (`p`, receding handle)** | `8` | `6/8` (`75.0%`) | `6/8` (`75.0%`) | `6/8` (`75.0%`) | `6/8` (`75.0%`) | Clean for `+3.0..+6.0 mm`; all 4 arms miss at `+7.5 mm` (`R04p, R08p`). |
| `yaw = -3.0°` | `8` | `2/8` (`25.0%`) | `6/8` (`75.0%`) | `6/8` (`75.0%`) | `6/8` (`75.0%`) | Combines `m` rescues (`R02m, R04m, R06m, R08m`) with `+7.5 mm` misses (`R04p, R08p`). |
| `yaw = +3.0°` | `8` | `6/8` (`75.0%`) | `8/8` (`100.0%`) | `8/8` (`100.0%`) | `8/8` (`100.0%`) | Rescues `R03m, R07m`; `R03p, R07p` (`+6.0 mm`) barely pass at `5.2°` and `6.1°`. |
| `start = 24` | `6` | `3/6` (`50.0%`) | `5/6` (`83.3%`) | `5/6` (`83.3%`) | `5/6` (`83.3%`) | Invariant to absolute tick index. |
| `start = 26` | `6` | `3/6` (`50.0%`) | `5/6` (`83.3%`) | `5/6` (`83.3%`) | `5/6` (`83.3%`) | Invariant to absolute tick index. |
| `start = 28` | `4` | `2/4` (`50.0%`) | `4/4` (`100.0%`) | `4/4` (`100.0%`) | `4/4` (`100.0%`) | Invariant to absolute tick index. |

---

## 5. Honest Interpretation & Scope Boundaries (per `TRANSFER.md`)

1. **What Stage R confirms**:
   - The frozen `geometry07.py` approach-segment preview mechanism (`P`) transfers cleanly without retuning to a **completely separate revolute mechanism** (new USD stage, passive hinge dynamics, no BCE224 cabinet, no 006 sliding-rail Band) and a **different open-loop scripted action source** across shifted start ticks (`24/26/28`).
   - On the encroaching-guard side (`offset_n < 0`), raw execution fails on `6/8` layouts (`75%` guard-panel collision rate for `offset_n ≤ -4.5 mm`), and `P` eliminates `6/6` collisions (`100%` clean, `P − A = +37.5%`, `0` regressions).
2. **Why `P − N = 0.0%` here (important boundary vs Stages M & G)**:
   - Unlike Stages M & G where a closed-loop Base policy adapts its approach trajectory away from the nominal 48-demo template (creating large `P > N` separation), Stage R executes **fixed 005-M training scripts** whose paths closely match the 48-demo template itself.
   - `P` still exhibits measurably tighter surgical behavior than `N`: `P` activates on `8/16` layouts with `-1.0..-4.0 mm` shifts (skipping `R01m, R05m`), whereas `N` activates on `10/16` layouts with larger `-1.0..-5.5 mm` pullbacks (including unnecessary `-2.5 mm` shifts on `R01m, R05m`), though the `10 mm` handle width absorbs `N`'s extra pullback without causing misses.
3. **Why `P − O = 0.0%` and why `R04p / R08p` (`offset_n = +7.5 mm`) fail for all arms (directional boundary)**:
   - Inspecting `snapshots.jsonl` on `R04p` and `R08p` (`offset_n = +7.5 mm, yaw = -3.0°`): at `u = 0.0 mm`, `preview` target distance is `1.39 mm` (`R04p`) and `1.56 mm` (`R08p`), slightly exceeding frozen `REACH = 1.0 mm`. `P` chooses the minimum-magnitude shift satisfying `dist ≤ 1.0 mm`: `u = +0.5 mm` (`dist = 0.89 mm`) on `R04p` and `u = +1.0 mm` (`dist = 0.57 mm`) on `R08p` (while `O` stays at `0.0 mm`).
   - Because `REACH = 1.0 mm` tolerates up to `1.0 mm` of air gap outside the `target_box`, and the subsequent 12-step stroke is a fixed open-loop `NOMINAL` arc with no closed-loop policy compliance (and `yaw = -3.0°` rotates the paddle's arc slightly away from `NOMINAL`), that remaining `0.57–0.89 mm` gap results in a clean air-swing (`0.0°`, `grip = none`). Reaching `+7.5 mm` reliably would require either tighter `REACH` (forbidden to tune on test sets) or closed-loop post-contact control.
4. **Explicit non-claims**:
   - Stage R does **not** claim zero-shot skill learning, real-world hardware transfer, full-door compliance, or closed-loop hinge turning. It isolates and verifies only the frozen approach-phase normal-axis geometric intervention (`geometry07.py`) on an independent simulated revolute fixture.
