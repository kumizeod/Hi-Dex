# Run 008 — Isaac Sim 5.1 Free-Contact Empty Weighing Boat Verification

This report covers **Isaac Sim 5.1 (`PhysX TGS`, 240 Hz physics, 20 Hz control)** only. MuJoCo 3.3.7 replication results are kept strictly separate in `../mujoco/`.

## Setup & Free-Contact Guarantees

- **Robot & hand**: existing read-only `FR3 v2 + BrainCo Revo 2 right hand` USD/URDF, mapped by explicit joint name to the 13 active DOFs (`fr3v2_joint1..7` + 6 active Revo 2 joints); the 5 passive distal finger joints follow URDF mimic ratios (`active6_to_hand11`) with unified 11-DOF drives (`stiffness=40.0`, `damping=1.2`, `maxForce=2.5 N·m`) and silicone fingertip physics (`static=1.30`, `dynamic=1.10`).
- **Wrist camera**: existing `under-proto01` prototype mount (`config_sha256 = 5cccc20fe0a81aede1ffcbe371d68459cfa0aa41bbff4fa52803e047e1cbdbcc`), `448×448 → 224×224` 2×2 box downsample, identical pose and resolution for training and evaluation.
- **Physical authenticity**: free rigid body resting on a flat tabletop (`TOP = 0.120 m`, `TablePhysMat static=0.95 / dynamic=0.80`), transfer distance `+60 mm` along `+Y` to fixed goal marker. **Zero** attachment, weld, teleport, hidden support, runtime oracle, depth mask, or renderer instance ID.
- **Unmodified Run 008 core**: `fit_logs08.py` (`OPENBLAS_NUM_THREADS=1`), `primitive08.Primitive` (5D blue-tray moments → ridge regression → 42-basis cubic B-spline → 13D absolute joint targets + predicted-proprioception wait gate), and `score08.py`.
- **Two key Isaac-vs-MuJoCo adaptation findings documented transparently**:
  1. **sRGB color calibration for unmodified `primitive08.feature(rgb)`**: the unmodified `weighing_boat_medium.usda` linear diffuse color `(0.18, 0.48, 0.78)` lifts its red channel under Isaac Sim RTX sRGB tone-mapping so `g <= 1.6*r + 8` on most pixels (`mask_frac = 0.00008–0.0117 < 0.018`, rejected as `"tray not visible"`). Binding a cyan visual material (`linear diffuseColor = (0.015, 0.45, 0.80)`, matching MuJoCo's `rgba=".1 .69 .9 1"`) on the stage — without altering collision meshes or mass — raises `mask_frac` to `0.035–0.060` across all widths `[40, 72] mm` with zero finger occlusion.
  2. **Open-hand joint-limit margin**: setting `Q6_OPEN` to `[1.45, 0.05, 0.06, 1.32, 1.35, 1.38]` (`+0.05 rad` interior margin above `0.00 rad` lower limits) prevents cubic B-spline ringing from undershooting `0.00 rad` and tripping `invalid joint proposal`.

---

## Experiment A: Fixed Single-Width (`weighing_boat_medium.usda`, Unmodified Collisions & 10 g Mass)

Protocol matching `bench08.py`: `15` training layouts (`10/15` expert demos passed strict `score08.py` and were fitted via `fit_logs08.py` into a `54,296`-byte local checkpoint, SHA-256 `a829ce161624d4d4...`), evaluated on `3` dev and `12` unseen test layouts across `{learned, mean, script, open}`.
**Unmodified `audit08.py` passed `75/75` traces (`verified traces 75`).**

| Split | Mode | Success | Lift / Carry / Release / Clean | Mean Final Error (mm) | Mean Peak Force (N) | Max Peak Force (N) | Forbidden Ticks | Waits |
|---|---|---:|---|---:|---:|---:|---:|---:|
| `train` | `expert` | 10/15 | 15 / 12 / 10 / 15 | 4.60 | 5.74 | 6.91 | 0 | 0 |
| `dev` | `learned` | 2/3 | 3 / 2 / 2 / 3 | 4.63 | 4.77 | 5.38 | 0 | 0 |
| `dev` | `mean` | 3/3 | 3 / 3 / 3 / 3 | 7.15 | 5.14 | 5.73 | 0 | 0 |
| `dev` | `script` | 2/3 | 3 / 2 / 2 / 3 | 4.60 | 4.80 | 5.42 | 0 | 0 |
| `dev` | `open` | 0/3 | 0 / 0 / 0 / 3 | 58.22 | 0.00 | 0.00 | 0 | 0 |
| **`test`** | **`learned`** | **10/12** | **12 / 11 / 10 / 12** | **4.60** | **4.53** | **4.74** | **0** | **0** |
| `test` | `mean` (no vision) | 8/12 | 12 / 10 / 8 / 12 | 6.81 | 5.94 | 9.56 | 0 | 0 |
| `test` | `script` (fixed hand) | 9/12 | 12 / 12 / 9 / 12 | 4.52 | 4.65 | 6.00 | 0 | 0 |
| `test` | `open` (no grasp) | 0/12 | 0 / 0 / 0 / 12 | 60.49 | 0.00 | 0.00 | 0 | 0 |

Key takeaways (Experiment A):
- Vision conditioning cuts unseen test placement error by **32.5%** (`6.81 → 4.60 mm`), lowers peak contact force (`5.94 → 4.53 N`), and improves pass rate (`8/12 → 10/12`) with **zero forbidden contacts and zero waits**.
- `open` gets `0/12` (`60.49 mm`), confirming genuine free-contact lifting. `script` matches `learned` (`9/12`, `4.52 mm`) on single-width boats because finger closure does not vary across demos — matching `DATA.md`'s prediction.

---

## Experiment B: Disjoint Variable-Width (`width08.py` Protocol on Y-Scaled `weighing_boat_medium.usda`)

Protocol matching `width08.py`: 5 training widths `[40, 48, 57.3, 66, 72] mm × 7` layouts = `35` demos (`31/35` passed `score08.py` and fitted via `fit_logs08.py` into a `54,296`-byte local checkpoint, SHA-256 `56e447f46261b09c...`) → `dev` (`[45, 62] mm × 2 × 3`) → **independent `confirm` (`[42, 51, 60, 68] mm × 4 × 3` = 48 rollouts)** pairing `learned` against `nominal` (fixed `57.3 mm` hand) and `tight` (fixed `40.0 mm` hand) reusing the **exact bit-identical `learned` 7-DOF arm trajectory** (`assert np.array_equal(u_learned[:, :7], u_ctrl[:, :7])`).

- **Audit (`95/95` traces verified)**: every `.npz` matches `score08.score(d)` to `< 1e-6`, every `learned` trajectory reproduces `Primitive(fit.npz)` offline to `atol=1e-10` with exact `waits`, and every paired control uses bit-identical `u[:, :7]`. Note on RTX rendering: unlike MuJoCo's deterministic rasterizer, Isaac Sim RTX produces slight per-reset stochastic pixel variation (`mean L1 ≈ 0.5–1.8 / 255`, max feature delta `<= 1.86 px` on paired control resets that do not read RGB); genuine rendered RGB frames were preserved unaltered rather than overwritten.

### Independent Confirm Summary (4 Unseen Widths × 4 Layouts = 16 Paired Trials)

| Mode | Overall Pass | Lift / Carry / Release / Clean | Mean Final Error (mm) | Mean Peak Force (N) | Max Peak Force (N) | 42 mm | 51 mm | 60 mm | 68 mm |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| **`learned` (vision-conditioned)** | **13/16** | **15 / 14 / 13 / 14** | **8.94** *(4.32 excl. 1 lift timeout)* | **6.42** | **9.35** | **3/4** (3.0mm, 8.5N) | **4/4** (4.3mm, 6.4N) | **3/4** (5.0mm, 6.5N) | **3/4** (23.5mm, 4.3N) |
| `nominal` (fixed 57.3 mm hand) | 10/16 | 11 / 11 / 10 / 16 | 32.17 | 11.04 | 24.04 | **0/4** (96.5mm, 21.0N) | 4/4 (3.0mm, 11.2N) | 3/4 (5.4mm, 6.6N) | 3/4 (23.8mm, 5.4N) |
| `tight` (fixed 40.0 mm hand) | 10/16 | 15 / 11 / 10 / 16 | 9.57 | 6.78 | 8.76 | 3/4 (3.4mm, 7.5N) | 4/4 (4.4mm, 6.5N) | **1/4** (6.0mm, 6.5N) | **2/4** (24.5mm, 6.6N) |

Key takeaways (Experiment B):
- **Learned outperforms BOTH fixed-hand controls** (`13/16` vs `10/16` `nominal` and `10/16` `tight`) with lower mean placement error and lower mean peak contact force.
- **Unseen narrow (`42 mm`)**: `nominal` fails `4/4` (`0/4`, mean error `96.5 mm`), closing around air and knocking the boat away on retreat — replicating the MuJoCo `0/4` failure mode.
- **Unseen wide (`60 mm`, `68 mm`)**: unlike MuJoCo's rigid vertical-wall box where `tight` still passes `16/16` by spiking contact force up to `19.1 N`, in Isaac Sim PhysX with Revo 2's torque-limited (`2.5 N·m`) 11-DOF silicone fingertips and `24°` sloped weighing-boat walls, over-closing the `40 mm` hand on `60–68 mm` boats causes wall roll/tilt during lift and setdown (`tight` drops to `1/4` at `60 mm` and `2/4` at `68 mm`).

---

## Failure Evidence (Frame-by-Frame Telemetry, `±0.5 s`)

Across all `28` unseen `learned` rollouts (`12` single-width + `16` variable-width confirm), **zero episodes incurred an illegal physical collision** (`first_forbidden == ""` on `28/28`). All 5 misses fall into three clean, physically interpretable mechanisms shown in [isaac_summary_and_failures.png](isaac_summary_and_failures.png):

1. **Touchdown corner micro-bounce (`support[land:].all() == False`)** — `single test_learned_08` (final error `4.25 mm`, `0` waits, `0` forbidden) and `test_learned_09` (`4.55 mm`, `0` waits, `0` forbidden): the light `10 g` boat's corner grazes `/World/Table` at `t = 6.00 s` (`bot = +1.07 mm`, `tilt = 3.46°`), briefly loses contact for 2 ticks (`t = 6.05–6.10 s`, `sup = 0`) while descending to `bot = +0.74 mm`, then settles flat (`tilt = 0.00°`, `speed = 0.40 mm/s`). This directly mirrors the Windows MuJoCo `v1` setdown phenomenon.
2. **Transient touchdown tilt (`> 10°`)** — `width confirm_learned_w2_1` (`60 mm`, `off=(+5, -6, +2°)`): lifts cleanly (`48.6 mm`, `4.5 N`, `0` waits, `0` forbidden) and lands with unbroken `support[land:].all() == True` at `5.11 mm`, but initial corner touchdown occurs at `13.54°` (`t = 5.85 s`) before flattening to `1.12°` by `t = 6.15 s`.
3. **Proprioception wait-gate timeout (`waits = 21`, safe halt)** — `width confirm_learned_w0_1` (`42 mm`, `off=(+5, -6, +2°)`, timed out during release at `t = 7.20 s` after placing cleanly at `3.18 mm`) and `confirm_learned_w3_1` (`68 mm`, `off=(+5, -6, +2°)`, timed out during grasp-lift at `t = 3.45 s` before lifting): compliant finger contact lag on the `(5, -6, 2°)` corner layout exceeded `HAND_TOL = 0.055 rad`, causing `Primitive.step` to pause 21 ticks and trigger its designed safety halt (`forbidden` set by policy error, zero physical collision).

---

## Visual Evidence & Files in This Folder

- [isaac_42mm_learned_vs_nominal.mp4](isaac_42mm_learned_vs_nominal.mp4) (`267 KiB`, H.264): autonomous unseen `42 mm` rollout (`learned` PASS `3.07 mm / 8.5 N` vs `nominal` FAIL `98.8 mm`, with live `under-proto01` PiP)
- [isaac_68mm_learned_vs_tight.mp4](isaac_68mm_learned_vs_tight.mp4) (`267 KiB`, H.264): autonomous unseen `68 mm` rollout (`learned` PASS `4.2 N` gentle grasp vs `tight` `40 mm` fixed hand)
- [isaac_42mm_keyframes.png](isaac_42mm_keyframes.png): 4-phase keyframe contact strip from the unseen `42 mm` comparison
- [isaac_summary_and_failures.png](isaac_summary_and_failures.png): pass rates, peak contact forces, single-width comparison, and `±0.5 s` failure telemetry
- [adapter_snippet.py](adapter_snippet.py): sanitized `Primitive(checkpoint)` loading and explicit 13-DOF name-mapping snippet
- [summary.json](summary.json), [single_train.csv](single_train.csv), [single_dev.csv](single_dev.csv), [single_test.csv](single_test.csv), [width_train.csv](width_train.csv), [width_dev.csv](width_dev.csv), [width_confirm.csv](width_confirm.csv): sanitized per-episode logs (no `.npz` weights or raw datasets committed)
