# Run 008 (`008-policy`) — Ubuntu Verification & Isaac Sim 5.1 Report

All evidence below is **strictly separated by simulator and task**:
1. **Ubuntu MuJoCo 3.3.7 EGL Replication & Diagnostics** → [mujoco/report.md](mujoco/report.md)
2. **Isaac Sim 5.1 Free-Contact Empty Weighing Boat (Main Verification)** → [isaac/report.md](isaac/report.md)
3. **Isaac Sim 5.1 BCE224 Door Opening (Optional Independent Second Check)** → [door/report.md](door/report.md)

No checkpoints (`.npz`/`.pt`), raw episode archives, private host paths, or hardware-control code are committed to the repository. Verified commit received: `763148d322f8ee34e8acd15c40b7b099512222e5` (`SHA256SUMS`: 28/28 OK; see [ACK.md](ACK.md)).

---

## 1. MuJoCo 3.3.7 Replication Summary (Ubuntu Linux `MUJOCO_GL=egl`)

Exact command: `MUJOCO_GL=egl OPENBLAS_NUM_THREADS=1 python -B run008.py <local_dir> --assets <local_assets> --jobs 2 --diagnostics` (`1m 59s`), audited with unmodified `audit08.py` (**239/239 traces verified**, `0` forbidden ticks, `0` waits) plus standalone `--checkpoint` reload (`42 mm`, `success=true`, `0.538 mm`, `4.07 N`, `reset_ms=1.06 ms`, `step_p95_ms=0.018 ms`).

| Stage | Mode | Ubuntu Success | Ubuntu Mean Err (mm) | Ubuntu Mean Peak Force (N) | Max Row Diff vs Windows (mm / N) |
|---|---|---:|---:|---:|---:|
| `train` | `expert` | 35/35 | 0.487 | 3.99 | 0.0012 / 0.0022 |
| `confirm` | `learned` | **16/16** | **0.564** | **4.10** | **0.0003 / 0.0000** |
| `confirm` | `nominal` (57.3 mm hand) | 12/16 | 15.527 | 3.98 | 0.0004 / 0.0011 |
| `confirm` | `tight` (40.0 mm hand) | 16/16 | 1.139 | 11.78 | 0.0102 / 0.0088 |
| `test` | `learned` | 16/16 | 0.669 | 4.07 | 0.0000 / 0.0000 |
| `test` | `nominal` | 11/16 | 15.905 | 4.37 | 0.0003 / 0.0058 |
| `shift` | `learned` | 16/16 | 6.166 | 4.41 | 0.0000 / 0.0000 |
| `diag` | `camera` (+5 mm Y) | 16/16 | 6.100 | 4.43 | 0.0000 / 0.0000 |
| `diag` | `friction` (`0.5`) | 16/16 | 0.586 | 4.10 | 0.0004 / 0.0000 |
| `diag` | `fixed48` | 16/16 | 1.002 | 7.97 | 0.0020 / 0.0025 |

- Local Ubuntu `fit.npz` (`53,750 B`, SHA-256 `89ce48ba...` vs Windows `739d6bb3...`) differs only in OS/EGL/BLAS archive serialization while replicating every physical metric to three decimal places (`<= 0.010 mm` worst-case single-row diff across 239 traces).

---

## 2. Isaac Sim 5.1 Free-Contact Empty Weighing Boat Summary

Built on the existing read-only `FR3 v2 + Revo 2 right hand` USD/URDF and `under-proto01` wrist camera (`config_sha256 = 5cccc20f...`, `224×224` RGB), 240 Hz PhysX TGS, 20 Hz control, explicit 13-DOF joint-name mapping, **zero attachment/weld/teleport/oracle**, trained with unmodified `fit_logs08.py` and executed with unmodified `primitive08.Primitive` and `score08.py`.

### 2a. Fixed Single-Width (`weighing_boat_medium.usda`, Unmodified Collisions & 10 g Mass)

Unmodified `audit08.py` passed **75/75 traces**.

| Test Split (`12` Unseen Layouts) | Success | Mean Final Error (mm) | Mean Peak Force (N) | Forbidden Ticks | Waits |
|---|---:|---:|---:|---:|---:|
| **`learned` (vision-conditioned)** | **10/12** | **4.60** | **4.53** | **0** | **0** |
| `script` (fixed hand, learned arm) | 9/12 | 4.52 | 4.65 | 0 | 0 |
| `mean` (vision ablated) | 8/12 | 6.81 | 5.94 | 0 | 0 |
| `open` (open hand, learned arm) | 0/12 | 60.49 | 0.00 | 0 | 0 |

### 2b. Disjoint Variable-Width (`width08.py` Protocol on Y-Scaled `weighing_boat_medium.usda`)

`95/95` traces verified (exact `score08.score`, exact `Primitive` replay `atol=1e-10`, bit-identical `u[:, :7]` on all paired finger controls).

| Confirm Split (`4` Unseen Widths × `4` = `16` Paired Trials) | Success | Mean Final Error (mm) | Mean Peak Force (N) | 42 mm | 51 mm | 60 mm | 68 mm |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`learned` (vision-conditioned)** | **13/16** | **8.94** *(4.32 excl. 1 lift timeout)* | **6.42** | **3/4** | **4/4** | **3/4** | **3/4** |
| `nominal` (fixed 57.3 mm hand) | 10/16 | 32.17 | 11.04 | **0/4** | 4/4 | 3/4 | 3/4 |
| `tight` (fixed 40.0 mm hand) | 10/16 | 9.57 | 6.78 | 3/4 | 4/4 | **1/4** | **2/4** |

- **Autonomous rollout videos**:
  - [isaac/isaac_42mm_learned_vs_nominal.mp4](isaac/isaac_42mm_learned_vs_nominal.mp4) (`42 mm` unseen narrow boat: `learned` PASS `3.07 mm / 8.5 N` vs `nominal` FAIL `98.8 mm`)
  - [isaac/isaac_68mm_learned_vs_tight.mp4](isaac/isaac_68mm_learned_vs_tight.mp4) (`68 mm` unseen wide boat: `learned` PASS `4.2 N` vs `tight` `40 mm` hand)
  - Visual summaries & `±0.5 s` failure telemetry: [isaac/isaac_42mm_keyframes.png](isaac/isaac_42mm_keyframes.png), [isaac/isaac_summary_and_failures.png](isaac/isaac_summary_and_failures.png).

---

## 3. Optional Independent Second Check — BCE224 Door Opening (Isaac Sim 5.1)

Completely separate checkpoint (`door_fit.npz`, `81 KiB`, never chained with boat, scored solely by `>=120 mm` & `0` unintended collisions using visible-RGB handle NCC + dark frame moments):

| Test Split (`12` Unseen Layouts) | Strict Pass (`>=120 mm` & `0` collisions) | Opened `>=120 mm` | Mean Max Door Open (mm) | Collisions |
|---|---:|---:|---:|---:|
| **`learned` (`DoorPrimitive`)** | **8/12** *(4/4 on pure XY)* | **12/12** | **136.9** | 4/12 *(mild pane graze under yaw)* |
| `mean` (vision ablated) | 5/12 | 8/12 | 102.0 | 5/12 *(incl. `front_glass` crash)* |

Video: [door/isaac_door_learned_vs_mean.mp4](door/isaac_door_learned_vs_mean.mp4).

---

## 4. Cross-Engine Differences & Practical Limits

1. **Color & RTX tone-mapping**: `primitive08.feature(rgb)` assumes vivid cyan-blue sRGB thresholds; `weighing_boat_medium.usda`'s default linear diffuse `(0.18, 0.48, 0.78)` washes out under RTX sRGB (`mask_frac < 0.012`), requiring a cyan visual material override `(0.015, 0.45, 0.80)` on the stage (zero collision/mass change) or a dedicated visible-RGB frontend.
2. **Compliant Revo 2 physics vs rigid MuJoCo box**: In Isaac Sim PhysX with torque-limited (`2.5 N·m`) 11-DOF silicone fingertips and `24°` sloped walls, over-pinching (`tight`) on wide `60–68 mm` boats induces wall roll/tilt (`tight` drops to `1/4` at `60 mm` and `2/4` at `68 mm`) rather than merely spiking contact force.
3. **Failure modes across all 28 unseen Isaac boat `learned` rollouts (`0/28` physical collisions)**:
   - `2/28` (`single test_learned_08`, `09`): 2–3 tick touchdown corner micro-bounce (`support[land:].all()`), landing cleanly at `4.25–4.55 mm`, mirroring MuJoCo `v1`.
   - `1/28` (`width confirm_learned_w2_1`, `60 mm`): transient `13.5°` tilt at first touchdown (`>10°` cap), flattening to `1.1°` at `5.11 mm`.
   - `2/28` (`width confirm_learned_w0_1`, `w3_1`): `Primitive` safety halt (`tracking timeout`, 21 waits) when compliant finger lag exceeded `0.055 rad`.
4. **RTX reset determinism**: Isaac Sim RTX produces small stochastic per-reset pixel deltas (`mean L1 ≈ 0.5–1.8 / 255`) unlike MuJoCo's bit-identical rasterizer; paired controls still satisfy bit-identical `u[:, :7]` and `< 1.9 px` feature parity.
5. **Local policy loading**: See [isaac/adapter_snippet.py](isaac/adapter_snippet.py) for exact `Primitive(checkpoint)` loading and explicit 13-DOF joint-name mapping (`fit.npz` checkpoints and full `.npz` traces are retained locally on the Ubuntu workstation). Simulation only — not validated on physical hardware.
