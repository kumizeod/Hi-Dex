# 007-preview Stage D Report — Contract Lock, Kinematics, `guard2`, and Dev Validation

Stage D locks the shared runner (`common07.py`, SHA-256 `8733a7f16389...`), static CAD (`D/cad.json`), 48-demo `N` template (`template_id = 9b03b6fee0025f12`), and prefix execution protocol (`config_id = 9deb844c9bb11df5`) before launching Stages M and G. All live Isaac Sim 5.1 experiments in Stage D used **only** the old 005-M 12 dev layouts (`M01..M04`, seeds `99401..99404`).

---

## 1. Frozen Static CAD (`D/cad.json`) and Training Template (`N`)

- **Local `[t, n, z]` frame**: closed-handle origin `[101.0, -42.0, 149.5] mm` in Balance frame (`t = +Y`, `n = -X` inward toward glass, `z = +Z`).
- **Forbidden boxes (10 exact `UsdGeom.Cube` colliders)**: `right_pane` (`stock`: `n in [5.5, 8.5]`, `guard2`: `n in [3.5, 8.5]`), `front_glass` (`t in [-12.5, -9.5], n in [9.0, 193.0]`), `front_sill`, `right_sill`, `right_lower_lip`, `right_cap`, `right_roof_guide`, `right_post`, `chamber_floor`, `top_door_pane`.
- **Target box**: handle body (`t in [-5, +5]`) expanded `12.0 mm` along `-t` approach side only (`t in [-17.0, +5.0]`, `n in [-5.5, +5.5]`, `z in [-29.5, +29.5]`, `[-6.0, 0.0, 0.0, 11.0, 5.5, 29.5]`). Across all 48 `005-M` training demos (`t = 23..33`), `stock` clearance is `min +5.29 / med +5.54 mm` and target gap is `max -5.23 mm` (`0/48 > 1.0 mm`).
- **N template**: `[10, 544, 3]` median local displacement from the 48 `005-M` `valid_train_ids` (piecewise-linear wrist position + `q6` and SLERP wrist rotation, URDF mimic for passive distal joints since `.npz` stores 13D active `q_meas`). Reproduces `D_NOW = -147.9921 mm` and `D_PLAN = -143.3082 mm` to `0.00001 mm`.

![CAD boxes and 544-pt Revo2 FK registration](media/d_cad_fk_verification.png)

---

## 2. Kinematics, Surface Registration, and Full-Vertex Blind-Spot Summary

Full breakdown in [kinematics.md](kinematics.md):
- **Same-pose live FK parity** (9 poses × 17 links): wrist max **`0.000611 mm` / `0.00004°`** (`<= 0.05 mm` gate), 17-link max **`0.000680 mm`**, 544-pt (`q11`) max **`0.000683 mm`**.
- **CAD box registration** (`0° / -4.5° / +4.5°`): truth-pose corner max **`0.0095 mm`**; online RGB-D corner med **`0.556 mm`**, max **`1.098 mm`** (`axis_err <= 0.036°`).
- **Full-STL blind-spot** (`120` dev frames, `70,104` vs `544` vertices): `c` underestimation med `0.409 mm` / max **`0.583 mm`**; `g` underestimation med `0.267 mm` / max **`1.110 mm`**.
- **Plan vs executed tracking (`t=24..33`)**: cloud med `3.79 mm` / max `5.17 mm`, explained by arm PD servo lag (`wrist pos med 3.73 mm`); mimic vs passive distal cloud error is `p95 = 0.009 mm` (`max 0.698 mm`).
- **Pre-step `t = 24` contract**: `||origin[24] - palm[23]|| = 0.000000 mm`; `||p_replan_m - origin||` spans `2.66–8.51 mm` (strictly separated); slots `0/6/9` match ticks `24/30/33` to `0.000000 mm`.

---

## 3. A/A Repeatability, RTX Jitter Root Cause, and Locked Prefix Protocol

| Protocol Tested (12 dev layouts) | Pre-24 Palm Drift (med / p95 / max) | `r=24` Plan Diff (med / p95 / max) | Door Max Diff (med / max) | Clean Label Flips |
|---|---:|---:|---:|---:|
| **Independent Live (`A1` vs `A2`)** | `0.450 / 1.598 / 2.352 mm` | live (`diverge tick 0–2`) | `0.249 / 3.201 mm` | **`0/12`** |
| **Shared Prefix Replay (`N, P` vs `A1`, `24` runs)** | **`0.000000 / 0.000000 / 0.000000 mm`** | **`0.266 / 0.424 / 0.573 mm`** | — | — |

**Root-cause probe at `r = 24` after identical prefix replay**:
- `dq = 0.00e+00 rad`, `dh11 = 0.00e+00 rad`, `under_depth` diff = **`0.000000 mm` (`0/50,176` pixels)** (PhysX and depth buffer are 100% deterministic!).
- `under_rgb` differs across resets (`rgb_max = 105`, `31,880` pixels) due to Isaac Sim's RTX RayTracedLighting temporal/denoiser sampling noise, which enters `L_under`'s RGB-D visual features (`extract_local_visual`).
- **Locked protocol for Stages M & G**: **`shared_prefix_replay_exact_r24`**.
  - Each layout runs its first scheduled arm (per `order.csv`) live from `t = 0..88`, saving `q_cmd_pre24[0..23]` and the `r = 24` `state_id` / `Base` cache.
  - Each subsequent arm performs an independent physical reset, replays `q_cmd_pre24[0..23]` (`0.000000 mm` pre-24 drift), renders live sensors at `r = 24`, and reuses the cached `Base` output **only** on exact `state_id` match; when RTX RGB noise produces a different `state_id`, that arm runs its own live `L_under + Base_under` forward at `r = 24` (strictly per `PROTOCOL.md`, never injecting another arm's state) and logs exact `r24_plan_max_diff_mm` (`med 0.266 mm`, `max 0.573 mm` — ~4× tighter than independent live's `2.35 mm` pre-24 drift). `r >= 34` is always independent closed-loop.

---

## 4. Live `guard2` CAD, PhysX Contact Probe, Full Stroke, and RGB-D Audit

- **Implementation**: `SimRunner07.set_fixture(fixture)` calls `world.stop()` -> updates `/World/Balance/Links/right_door/Collisions/pane/Geom` (`translate=+1 mm X`, `scale=5 mm X`) and `/World/Balance/Links/right_door/Visuals/pane` (`translate=+1 mm X`, `scale=5/3 X`) -> calls `world.reset()` + restores Revo2 11-DOF hand PD gains (avoids PhysX `SimulationView` invalidation and preserves flat mesh normals; restores `stock` bounds to exact `[92.5, 95.5] mm`).
- **USD & Clearance parity**: both collision and visual `guard2` X bounds shift from `[92.5, 95.5]` to **`[92.5, 97.5] mm`** (inner face fixed at `92.5 mm`, handle exposure `9.0 mm`); pure-normal `PaneClearanceTracker` delta = **`-2.0000 mm`** (`28.4045 -> 26.4045 mm`).
- **Live PhysX contact probe** (`0.25 mm` inward march toward pane center): PhysX first pane contact shifts from `palm_x = 237.0224 mm` (`stock`) to `239.0209 mm` (`guard2`), a real physical shift of **`+1.9985 mm`**.
- **Full-stroke & overlap audit**: `guard2` pane overlaps `chassis/right_lower_lip` (`X in [96, 98]`, `Z in [80, 84] mm`) by `1.5 × 4.0 mm` in static CAD, which PhysX ignores because Balance has `physxArticulation:enabledSelfCollisions = 0`. Under a `12 N` test push, `right_door_slide` glides smoothly from `0.00` to **`138.000 mm`** with zero jamming; closed-loop `M01b0` `guard2` smoke runs opened to `131.84 mm` (`A`), `126.05 mm` (`N`, `u = -1.0`), and `136.34 mm` (`P`, `u = -2.5`), all clean.
- **Closed-door RGB-D on `guard2` (`+4.5°`)**: `valid = True`, handle 3D err **`0.5104 mm`**, axis err **`0.01522°`**.

---

## 5. Dev-Set Sanity Check (12 Old Layouts, No Tuning) & Timing

| Arm (12 dev layouts) | Clean | Collision | Never Gripped | Active (`u != 0`) | Active on Clean A (`n=7`) | `control_ms` (med / p95) | `shadow_ms` (med) | Step Wall `p50 / p95` (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **A** | `7/12` | `1/12` | `3/12` | `0/12` | `0/7` | `0.31 / 0.58` | `69.48` | `100.6 / 232.2` |
| **N** | `9/12` | `2/12` | `2/12` | `8/12` | `4/7` | `30.23 / 67.04` | `33.42` | `97.7 / 215.2` |
| **P** | `8/12` | `2/12` | `3/12` | `4/12` | **`0/7`** | `34.14 / 68.22` | `26.62` | `97.0 / 221.1` |

- `abs_lat_N` uses the 005/006 control-step lateral force (`sum_12_substeps(lateral_imp) * 20 Hz`) aggregated across all 12 `240 Hz` physics substeps, exact same-source as `peak_lat_force_N = max_t abs_lat_N(t)`.
- Simulation step wall time (`p50 ~98 ms`, `100% > 50 ms`) reflects headless Isaac Sim PhysX + RTX rendering overhead while the simulator waits; no real-time hardware claim is made.
- All 51 Stage D episodes passed every `audit07.py` per-episode invariant (`origin == palm[a-1]`, `palm_errors`, `decide`, `shift` / `cross06.constrain`, `pose_edit_rad == hand_edit_rad == prior_edit_mm == 0`). **Stage D contract is LOCKED for Stages M and G.**
