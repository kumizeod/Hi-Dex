# 006-direction Stage X Report: 96-Rollout Command × Rail Cross-Conflict Experiment (`X01..X08`)

## 1. Frozen Stack, Isolation Audit & Validation Summary

### Locked Configuration & Causality

- **Track**: `under-proto01__base-3facdb7d__u1-94679413`
  - Camera: `under-proto01` (`q_preobs=None`, clean depth, SHA-256 `5cccc20fe0a8...dbcc`)
  - Upstream planner: `L_under_proto01_alpha1_94679413` (`94679413...b379`, 11 refreshes `{0,10,12,20,24,34,44,54,64,74,78}`)
  - Frozen base: `base_dexs0_v2_under_proto01_ep120_3facdb7d` (`3facdb7d...d360`, residual OFF, single worker `batch=1`)
  - Shared estimator: Zero-oracle `under_proto01_opaque_rail_handle_v1` (closed-door `t=0` RGB-D; produces `(handle_mm, axis_deg)` via `cross06.geometry` shared identically across all 6 runs of each physical scene)
  - Controlled input (testbench only): `cross06.set_command` reads ONLY `command_deg` at push refreshes `{34,44,54,64,74}`; never reads `yaw_deg` or `cell`
  - Post-Base constraint: `cross06.constrain` reads ONLY `(geom, measured_palm_mm, r, arm)`; never reads `yaw_deg`, `command_deg`, `cell`, contact force, or simulator truth
- **Execution Order & Timing Semantics**:
  - Pre-randomized 16 physical scenes (`X01e0..X08e1`) and within-scene 6-task order (`2 commands × 3 arms`, `order_seed = 20260602`, recorded in `events.csv`).
  - `origin` in `trace.csv` is measured proprioceptive FK palm position (`obs["wrist_pos_m"] * 1000`) sampled at refresh tick `r` **before** executing tick `r`, held constant on `[r, next_r)`.
  - `palm` in `trace.csv` is measured proprioceptive FK palm position sampled **after** `bce.step` at every tick `t in 0..88`.
- **Official Scorer (`scoreX06.py`)**: Exited **`0`** on `X/` (`96` rollouts, `8,544` trace rows, `16` unique `reset_id`s, `8` unique `noise_id`s, `0` non-finite values, max `set_command` round-trip error `6.14e-06 mm`, exact `set_command` and `constrain` replay checks `< 0.01 mm` across all 96 × 11 refresh frames).

### RGB-D Availability, Reset Parity & Pre-34 Divergence Audit (`16` Scenes / `96` Rollouts)

| Audit Metric | Result |
|---|---|
| Closed-Door RGB-D Valid Scenes (`source == "rgbd"`) | **16 / 16 (100%)**, `0` fallbacks, `0` axis sign flips |
| Visual Axis Error (deg): mean / median / p95 / max | `0.0241°` / `0.0216°` / `0.0562°` / `0.0596°` |
| Visual Handle 3D Error (mm): mean / median / p95 / max | `0.537 mm` / `0.500 mm` / `0.916 mm` / `1.044 mm` |
| Within-Scene `t=0` Reset Parity (`6` runs × `16` scenes) | max `|dq0| = 0.00e+00 rad`, max `||d_palm0|| = 0.00e+00 mm`, max `||d_handle0|| = 2.23e-03 mm`, max `|d_door0| = 2.21e-03 mm` |
| Pre-34 Palm Diff vs Scene Reference `(u0, plain)` (median / p95 / max) | `plain`: `0.507 / 0.719 / 0.837 mm`; `axis`: `0.445 / 1.111 / 1.145 mm`; `band`: `0.541 / 1.693 / 2.067 mm` |
| `scoreX06.py` `early_divergence` (`first_grip`/`first_bad` changed `< 34`) | **`[]` (0 / 96 across every paired contrast)** |

Symmetric sub-millimeter pre-34 variance reflects Isaac Sim RTX path-tracing RGB stochasticity in `L_under` (matching 005 H and Stage C), with zero pre-34 controller intervention and zero early contact/collision flips across all 16 scenes.

## 2. Controlled Input Audit (`sent_audit`)

Per `EXTENSION.md` §X.1, every push segment (`{34,44,54,64,74}`, `32 × 5 = 160` segments per arm) with end-to-end `ref_in` displacement `>= 5 mm` was checked against `command_deg`:

| Arm | Total Push Segments | Usable (`>= 5 mm`) | Within `1°` | Max Error (non-reversed) | Low-Progress (`< 5 mm`) | Reversed (`180°`, negative `ref_raw` Y-progress) |
|---|---:|---:|---:|---:|---:|---|
| `plain` | 160 | 137 | **136 / 137** | `6.96e-06°` | 23 (all at tick `74`) | 1: `X08e1u0` cell `10` tick `74` (`dy_raw = -9.924 mm`) |
| `axis` | 160 | 132 | **130 / 132** | `2.45e-06°` | 28 (all at tick `74`) | 2: `X07e0u0` cell `00` tick `74` (`-5.155 mm`), `X07e0u1` cell `01` tick `74` (`-5.110 mm`) |
| `band` | 160 | 131 | **131 / 131** | `1.87e-06°` | 29 (all at tick `74`) | 0 |

- **100% of ticks `34, 44, 54, 64`** (`384 / 384` segments across all 3 arms) were usable (`>= 5 mm`) and matched `command_deg` within `<= 6.96e-06°`.
- All low-progress (`< 5 mm`) and reversed (`180°`) segments occurred exclusively at the final 4-step push refresh **tick `74`** (when `L_under`'s raw reference either plateaued near full open or began pulling slightly in `-Y` on non-contact far scenes `X07e0` / `X08e1`), consistent with `cross06.set_command` preserving signed world-Y progress. Upstream heading manipulation is fully verified.

## 3. Main Outcomes: 4-Cell (`00 / 01 / 10 / 11`) & Conflict (`mismatch`) Comparison

![Stage X 96-Rollout Summary](media/x_summary_96.png)

### Per-Cell & Aggregate Outcomes (`result.json`, `n = 8` per cell, `n = 16` per `mismatch` / `matched`)

| Arm | Subset (`n`) | Clean SR | Collision (`<34` early) | Short Contact | Never Gripped | Reached `>=120mm` | `abs_proxy` `34→74` (mm) | `abs_lat` `34→64` (mm) | `fwd` `34→64` (mm) | Med `max_mm` | Med Min Clr (mm) | Med Peak Lat F (N) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `plain` | **`mismatch` (16)** | **6/16 (37.5%)** | 6 (1) | 1 | 4 | 11 | `2.65 → 4.32` | 3.56 | 84.17 | 129.55 | 2.11 | 0.16 |
| `axis` | **`mismatch` (16)** | **9/16 (56.2%)** | 2 (1) | 2 | 3 | 11 | `2.91 → 4.93` | 2.04 | 83.91 | 124.55 | 6.13 | 0.13 |
| **`band`** | **`mismatch` (16)** | **10/16 (62.5%)** | **2 (1)** | **1** | **3** | **12** | **`2.76 → 1.78`** | **2.68** | **83.25** | **127.58** | **5.53** | **0.11** |
| `plain` | `matched` (16) | 6/16 (37.5%) | 6 (1) | 1 | 4 | 11 | `2.83 → 3.92` | 3.29 | 83.75 | 129.61 | 2.29 | 0.14 |
| `axis` | `matched` (16) | 8/16 (50.0%) | 2 (1) | 3 | 3 | 10 | `3.15 → 5.18` | 2.04 | 83.79 | 124.81 | 6.26 | 0.14 |
| **`band`** | `matched` (16) | **10/16 (62.5%)** | **2 (1)** | **1** | **3** | **12** | **`3.12 → 1.78`** | **1.99** | **83.78** | **125.97** | **5.46** | **0.12** |
| `plain` | `00` (`env=0,cmd=0`, 8) | 5/8 (62.5%) | 1 (1) | 0 | 3 | 6 | `2.21 → 2.89` | 1.29 | 83.66 | 130.70 | 4.01 | 0.08 |
| `axis` | `00` (`env=0,cmd=0`, 8) | 4/8 (50.0%) | 1 (1) | 1 | 2 | 5 | `2.57 → 5.02` | 2.04 | 84.19 | 126.92 | 6.23 | 0.10 |
| `band` | `00` (`env=0,cmd=0`, 8) | **5/8 (62.5%)** | 1 (1) | 0 | 2 | 6 | `2.57 → 1.80` | 1.99 | 83.56 | 127.74 | 6.05 | 0.10 |
| `plain` | `01` (`env=0,cmd=α`, 8) | 5/8 (62.5%) | 1 (1) | 0 | 3 | 6 | `2.33 → 3.01` | 1.64 | 83.62 | 130.74 | 4.03 | 0.07 |
| `axis` | `01` (`env=0,cmd=α`, 8) | 5/8 (62.5%) | 1 (1) | 0 | 2 | 6 | `2.24 → 4.44` | 2.04 | 83.67 | 126.71 | 6.13 | 0.10 |
| `band` | `01` (`env=0,cmd=α`, 8) | **5/8 (62.5%)** | 1 (1) | 0 | 2 | 6 | `2.38 → 1.79` | 2.03 | 83.49 | 128.83 | 6.14 | 0.11 |
| `plain` | `10` (`env=α,cmd=0`, 8) | 1/8 (12.5%) | 5 (0) | 1 | 1 | 5 | `3.38 → 6.11` | 6.77 | 84.39 | 124.51 | -0.00 | 3.50 |
| `axis` | `10` (`env=α,cmd=0`, 8) | 4/8 (50.0%) | 1 (0) | 2 | 1 | 5 | `3.59 → 5.38` | 2.01 | 83.94 | 122.32 | 6.10 | 0.15 |
| `band` | `10` (`env=α,cmd=0`, 8) | **5/8 (62.5%)** | **1 (0)** | **1** | **1** | **6** | **`3.32 → 1.76`** | **3.43** | **82.50** | **125.43** | **5.38** | **0.15** |
| `plain` | `11` (`env=α,cmd=α`, 8) | 1/8 (12.5%) | 5 (0) | 1 | 1 | 5 | `3.30 → 5.74` | 6.34 | 83.75 | 124.75 | -0.03 | 4.22 |
| `axis` | `11` (`env=α,cmd=α`, 8) | 4/8 (50.0%) | 1 (0) | 2 | 1 | 5 | `3.82 → 5.45` | 2.01 | 83.71 | 122.42 | 6.26 | 0.19 |
| `band` | `11` (`env=α,cmd=α`, 8) | **5/8 (62.5%)** | **1 (0)** | **1** | **1** | **6** | **`3.27 → 1.77`** | **2.51** | **83.78** | **125.55** | **5.46** | **0.24** |

### Paired Contrasts (`scoreX06.py` `result.json`)

| Contrast | Slice (`n`) | `W` | `D` | Net (pp) | `collision_delta` | `never_gripped_delta` | `reached_delta` | Wins | Losses |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| **`axis - plain`** | **`mismatch` (16)** | **3** | **0** | **+18.75** | **-4** | **-1** | 0 | `X03e1u0, X04e1u0, X05e1u0` | none |
| `axis - plain` | `matched` (16) | 3 | 1 | +12.50 | -4 | -1 | -1 | `X03e1u1, X04e1u1, X05e1u1` | `X04e0u0` |
| `axis - plain` | `00` / `01` / `10` / `11` | `0 / 0 / 3 / 3` | `1 / 0 / 0 / 0` | `-12.5 / 0.0 / +37.5 / +37.5` | `0 / 0 / -4 / -4` | `-1 / -1 / 0 / 0` | `-1 / 0 / 0 / 0` | `10,11: X03,X04,X05` | `00: X04e0u0` |
| **`band - axis`** | **`mismatch` (16)** | **1** | **0** | **+6.25** | 0 | 0 | **+1** | `X02e1u0` | none |
| **`band - axis`** | **`matched` (16)** | **2** | **0** | **+12.50** | 0 | 0 | **+2** | `X02e1u1, X04e0u0` | none |
| `band - axis` | `00` / `01` / `10` / `11` | `1 / 0 / 1 / 1` | `0 / 0 / 0 / 0` | `+12.5 / 0.0 / +12.5 / +12.5` | `0 / 0 / 0 / 0` | `0 / 0 / 0 / 0` | `+1 / 0 / +1 / +1` | `00: X04`, `10/11: X02` | none |
| **`band - plain`** | **`mismatch` (16)** | **4** | **0** | **+25.00** | **-4** | **-1** | **+1** | `X02e1u0, X03e1u0, X04e1u0, X05e1u0` | none |
| **`band - plain`** | **`matched` (16)** | **4** | **0** | **+25.00** | **-4** | **-1** | **+1** | `X02e1u1, X03e1u1, X04e1u1, X05e1u1` | none |
| `band - plain` | `00` / `01` / `10` / `11` | `0 / 0 / 4 / 4` | `0 / 0 / 0 / 0` | `0.0 / 0.0 / +50.0 / +50.0` | `0 / 0 / -4 / -4` | `-1 / -1 / 0 / 0` | `0 / 0 / +1 / +1` | `10,11: X02..X05` | none |

**Key Takeaways Across All 4 Cells:**
1. **`plain` collapses whenever the rail is yawed (`10` and `11`), even when the command matches the rail (`11`)**: Clean SR drops from `5/8` (`00/01`) to `1/8` (`10/11`, `5` collisions each, median peak lateral force `3.50 / 4.22 N`, median min pane clearance `-0.00 / -0.03 mm`). Because frozen `Base` barely listens to upstream heading (`command_response = +0.072`), supplying the correct heading in `11` cannot save `plain`.
2. **`axis` eliminates all post-34 push collisions (`10/11`: `5 → 1`, leaving only tick-34 `X01e1`), without double-rotating `11`**: Both `10` and `11` rise from `1/8 → 4/8` (`+37.5 pp`), median min clearance rises to `6.10–6.26 mm`, and peak lateral force falls to `0.15–0.19 N`. However, pure tangent projection leaves a small outward servo/IK drift uncorrected (`abs_proxy_mm` grows `2.91 → 4.93 mm` on mismatch, `3.15 → 5.18 mm` on matched), causing late slip-off on `X04e0u0` (`00`, `115.5 mm`, `-1` loss vs `plain`) and `X02e1u0/u1` (`116.0 / 96.7 mm`).
3. **`band` recovers every `axis` slip-off with ZERO losses anywhere (`W=3, D=0` vs `axis`; `W=8, D=0` vs `plain`)**: Clean SR reaches **`5/8 (62.5%)` identically in all four cells `{00, 01, 10, 11}`** (`20/32` overall), with **`never_gripped_delta = 0`** and **`collision_delta = 0`** vs `axis`, and **`reached_delta = +3`** across the 32 layouts. `band` actively engaged on `130 / 160` (`81.2%`) of push refreshes (clamped at `|dn| = 2.0 mm` on `44 / 160 = 27.5%`, median `|dn| = 0.806 mm` when active), pulling `abs_proxy_mm` down from `2.76–3.12 mm` at tick 34 to `1.78 mm` at tick 74.

## 4. Environment vs Command Directional Response (`34 -> 64`, `n = 8/8` Anchors)

All 8 anchors had horizontal `34 -> 64` displacement `>= 20 mm` in all 4 cells (`n = 8/8` valid across all arms and layers):

| Arm | Layer | `env_response` Median (ideal `1.0`) | `command_response` Median (ideal `0.0`) | `interaction` Median (ideal `0.0`) | Per-Anchor `env_response` Range (`X01..X08`) |
|---|---|---:|---:|---:|---|
| `plain` | `base` | `-0.010` | `+0.066` | `-0.003` | `[-0.069, +0.024]` |
| `plain` | `cmd` | `-0.010` | `+0.066` | `-0.003` | `[-0.069, +0.024]` |
| `plain` | **`palm`** | **`-0.011`** | **`+0.072`** | `-0.001` | `[-0.047, +0.041]` |
| `axis` | `base` | `+1.027` | `-0.008` | `+0.001` | `[+1.002, +1.048]` |
| `axis` | `cmd` | `+0.977` | `-0.002` | `+0.002` | `[+0.945, +0.986]` |
| **`axis`** | **`palm`** | **`+0.988`** | **`-0.002`** | **`+0.001`** | **`[+0.953, +0.996]`** |
| `band` | `base` | `+0.547` | `-0.008` | `+0.028` | `[-0.070, +1.013]` |
| `band` | `cmd` | `+0.494` | `+0.001` | `+0.023` | `[-0.051, +0.981]` |
| **`band`** | **`palm`** | **`+0.497`** | **`+0.006`** | **`+0.014`** | `[-0.038, +0.995]` |

- **`plain` confirms closed-loop invariance to both rail yaw and command heading**: `env_response = -0.011`, `command_response = +0.072` — directly mirroring Stage P's ~6–8% weak directional sensitivity.
- **`axis` achieves textbook decoupling**: `palm env_response = +0.988` (every anchor `>= 0.953`), `command_response = -0.002`, `interaction = +0.001`. Even `base` inside `axis` reflects `env_response = +1.027` because the closed-loop trajectory follows the projected rail across refreshes `34→44→54→64`.
- **Interpreting `band`'s `env_response = +0.497`**: As anticipated in `EXTENSION.md` §X.3, `band`'s intentional normal recovery (`dn` toward `TARGET_MM = -143.3 mm`) adds a `3–6 mm` lateral step across `~83 mm` forward travel (`~2–4°` chord shift) whenever `e_n(34)` differs between `e0` and `e1` (e.g., on `X01`, `e_n(34) = +8.1 mm` on `e1` causes `band` to step outward by `-8.4 mm`, opposing the `+4.5°` yaw chord and lowering `X01`'s chord ratio to `0.081`; on `X05`, `e_n(34) = +7.8 mm` on `e0` vs negative on `e1` yields `-0.038`). Crucially, `band`'s `command_response` remains **`+0.006`** (insensitive to wrong command) while strictly improving grip retention, opening reach, and clean success (`W=3, D=0` vs `axis`).

## 5. Full 8-Anchor Matrix & Yaw-Sign Breakdown

Legend: `S` = clean success (`>=120 mm`, 0 col), `C` = collision, `s` = `short_contact`, `n` = `short_no_contact`. Order inside each cell: `plain / axis / band`.

| Anchor | Range | Nom XY (mm) | `α` | `00` (`p/a/b`) | `01` (`p/a/b`) | `10` (`p/a/b`) | `11` (`p/a/b`) | `axis-plain` (mis/mat) | `band-axis` (mis/mat) | `band-plain` (mis/mat) |
|---|---|---|---:|---|---|---|---|---:|---:|---:|
| `X01` | near | `[+3.86, +3.71]` | `+4.5°` | `S / S / S` | `S / S / S` | `C / C / C` | `C / C / C` | `0 / 0` | `0 / 0` | `0 / 0` |
| `X02` | near | `[+3.54, -4.28]` | `-4.5°` | `S / S / S` | `S / S / S` | `C / s / S` | `C / s / S` | `0 / 0` | `+1 / +1` | `+1 / +1` |
| `X03` | near | `[-4.29, +3.13]` | `-4.5°` | `S / S / S` | `S / S / S` | `C / S / S` | `C / S / S` | `+1 / +1` | `0 / 0` | `+1 / +1` |
| `X04` | near | `[-3.66, -4.46]` | `+4.5°` | `S / s / S` | `S / S / S` | `s / S / S` | `s / S / S` | `+1 / 0` | `0 / +1` | `+1 / +1` |
| `X05` | far | `[+15.84, +15.59]` | `-4.5°` | `C / C / C` | `C / C / C` | `C / S / S` | `C / S / S` | `+1 / +1` | `0 / 0` | `+1 / +1` |
| `X06` | far | `[+16.07, -15.48]` | `+4.5°` | `S / S / S` | `S / S / S` | `S / S / S` | `S / S / S` | `0 / 0` | `0 / 0` | `0 / 0` |
| `X07` | far | `[-15.39, +16.23]` | `+4.5°` | `n / n / n` | `n / n / n` | `C / s / s` | `C / s / s` | `0 / 0` | `0 / 0` | `0 / 0` |
| `X08` | far | `[-16.02, -15.85]` | `-4.5°` | `n / n / n` | `n / n / n` | `n / n / n` | `n / n / n` | `0 / 0` | `0 / 0` | `0 / 0` |

### Breakdown by Yaw Sign (`α = +4.5°` vs `α = -4.5°`, `4` Anchors Each)

| Yaw Sign (Anchors) | Arm | `00` (/4) | `01` (/4) | `10` (/4) | `11` (/4) | `mismatch` (`01+10`, /8) | `mismatch` Col |
|---|---|---:|---:|---:|---:|---:|---:|
| **`+4.5°`** (`X01, X04, X06, X07`) | `plain` | 3/4 | 3/4 | 1/4 (`c=2`) | 1/4 (`c=2`) | 4/8 | 2 |
| **`+4.5°`** (`X01, X04, X06, X07`) | `axis` | 2/4 | 3/4 | 2/4 (`c=1`) | 2/4 (`c=1`) | 5/8 | 1 |
| **`+4.5°`** (`X01, X04, X06, X07`) | **`band`** | **3/4** | **3/4** | **2/4 (`c=1`)** | **2/4 (`c=1`)** | **5/8** | **1** |
| **`-4.5°`** (`X02, X03, X05, X08`) | `plain` | 2/4 (`c=1`) | 2/4 (`c=1`) | 0/4 (`c=3`) | 0/4 (`c=3`) | 2/8 | 4 |
| **`-4.5°`** (`X02, X03, X05, X08`) | `axis` | 2/4 (`c=1`) | 2/4 (`c=1`) | 2/4 (`c=0`) | 2/4 (`c=0`) | 4/8 | 1 |
| **`-4.5°`** (`X02, X03, X05, X08`) | **`band`** | **2/4 (`c=1`)** | **2/4 (`c=1`)** | **3/4 (`c=0`)** | **3/4 (`c=0`)** | **5/8** | **1** |

Notice that **`band` achieves exact `5/8` on mismatch for BOTH `+4.5°` and `-4.5°`** (and `0/4` collisions on `-4.5°` cells `10` and `11`!), completely eliminating Stage C's `post` `+yaw` asymmetry where blind rotation sometimes pushed the hand into the pane.

## 6. Trajectory Mechanics & First-Failing-Step Diagnosis

![Stage X Trajectory Mechanics](media/x_trajectories_compare.png)

### Four Concrete Mechanisms Traced to Exact Ticks

1. **Direction Projection Rescues Push Collision (`X03e1u0/u1`, `X05e1u0/u1`, `-4.5°`)**:
   - On `X03e1u0` (`cell 10`), `plain` drifts steadily into the glass (`e_n`: `-2.61 → +2.72 → +8.20 mm`), colliding with the pane at **tick 60** (`F_lat = 18.85 N`, `clr = -0.02 mm`). Both `axis` and `band` follow the visual rail and cleanly open to `130.9 / 130.1 mm` with `clr = 7.15 / 5.67 mm` and `F_lat = 0.15 N`.
2. **Normal-Band Feedback Rescues `axis`'s Outward Drift Slip-Off (`X02e1u0/u1`, `X04e0u0`)**:
   - On `X02e1u0` (`cell 10`), `plain` collides at **tick 65** (`F_lat = 6.30 N`). `axis` eliminates the collision (`clr = 8.26 mm`), but its uncorrected outward servo/IK drift carries `e_n` from `-4.13 → -5.46 → -6.69 mm`, losing grip at **tick 74** and stalling at `116.02 mm` (`X02e1u1`: lost at **tick 66**, `96.75 mm`). `band` applies bounded inward recovery (`e_n`: `-4.89 → -2.32 → -1.72 mm`), maintaining unbroken grip to `137.26 / 138.00 mm` with `clr = 6.05 / 5.97 mm`. The exact same mechanism rescues `axis`'s sole `cell 00` loss (`X04e0u0`: `axis` drifts `-3.09 → -5.87 mm`, loses grip at **tick 75**, `115.48 mm`; `band` holds `-1.88 mm` and succeeds at `131.60 mm`).
3. **Near-Threshold Recovery on Far `+4.5°` (`X07e1u0/u1`)**:
   - On `X07e1u0`, `plain` slips off at **tick 39** (`max = 11.64 mm`) and hits the pane on retract at **tick 85**. `axis` avoids collision but still slips off at **tick 46** (`22.83 mm`; `1.82 mm` on `u1`). `band` locks `e_n` at `-1.81 mm` with continuous grip from tick 35 through tick 78, opening `117.42 / 117.53 mm` (`clr = 10.0 mm`, `0` collisions) — only `2.5 mm` shy of the `120 mm` threshold due to late initial contact (`tick 35`, `door[34] = 0.0 mm`).
4. **All 12 Remaining `band` Failures Originate Pre-34 (`0/32` Post-34 Push Collisions)**:
   - **Pre-34 / Tick-34 Approach Collisions (`4/32`)**: `X05e0u0/u1` collide at **tick 32** (`e_n[34] = +7.8..+8.5 mm`, before push begins); `X01e1u0/u1` arrive at tick 34 already pressed against the glass (`e_n[34] = +8.09 mm`, `clr = 0.01 mm`) and hit `right_middle_distal_link <-> pane` at **tick 34** (the first push tick before any post-34 ramp can act; `band` subsequently pulls `e_n` back to `-0.34 mm` and `clr` to `7.70 mm`, opening `121.1 mm`, yet the tick-34 impact is already logged).
   - **Far-Anchor Approach Misses (`6/32`, `never_gripped`)**: `X07e0u0/u1` and `X08e0u0/u1/e1u0/u1` (`nom_x <= -15.4 mm`) arrive far outward at tick 34 (e.g., `X08e1u0` `e_n[34] = -10.95 mm`), never contacting the closed handle (`0.0 mm`).
   - **Late-Grip Near-Misses (`2/32`, `0` col)**: `X07e1u0/u1` (`117.42 / 117.53 mm`).

## 7. Exploratory Research Judgment & Scope Boundaries

- **Alignment with `EXTENSION.md` Decision Table**: On these 8 independent anchors (96 rollouts), **`band` strictly dominates `axis` (`W=3, D=0`) and `plain` (`W=8, D=0`) without achieving lower collision via missed grasp (`never_gripped_delta = 0` vs `axis`, `-2` vs `plain`, `reached_delta = +3` vs `axis`)**. Post-34 push collisions drop to **`0 / 32`** under both `axis` and `band`, and `band` further solves `axis`'s outward slip-off weakness (`00 / 10 / 11` all restored to `62.5%`).
- **Next Bottleneck Identified**: Every remaining failure in `band` (`12/32`) happens **before or at tick 34** (initial approach alignment to the closed handle). Future work should target pre-34 approach/contact-relative alignment and fingertip clearance feedback, verified on independent layouts.
- **Explicit Scope Boundaries**: Stage X is an exploratory 8-anchor mechanism study (`n = 96`). No parameters (`TARGET_MM = -143.3`, `DEADBAND_MM = 1.0`, `LIMIT_MM = 2.0`, `RAMP = 5`) were tuned on X, no anchors were re-selected, and all results reflect frozen `Base_under` plus an external causal geometric wrapper in simulation only — no general neural constraint understanding, cross-mechanism generalization, tactile control, or real-hardware claim is made.
