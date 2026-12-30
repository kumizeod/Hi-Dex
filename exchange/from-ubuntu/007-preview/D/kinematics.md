# 007-preview Stage D: Kinematics, Surface Registration & Pre-Step Timing Audit

All measurements were collected in live Isaac Sim 5.1 (20 Hz control / 240 Hz physics, FR3 V2 + Revo2 right hand, BCE224-1CCN balance) strictly on the old 005-M 12 dev layouts (`M01..M04`, seeds `99401..99404`). No 007 test layout was touched.

---

## 1. Hand URDF, Joint Ordering, and Same-Pose FK Parity

- **URDF & meshes**: `fr3v2_revo2_right.urdf` (SHA-256 `cc3dcc61c64d5b62...`), 17 collision-bearing links below `right_hand_base_link`, binary `.STL` collision meshes (70,104 unique vertices total), sampled via `fk07.Subtree.load_samples(PAD_LINKS, limit=32)` -> **544** collision points (`17 × 32`), including **128** pad points on `right_index_distal_link`, `right_index_touch_link`, `right_middle_distal_link`, `right_middle_touch_link` (point radius = `0.0 mm`).
- **Wrist-to-hand extrinsic**: `kin.wrist_pose(q[:7])` maps directly to `right_hand_base_link` (`revo2_mount` has `xyz="0 0 0"`, `rpy="0 0 0"`, exact identity `I_4`).
- **Explicit joint-name mapping**: `fk07.Subtree.active` BFS order places `right_thumb_proximal_joint` at index `5`, whereas the controller `q6` places it at index `1`. `Revo2HandFK.build_joint_dict` maps every active joint explicitly by `ACTIVE_HAND_JOINT_NAMES` and every passive distal joint by `DISTAL_HAND_JOINT_NAMES` (mimic multipliers: `1.0` thumb, `1.155` index/middle/ring/pinky).
- **Live 9-pose parity test** (`3` non-identity wrist orientations `nominal_push2`, `rot_pitch_roll`, `rot_yaw_twist` × `3` hand shapes `open`, `push2`, `curled`):

| Metric (9 poses × 17 links) | Min | Median | p95 | Max | Spec Gate |
|---|---:|---:|---:|---:|---|
| Wrist `right_hand_base_link` pos err (mm) | `0.000220` | `0.000402` | `0.000573` | **`0.000611`** | `<= 0.05 mm` (**PASS**) |
| Wrist `right_hand_base_link` rot err (deg) | `0.000013` | `0.000025` | `0.000040` | **`0.000041`** | — |
| All 17 link origins pos err (mm, measured `q11`) | `0.000220` | `0.000421` | `0.000661` | **`0.000680`** | — |
| All 17 link origins rot err (deg, measured `q11`) | `0.000005` | `0.000030` | `0.000046` | **`0.000057`** | — |
| All 544 sample pts vs USD (measured `q11`, mm) | `0.000216` | `0.000422` | `0.000661` | **`0.000683`** | — |
| All 544 sample pts vs USD (static mimic, mm) | `0.000110` | `0.000661` | `0.020399` | **`0.249838`** | — |

Per-link maximum position error across all 9 poses stayed between `0.000611 mm` (`right_hand_base_link`) and `0.000680 mm` (`right_index_touch_link`).

---

## 2. Static CAD vs Live USD Surface Registration (`0° / -4.5° / +4.5°`)

All 10 forbidden boxes (`right_pane`, `front_glass`, `front_sill`, `right_sill`, `right_lower_lip`, `right_cap`, `right_roof_guide`, `right_post`, `chamber_floor`, `top_door_pane`) come directly from exact `UsdGeom.Cube` collision primitives of `bce224-1ccn/asset.usda` expressed in closed-handle `[t, n, z]` coordinates (`origin = [101.0, -42.0, 149.5] mm`, `t = +Y`, `n = -X`, `z = +Z`).

| Balance Yaw | Truth-Pose CAD Box Corner Max Err (mm) | RGB-D Handle 3D Err (mm) | RGB-D Axis Err (deg) | RGB-D CAD Box Corner Med (mm) | RGB-D CAD Box Corner Max (mm) |
|---:|---:|---:|---:|---:|---:|
| `0.0°` | `0.00255` | `0.5554` | `0.00294°` | `0.5556` | `0.5624` |
| `-4.5°` | `0.00953` | `0.3306` | `0.00658°` | `0.3302` | `0.3362` |
| `+4.5°` | `0.00048` | `1.0914` | `0.03603°` | `1.0905` | `1.0981` |
| **Combined** | **med `0.00022`, p95 `0.00255`, max `0.00953`** | — | — | **med `0.5556`** | **p95 `1.0971`, max `1.0981`** |

- Static CAD matches the live USD boxes to `< 0.01 mm` under the true handle pose; online RGB-D registration error is dominated by the closed-door handle localization error (`0.33–1.09 mm`), while axis orientation error is `< 0.04°`.
- Per `IO.md`, because RGB-D registration error reaches `~1.09 mm` at `+4.5°` (comparable to `MARGIN = 1.0 mm`), we retain the locked protocol parameters (`MARGIN = 1.0 mm`, `REACH = 1.0 mm`) without tuning and explicitly note this registration noise floor as a known limitation.

---

## 3. Mimic vs Independent Passive Distal Joints, Surface Sampling Blind-Spot, and Plan-vs-Executed Tracking

Measured across all 12 dev `A1` rollouts (`12 × 10 = 120` frames in `t = 24..33` and `12 × 54 = 648` frames in `t = 24..77`):

| Error Component (12 dev `A1` rollouts) | Min | Median | p95 | Max | Source / Physical Cause |
|---|---:|---:|---:|---:|---|
| Same-pose FK implementation error (`q11`) | `0.0002` | `0.0004` | `0.0007` | **`0.0007` mm** | Float32 USD / URDF transform roundoff |
| Mimic vs passive distal angle (`t=24..33`, rad) | `0.0000` | `0.0002` | `0.0006` | **`0.0165` rad** | Contact compliance on passive distal links |
| Mimic vs passive distal angle (`t=24..77`, rad) | `0.0000` | `0.0002` | `0.0173` | **`0.1053` rad** | Stronger distal bending during active door push |
| Mimic vs passive 544-pt cloud (`t=24..33`, mm) | `0.0000` | `0.0004` | `0.0091` | **`0.6980` mm** | Mostly near zero; max `0.70 mm` on tip contact |
| 32-pt vs 70,104-vertex STL `c` underestimation (`t=24..33`) | `0.0973` | **`0.4090`** | **`0.5770`** | **`0.5826` mm** | Finite 32-pt surface sampling proxy |
| 32-pt vs 70,104-vertex STL `g` underestimation (`t=24..33`) | `0.0254` | **`0.2671`** | **`0.6016`** | **`1.1095` mm** | Finite 32-pt pad sampling proxy |
| `plan_world` vs actual executed wrist pos (`t=24..33`) | `2.6557` | **`3.7285`** | **`4.2539`** | **`4.9148` mm** | Arm PD servo lag (`q_meas` trails `q_cmd`) |
| `plan_world` vs actual executed wrist rot (`t=24..33`) | `0.393°` | **`0.456°`** | **`0.504°`** | **`0.523°`** | Arm PD servo lag |
| `plan_world` vs actual executed 544-pt cloud (`t=24..33`) | `2.5966` | **`3.7945`** | **`4.4218`** | **`5.1710` mm** | Dominated by `~3.7 mm` arm servo lag (not FK) |

**Decomposition takeaway**:
1. Same-pose FK error is negligible (`<= 0.0007 mm`).
2. `now_world` at `r = 24` uses all 11 independently measured hand joints (`bce.robot.get_joint_positions()[bce.hand11_idx]`). Both `plan_world` (policy outputs 6 active joints) and the 48-demo `N` template (`.npz` stores 13D active `q_meas`) use URDF mimic multipliers; during `t = 24..33` the mimic cloud error has `p95 = 0.009 mm` (`max = 0.698 mm`).
3. The 32-pt/link farthest-point proxy underestimates full-STL forbidden clearance `c` by at most `0.583 mm` (`med 0.409 mm`) and target gap `g` by at most `1.110 mm` (`med 0.267 mm`, `p95 0.602 mm`).
4. Total `plan_world` vs executed cloud tracking error (`med 3.79 mm`, `max 5.17 mm`) is **>95% arm PD servo lag** (`wrist pos lag med 3.73 mm`), not FK error or hand mimic error.

---

## 4. Pre-Step `t = 24` Contract, Origin Separation, and Slots `0 / 6 / 9`

Verified across all 12 dev `A1` rollouts:
- **Pre-step `t = 24` == post-step `t = 23`**: `||origin[24] - palm[23]||` = **`0.000000 mm`** (min/med/p95/max = `0.000000 mm` across all 12/12 layouts).
- **Command origin vs measured palm separation (`p_replan_m = FK(q_cmd[:7])` vs `origin = FK(q_meas[:7])`)**:
  `||p_replan_m - origin||` at `r = 24` is `min = 2.662 mm`, `med = 2.999 mm`, `p95 = 8.425 mm`, `max = 8.508 mm` (`mean = 4.119 mm`). Both are strictly separated everywhere in `common07.py` (`p_rep, R_rep` decodes `Base_under` chunks; `origin_cur_mm` is the measured pre-action FK palm).
- **Slots `0 / 6 / 9` exact verification** (checked on `M01b0`):
  - Slot `0` -> tick `24`, `||pos10[0] - trace.base[24]|| = 0.000000 mm`, `q6` within limits (`True`).
  - Slot `6` -> tick `30`, `||pos10[6] - trace.base[30]|| = 0.000000 mm`, `q6` within limits (`True`).
  - Slot `9` -> tick `33`, `||pos10[9] - trace.base[33]|| = 0.000000 mm`, `q6` within limits (`True`).
- **48-demo `N` template sanity check**: `nominal_delta` (`[10, 544, 3]`, `template_id = 9b03b6fee0025f12`) constructed strictly from the 48 `005-M` `valid_train_ids` with SLERP wrist rotation interpolation reproduces `med(palm_n[23]) = -147.992144 mm` (vs `D_NOW = -147.992155 mm`) and `med(palm_n[30]) = -143.308203 mm` (vs `D_PLAN = -143.308209 mm`).
