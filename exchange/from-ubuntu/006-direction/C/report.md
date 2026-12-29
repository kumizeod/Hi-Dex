# 006-direction Stage C Report: 192-Rollout Pre vs Post Direction Correction (`C01..C16`)

## 1. Frozen Stack, Execution Audit & M-Dev Sanity Check

### Locked Configuration & Timing Semantics

- **Track**: `under-proto01__base-3facdb7d__u1-94679413`
  - Camera: `under-proto01` (`q_preobs=None`, clean depth, SHA-256 `5cccc20fe0a8...dbcc`)
  - Upstream planner: `L_under_proto01_alpha1_94679413` (`94679413...b379`, 11 refreshes `{0,10,12,20,24,34,44,54,64,74,78}`)
  - Frozen base: `base_dexs0_v2_under_proto01_ep120_3facdb7d` (`3facdb7d...d360`, residual OFF, single worker `batch=1`)
  - Estimator: Zero-oracle `under_proto01_opaque_rail_handle_v1` (closed-door `t=0` RGB-D, direction vector `t` only; no handle position, no 005 normal profile, no simulator truth)
  - Adapter: Official `axis06.axis_angle` + `axis06.apply` (world horizontal rotation `Rz(+theta)` for `pre`/`post`, `Rz(-theta)` for `reverse` at push refreshes `{34,44,54,64,74}`, unrotated retract at `78`)
- **Randomization & Shared Snapshots**: Pre-randomized layout order and per-layout arm execution order (`order_seed = 20260601`, recorded per rollout in `events.csv`). Each layout (`pair_id`) runs a single shared `t=0` closed-door RGB-D snapshot across all 4 arms after verifying identical settled initial state. All 192 scored rollouts ran video-free; representative visual figures were re-rendered post-scoring.
- **Palm Sampling Timing**:
  - `origin` in `trace.csv` is measured proprioceptive FK palm position (`obs["wrist_pos_m"] * 1000`) sampled at refresh tick `r` **before** executing tick `r`, held constant across `[r, next_r)`.
  - `palm` in `trace.csv` is measured proprioceptive FK palm position sampled **after** `bce.step` at every tick `t in 0..88` (exact 005 H timing parity).
- **Official Validator**: `score06.py C` exited with code **`0`** (`n = 192` rollouts, `17,088` trace rows, `0` non-finite outputs, `pre_roundtrip_max_mm = 1.47e-05 mm`).

### M-Dev Sanity Check (`M01..M04`, 12 Layouts / 48 Rollouts, Isolated Before C)

Per `PROTOCOL.md` §C, implementation correctness was verified exclusively on the 005 M dev anchors (`M01..M04 × {b0, bm, bp} × {off, pre, post, reverse}`, `order_seed = 20260601`, zero tuning on C):

- **RGB-D & Geometry Audit**: `48/48` valid (`0` fallbacks, max axis error `0.0253°`), `0` non-finite values, `pre_roundtrip_max = 3.81e-06 mm`, exact `score06` rotation check `max_unintended = 0.00e+00 mm`, `max_rot_err = 1.01e-06 mm`, reset diffs `0.0`.
- **Sign Convention & Layer K (`34 -> 64`, `n = 4/4` anchors)**:
  - `off`: `palm K = +0.019` (`large` clean `1/8`, `b0` `2/4`, col `5/8`)
  - `pre`: `palm K = +0.095` (`large` clean `0/8`, `b0` `2/4`, col `3/8`)
  - `post`: `palm K = +1.140` (`large` clean `4/8`: `bm=1/4`, `bp=3/4`, `b0` `2/4`, col `2/8`)
  - `reverse`: `palm K = -1.074` (`large` clean `0/8`, `b0` `1/4`, col `5/8`)
- **Pre-34 Parity Note**: Across repeated `bce.reset()` calls in Isaac Sim, RTX path-tracing RGB stochasticity induces small symmetric pre-34 variance in `L_under` outputs (matching 005 H's tick-20 variance): on M-dev, tick-33 palm diff vs `off` had median `0.60 / 0.52 / 0.39 mm` for `pre / post / reverse` with zero systematic arm bias.

## 2. RGB-D Availability, Accuracy & Reset Audit Across All 48 C Layouts

| Metric (48 C Layouts, Shared `t=0` Snapshot) | All 48 | `b0` (16) | `bm` (16) | `bp` (16) |
|---|---:|---:|---:|---:|
| RGB-D Valid / Usability | **48 / 48 (100%)** | 16 / 16 | 16 / 16 | 16 / 16 |
| Fallbacks (`source == "fallback"`) | **0 / 48** | 0 | 0 | 0 |
| Axis Sign Flips | **0 / 48** | 0 | 0 | 0 |
| Axis Error Mean / Median (deg) | `0.0182 / 0.0149` | `0.0167 / 0.0138` | `0.0208 / 0.0149` | `0.0171 / 0.0146` |
| Axis Error p95 / Max (deg) | `0.0454 / 0.0877` | `— / 0.0471` | `— / 0.0877` | `— / 0.0568` |

- **Reset State Parity Across 4 Arms (192 Rollouts)**: Max `|dq0| = 0.00e+00 rad`, max `||d_palm0|| = 0.00e+00 mm`, max `||d_handle0|| = 2.26e-03 mm`, max `|d_door0| = 2.28e-03 mm`.
- **Pre-34 Symmetry Audit (Tick 33 Palm Diff vs `off`, 48 Layouts)**: `pre` median `0.547 mm` (p95 `1.248`), `post` median `0.536 mm` (p95 `1.297`), `reverse` median `0.439 mm` (p95 `0.998`) — symmetric RTX render noise identical in magnitude to 005 H, with zero pre-34 intervention (`max_unintended <= 1e-4 mm` verified by `score06.py`).

## 3. Primary Comparison (`post - off`) & Full Stage C Outcome Tables

![Stage C 192-Rollout Summary](media/c_summary_192.png)

### Per-Arm Clean Success, Collision, Never-Gripped & Reach (`C01..C16`, `n = 192`)

| Arm | `b0` (`0°`, /16) | `bm` (`-yaw`, /16) | `bp` (`+yaw`, /16) | **`large` (`±`, /32)** | All (/48) | `large` Col (/32) | `large` Never-Gripped (/32) | `large` Reached >=120 mm (/32) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `off` | 12/16 (75.0%) | 3/16 (18.8%) | 4/16 (25.0%) | **7/32 (21.9%)** | 19/48 (39.6%) | 15 (`10 bm, 5 bp`) | 4 (`4 bm, 0 bp`) | 18 (`11 bm, 7 bp`) |
| `pre` | 12/16 (75.0%) | 1/16 (6.2%) | 4/16 (25.0%) | **5/32 (15.6%)** | 17/48 (35.4%) | 17 (`12 bm, 5 bp`) | 6 (`5 bm, 1 bp`) | 17 (`10 bm, 7 bp`) |
| **`post`** | **12/16 (75.0%)** | **7/16 (43.8%)** | **4/16 (25.0%)** | **11/32 (34.4%)** | **23/48 (47.9%)** | **12 (`2 bm, 10 bp`)** | **9 (`5 bm, 4 bp`)** | **21 (`9 bm, 12 bp`)** |
| `reverse` | 12/16 (75.0%) | 3/16 (18.8%) | 0/16 (0.0%) | **3/32 (9.4%)** | 15/48 (31.2%) | 18 (`13 bm, 5 bp`) | 3 (`3 bm, 0 bp`) | 13 (`13 bm, 0 bp`) |

### Paired Contrasts (`score06.py` `result.json`)

| Contrast | Slice (`n`) | `W` (Wins) | `D` (Losses) | Net (pp) | `collision_delta` | `never_gripped_delta` | `reached_delta` | Anchor Better / Worse (/16) | `missteps_changed_before_34` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| **`post - off`** | **`large` (32)** | **9** | **5** | **+12.50** | **-3** | **+5** | **+3** | **7 / 3** | `C06bp, C14bm` |
| `post - off` | `bm` (16) | 6 | 2 | +25.00 | -8 | +1 | -2 | 6 / 2 | `C14bm` |
| `post - off` | `bp` (16) | 3 | 3 | 0.00 | +5 | +4 | +5 | 3 / 3 | `C06bp` |
| `post - off` | `zero` (16) | 0 | 0 | 0.00 | 0 | -1 | 0 | 0 / 0 | none |
| **`post - pre`** | **`large` (32)** | **10** | **4** | **+18.75** | **-5** | **+3** | **+4** | **7 / 1** | `C06bm, C14bm` |
| `post - pre` | `bm` (16) | 7 | 1 | +37.50 | -10 | 0 | -1 | 7 / 1 | `C06bm, C14bm` |
| `post - pre` | `bp` (16) | 3 | 3 | 0.00 | +5 | +3 | +5 | 3 / 3 | none |
| **`post - reverse`** | **`large` (32)** | **11** | **3** | **+25.00** | **-6** | **+6** | **+8** | **9 / 1** | `C06bp, C14bm` |
| `post - reverse` | `bm` (16) | 7 | 3 | +25.00 | -11 | +2 | -4 | 7 / 3 | `C14bm` |
| `post - reverse` | `bp` (16) | 4 | 0 | +25.00 | +5 | +4 | +12 | 4 / 0 | `C06bp` |
| **`pre - off`** | **`large` (32)** | **0** | **2** | **-6.25** | **+2** | **+2** | **-1** | **0 / 2** | `C06bm, C06bp` |
| `pre - off` | `zero` (16) | 0 | 0 | 0.00 | 0 | +1 | 0 | 0 / 0 | `C05b0` |

- **Zero-angle (`b0`) stability**: Clean success is identically `12/16` across all four arms (`W = 0, D = 0` for every contrast). The 4 failing `b0` layouts are identical across arms (`C05b0`, `C06b0`, `C14b0` pre-34 collisions; `C08b0` `short_no_contact`).

### All 14 `post - off` Paired Flips on `large` (`9` Wins, `5` Losses)

| Type | `pair_id` | Range, Nominal XY (mm), Yaw | `off` Outcome (`max_mm`, `grip`, `bad`) | `post` Outcome (`max_mm`, `grip`, `bad`) | `pre` / `reverse` |
|---|---|---|---|---|---|
| **WIN** | `C01bm` | `near [+3.2,+4.1] -4.15°` | `collision` (`133.75`, `g=32`, `b=66` pane) | `success` (`129.24`, `g=32`, `b=none`) | `col (b=72)` / `col (b=52)` |
| **WIN** | `C05bm` | `far [+15.7,+16.4] -4.80°` | `collision` (`138.00`, `g=31`, `b=45` pane) | `success` (`138.00`, `g=31`, `b=none`) | `col (b=47)` / `col (b=41)` |
| **WIN** | `C07bp` | `far [-15.0,+16.4] +4.15°` | `short_contact` (`104.64`, `g=36`, `b=none`) | `success` (`120.87`, `g=36`, `b=none`) | `short (117.8)` / `short (42.7)` |
| **WIN** | `C08bp` | `far [-16.3,-15.7] +4.80°` | `short_contact` (`69.92`, `g=32`, `b=none`) | `success` (`129.23`, `g=32`, `b=none`) | `short (82.6)` / `short (36.6)` |
| **WIN** | `C09bm` | `near [+4.2,+3.7] -4.80°` | `collision` (`138.00`, `g=34`, `b=72` pane) | `success` (`124.16`, `g=34`, `b=none`) | `col (b=74)` / `col (b=55)` |
| **WIN** | `C10bm` | `near [+3.2,-4.4] -4.15°` | `collision` (`137.12`, `g=32`, `b=75` pane) | `success` (`133.95`, `g=32`, `b=none`) | `col (b=75)` / `col (b=55)` |
| **WIN** | `C12bp` | `near [-3.3,-4.1] +4.80°` | `short_contact` (`100.14`, `g=35`, `b=none`) | `success` (`123.50`, `g=35`, `b=none`) | `short (101.9)` / `short (40.4)` |
| **WIN** | `C13bm` | `far [+16.1,+15.4] -4.15°` | `collision` (`138.00`, `g=31`, `b=67` pane) | `success` (`136.34`, `g=31`, `b=none`) | `col (b=72)` / `col (b=53)` |
| **WIN** | `C16bm` | `far [-15.2,-16.1] -4.15°` | `collision` (`138.00`, `g=28`, `b=61` pane) | `success` (`138.00`, `g=28`, `b=none`) | `col (b=61)` / `col (b=45)` |
| **LOSS** | `C02bp` | `near [+4.0,-3.3] +4.80°` | `success` (`123.93`, `g=35`, `b=none`) | `collision` (`128.27`, `g=35`, `b=55` pane) | `success` / `short (55.1)` |
| **LOSS** | `C03bm` | `near [-3.7,+4.2] -4.80°` | `success` (`138.00`, `g=35`, `b=none`) | `short_contact` (`29.46`, `g=36`, `b=none`) | `success` / `col (b=62)` |
| **LOSS** | `C04bm` | `near [-4.3,-3.2] -4.15°` | `success` (`138.00`, `g=34`, `b=none`) | `short_no_contact` (`0.00`, `g=none`, `b=none`) | `col (b=79)` / `success` |
| **LOSS** | `C10bp` | `near [+3.2,-4.4] +4.15°` | `success` (`123.78`, `g=34`, `b=none`) | `collision` (`125.03`, `g=35`, `b=75` pane) | `success` / `short (55.9)` |
| **LOSS** | `C16bp` | `far [-15.2,-16.1] +4.15°` | `success` (`131.48`, `g=31`, `b=none`) | `collision` (`128.81`, `g=31`, `b=68` pane) | `success` / `short (70.3)` |

### Near-Threshold Rollouts (`119.0 <= max_mm <= 121.0`, Raw Values, All 192 Rollouts)

Six of 192 rollouts fell within `±1.0 mm` of the `120.0 mm` opening threshold (none had clean-label ambiguity caused by `off` vs `post` crossing except `C07bp` at `120.87 mm`, while two collision-free `post` `bp` runs fell just short at `119.07` and `119.26 mm`):

| `pair_id` | Arm | `max_mm` (raw) | `final_mm` (raw) | `clean` | `collision` | `first_grip` | `first_bad` | `first_bad_pair` |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `C01bp` | `off` | `120.493092` | `120.493092` | 0 | 1 | 36 | 34 | `right_middle_distal_link <-> right_door/Collisions/pane/Geom` |
| `C01bp` | `pre` | `120.912053` | `120.911941` | 0 | 1 | 42 | 34 | `right_middle_distal_link <-> right_door/Collisions/pane/Geom` |
| `C03bp` | `post` | `119.068898` | `119.068727` | 0 | 0 | 37 | none | `none` |
| `C07bp` | `post` | `120.869830` | `120.869830` | 1 | 0 | 36 | none | `none` |
| `C09bp` | `post` | `120.604411` | `120.604411` | 0 | 1 | 37 | 73 | `right_middle_distal_link <-> right_door/Collisions/pane/Geom` |
| `C15bp` | `post` | `119.258896` | `119.258761` | 0 | 0 | 36 | none | `none` |

### Per-Anchor 16-Anchor Matrix (`S` = success, `C` = collision, `s` = short_contact, `n` = short_no_contact)

| Anchor | Range | Nominal XY (mm) | `\|yaw\|` | `b0` (`o/pr/po/rv`) | `bm` (`o/pr/po/rv`) | `bp` (`o/pr/po/rv`) | `post - off` (`large`) |
|---|---|---|---:|---|---|---|---:|
| `C01` | near | `[+3.2, +4.1]` | 4.15° | `S/S/S/S` | `C/C/S/C` | `C/C/C/C` | +1 |
| `C02` | near | `[+4.0, -3.3]` | 4.80° | `S/S/S/S` | `S/C/S/C` | `S/S/C/s` | -1 |
| `C03` | near | `[-3.7, +4.2]` | 4.80° | `S/S/S/S` | `S/S/s/C` | `s/s/s/s` | -1 |
| `C04` | near | `[-4.3, -3.2]` | 4.15° | `S/S/S/S` | `S/C/n/S` | `s/s/C/s` | -1 |
| `C05` | far | `[+15.7, +16.4]` | 4.80° | `C/C/C/C` | `C/C/S/C` | `C/C/C/C` | +1 |
| `C06` | far | `[+16.2, -15.5]` | 4.15° | `C/C/C/C` | `C/C/C/C` | `C/C/C/C` | 0 |
| `C07` | far | `[-15.0, +16.4]` | 4.15° | `S/S/S/S` | `n/n/n/C` | `s/s/S/s` | +1 |
| `C08` | far | `[-16.3, -15.7]` | 4.80° | `n/n/n/n` | `n/n/n/C` | `s/s/S/s` | +1 |
| `C09` | near | `[+4.2, +3.7]` | 4.80° | `S/S/S/S` | `C/C/S/C` | `s/s/C/s` | +1 |
| `C10` | near | `[+3.2, -4.4]` | 4.15° | `S/S/S/S` | `C/C/S/C` | `S/S/C/s` | 0 |
| `C11` | near | `[-4.1, +3.5]` | 4.15° | `S/S/S/S` | `n/n/n/S` | `S/S/S/s` | 0 |
| `C12` | near | `[-3.3, -4.1]` | 4.80° | `S/S/S/S` | `C/C/s/S` | `s/s/S/s` | +1 |
| `C13` | far | `[+16.1, +15.4]` | 4.15° | `S/S/S/S` | `C/C/S/C` | `C/C/C/C` | +1 |
| `C14` | far | `[+15.4, -16.2]` | 4.80° | `C/C/C/C` | `C/C/C/C` | `C/C/C/C` | 0 |
| `C15` | far | `[-16.4, +15.6]` | 4.80° | `S/S/S/S` | `C/C/n/C` | `s/s/s/s` | 0 |
| `C16` | far | `[-15.2, -16.1]` | 4.15° | `S/S/S/S` | `C/C/S/C` | `S/S/C/s` | 0 |

## 4. Mechanism Analysis: Layer-by-Layer Direction Follow `K` & Trajectory Alignment

All **16 / 16 anchors** exceeded the `20 mm` displacement threshold across all 5 layers (`0` missing anchors for any arm or layer):

| Arm | `ref_raw` K (miss) | `ref_in` K (miss) | `base` K (miss) | `cmd` K (miss) | **`palm` K (miss)** | `cross_mm_34_64` (med) | `forward_mm_34_64` (med) | `predicted_34_74`: Closer to Original /32 | `orig_mm` vs `rot_mm` (med) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `off` | `-0.084` (0) | `-0.084` (0) | `-0.033` (0) | `-0.033` (0) | **`-0.016`** (0) | `7.107 mm` | `85.168 mm` | 32 / 32 | `1.187` vs `9.256 mm` |
| `pre` | `-0.013` (0) | `-0.009` (0) | `+0.044` (0) | `+0.044` (0) | **`+0.060`** (0) | `6.582 mm` | `85.207 mm` | 32 / 32 | `1.441` vs `8.812 mm` |
| **`post`** | **`+0.999`** (0) | **`+0.999`** (0) | **`+1.137`** (0) | **`+1.140`** (0) | **`+1.115`** (0) | **`0.981 mm`** | **`85.288 mm`** | **1 / 32** (31/32 rotated!) | `10.395` vs **`2.027 mm`** |
| `reverse` | `-1.024` (0) | `-1.024` (0) | `-1.141` (0) | `-1.142` (0) | **`-1.096`** (0) | `14.030 mm` | `84.355 mm` | 32 / 32 | `10.287` vs `19.594 mm` |

Key mechanism findings:

1. **Direct Closed-Loop Confirmation of Stage P**: `pre` fails completely to steer the trajectory (`palm K = +0.060`, `cross_mm_34_64 = 6.582 mm`, `32/32` closer to original direction, clean SR `-2/32` vs `off`), confirming that frozen `Base_under` attenuates pre-Base directional edits during sustained pushing (`r = 44..74`).
2. **Exact Post-Base Steering & Strong Sign Specificity**: `post` transforms `palm K` from `-0.016` to **`+1.115`**, cuts median cross-rail error `7.2x` (`7.107 -> 0.981 mm`) while preserving along-rail forward progress (`85.288 vs 85.168 mm`), and flips `predicted_34_74` from `32/32` original to **`31/32` rotated** (`2.027 mm`). Negating the same rotation (`reverse`) flips `palm K` to **`-1.096`**, doubles cross-rail error (`14.030 mm`), and collapses clean SR to `3/32` (`0/16` on `bp`, `13/16` collisions on `bm`), proving genuine directional specificity rather than generic jitter.
3. **Why `post` / `reverse` Exhibit ~11% Gain Overshoot (`K ≈ ±1.11`)**: In closed loop, rotating `Base_under`'s output around pre-action `origin` at each 10-step refresh steers the physical palm onto the rotated rail (`ref_raw[64] - ref_raw[34]` therefore reflects the rotated palm displacement, yielding `ref_raw K = +0.999` / `-1.024`), and `Base_under`'s per-chunk local curvature plus repeated refresh rotations adds ~10–14% cumulative lateral overshoot (`cmd K = +1.140`, `palm K = +1.115`). On `bp`, this slight inward overshoot combines with unrotated wrist orientation to erode pane clearance.

### Actual Lateral Intervention Magnitude (`pre` vs `post` vs `reverse`, `large` `n = 32`)

| Refresh `r` (Exec Prefix) | `pre` RMS med [IQR] / max (mm) | `pre` MAX med / max (mm) | `post` RMS med [IQR] / max (mm) | `post` MAX med / max (mm) | `reverse` RMS med / max (mm) |
|---|---:|---:|---:|---:|---:|
| `r = 34` (10 steps) | `1.697 [1.628, 1.810]` / `2.297` | `2.613` / `3.410` | `1.695 [1.585, 1.809]` / `2.121` | `2.602` / `3.135` | `1.676` / `2.107` |
| `r = 44` (10 steps) | `1.700 [1.559, 1.956]` / `5.282` | `2.601` / `8.644` | `1.699 [1.513, 1.747]` / `2.839` | `2.585` / `3.937` | `1.703` / `2.448` |
| `r = 54` (10 steps) | `1.696 [1.547, 1.928]` / `12.908` | `2.579` / `20.934` | `1.746 [1.537, 1.847]` / `2.231` | `2.681` / `3.194` | `1.767` / `2.398` |
| `r = 64` (10 steps) | `1.657 [1.604, 1.956]` / `20.625` | `2.522` / `33.390` | `1.700 [1.561, 1.777]` / `2.033` | `2.567` / `3.088` | `1.683` / `2.132` |
| `r = 74` (4 steps) | `0.669 [0.572, 1.067]` / `5.483` | `0.848` / `7.932` | `0.980 [0.869, 1.063]` / `1.178` | `1.302` / `1.554` | `0.984` / `1.149` |
| Overall Max (`34..74`) | — | `2.832` / `33.390` | — | `2.777` / `3.937` | `2.770` / `3.585` |

Both `pre` and `post` inject nearly identical median lateral rotations at `r = 34..64` (`~1.70 mm` RMS, `~2.60 mm` max per refresh; `pre`'s upper tail up to `33.39 mm` occurs on stalled/unmoved chunks where `L_under` predicts a long horizon far ahead of `origin`), ruling out insufficient `pre` input energy as the cause of `pre`'s failure.

## 5. Collision Timing, Contact Telemetry & Pre-34 Misstep Audit

### First-Collision Timing & Contact Category Breakdown (`large` `n = 32` & `b0` `n = 16`)

| Arm & Slice | Total Col | `< 34` (`pre_34`) | `34–77` (`push`) | `78–88` (`retract`) | Before Grip | Same Tick | After Grip | No Grip | Pane vs Front Glass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `off` `large` | 15 | 4 | 10 | 1 | 5 | 0 | 9 | 1 | `12 pane / 3 front_glass` |
| `off` `bm` / `bp` | `10 / 5` | `1 / 3` | `8 / 2` | `1 / 0` | `0 / 5` | `0 / 0` | `9 / 0` | `1 / 0` | `10p,0fg / 2p,3fg` |
| `pre` `large` | 17 | 5 | 10 | 2 | 4 | 0 | 10 | 3 | `14 pane / 3 front_glass` |
| `pre` `bm` / `bp` | `12 / 5` | `2 / 3` | `8 / 2` | `2 / 0` | `0 / 4` | `0 / 0` | `10 / 0` | `2 / 1` | `12p,0fg / 2p,3fg` |
| **`post` `large`** | **12** | **4** | **8** | **0** | **1** | **0** | **7** | **4** | **`9 pane / 3 front_glass`** |
| **`post` `bm` / `bp`** | **`2 / 10`** | **`1 / 3`** | **`1 / 7`** | **`0 / 0`** | **`0 / 1`** | **`0 / 0`** | **`2 / 5`** | **`0 / 4`** | **`2p,0fg / 7p,3fg`** |
| `reverse` `large` | 18 | 4 | 14 | 0 | 5 | 1 | 9 | 3 | `15 pane / 3 front_glass` |
| `reverse` `bm` / `bp` | `13 / 5` | `1 / 3` | `12 / 2` | `0 / 0` | `0 / 5` | `1 / 0` | `9 / 0` | `3 / 0` | `13p,0fg / 2p,3fg` |
| All 4 Arms `b0` | 3 each | 3 each | 0 | 0 | `1–2` | 0 | 0 | `1–3` | `1–2p / 1–2fg` |

### `missteps_changed_before_34` Audit

- `post_minus_off` (`large`): `["C06bp", "C14bm"]` (`zero`: none). On **both** layouts, ALL 4 arms collide before tick 34 (`C06bp`: `off=31, pre=30, post=30, rev=31`; `C14bm`: `off=31, pre=31, post=32, rev=29`) — `±1–2` tick boundary jitter from symmetric RTX render variance, with **zero** clean-outcome flips (`clean = 0` across all 4 arms on both layouts).
- `pre_minus_off`: `C06bm` (`off=34, pre=33`, both `clean=0`), `C06bp` (`31` vs `30`), `C05b0` (`32` vs `33`, both `clean=0`). Zero pre-34 flips affected any win or loss.

### Kinematics, Clearance, Forces & Grip Retention (`bm`, `bp`, `b0`, Medians Across 16 Layouts)

| Group | Arm | `max_mm` med | `min_pane_clr` med | `peak_latF` med | `peak_handleF` med | `grip_steps` med | `grip_lost` (/16) | `max_ik_err` med |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `bm` | `off` | `138.00 mm` | `0.00 mm` | `5.34 N` | `3.83 N` | `35.5` | 8/16 | `0.014 mm` |
| `bm` | `pre` | `137.60 mm` | `-0.01 mm` | `6.52 N` | `2.47 N` | `25.5` | 7/16 | `0.014 mm` |
| `bm` | **`post`** | `126.70 mm` | **`9.28 mm`** | **`1.50 N`** | **`1.67 N`** | **`47.0`** | **2/16** | `0.014 mm` |
| `bm` | `reverse` | `138.00 mm` | `-0.05 mm` | `18.34 N` | `21.04 N` | `32.5` | 10/16 | `0.014 mm` |
| `bp` | `off` | `114.23 mm` | `2.49 mm` | `0.69 N` | `0.88 N` | `39.5` | 7/16 | `0.023 mm` |
| `bp` | `pre` | `117.44 mm` | `2.92 mm` | `0.49 N` | `0.88 N` | `39.0` | 5/16 | `0.023 mm` |
| `bp` | **`post`** | **`124.26 mm`** | **`0.22 mm`** | `0.65 N` | `0.87 N` | **`46.5`** | **1/16** | `0.022 mm` |
| `bp` | `reverse` | `55.52 mm` | `3.22 mm` | `0.55 N` | `0.84 N` | `17.0` | 15/16 | `0.021 mm` |
| `b0` | `off / pre / post / rev` | `129.2–131.1` | `4.35–4.46` | `0.11–0.13` | `0.77–0.90` | `47.0–47.5` | `0–2/16` | `0.014 mm` |

## 6. Why `post` Splits Sharply Across `bm` vs `bp` & Increases `never_gripped`

![Same-Anchor Paired Mechanism Comparison: C10](media/c_pair_C10_bm_bp_trajectories.png)

![Post-Scoring Multi-View Keyframes: C08bp](media/c_case_1_post_win_C08bp.png)

*(Post-scoring re-render parity on `C08bp`: `clean` matches `4/4` arms (`off=0, pre=0, post=1, reverse=0`), `max_mm` re-render vs scored: `off 77.43 vs 69.92`, `pre 79.36 vs 82.65`, `post 129.00 vs 129.23`, `reverse 37.62 vs 36.60`; zero collisions across all 4 arms in both runs.)*

### Concentration by Sign, Range, Quadrant & Yaw Magnitude (`post - off` on `large`)

| Stratification | Slice (`n`) | `off` | `pre` | `post` | `reverse` | `post - off` | Col (`off -> post`) | Never-Gripped (`off -> post`) |
|---|---|---:|---:|---:|---:|---:|---|---|
| **Sign** | `bm` (16) | 3 | 1 | **7** | 3 | **+4** (`W=6, D=2`) | **`10 -> 2` (-8)** | `4 -> 5` (+1) |
| **Sign** | `bp` (16) | 4 | 4 | **4** | 0 | **0** (`W=3, D=3`) | **`5 -> 10` (+5)** | **`0 -> 4` (+4)** |
| **Range** | `far` (16) | 1 | 1 | **5** | 0 | **+4** | `10 -> 7` (-3) | `3 -> 6` (+3) |
| **Range** | `near` (16) | 6 | 4 | **6** | 3 | **0** | `5 -> 5` (0) | `1 -> 3` (+2) |
| **Quadrant** | `+x+y` (8) | 0 | 0 | **4** | 0 | **+4** | `7 -> 4` (-3) | `0 -> 3` (+3) |
| **Quadrant** | `+x-y` (8) | 3 | 2 | **2** | 0 | **-1** | `5 -> 6` (+1) | `0 -> 1` (+1) |
| **Quadrant** | `-x+y` (8) | 2 | 2 | **2** | 1 | **0** | `1 -> 0` (-1) | `3 -> 3` (0) |
| **Quadrant** | `-x-y` (8) | 2 | 1 | **3** | 2 | **+1** | `2 -> 2` (0) | `1 -> 2` (+1) |
| **Yaw Mag** | `4.15°` (16) | 4 | 3 | **6** | 2 | **+2** | `8 -> 7` (-1) | `2 -> 6` (+4) |
| **Yaw Mag** | `4.80°` (16) | 3 | 2 | **5** | 1 | **+2** | `7 -> 5` (-2) | `2 -> 3` (+1) |

### Root-Cause Mechanism Diagnosis

1. **Strong, Concentrated Gain on `bm` (`+4/16`, `far` `+4/16`, `+x+y` `+4/8`)**: Under `bm` (`-yaw`), `off` drives the middle finger directly into the door pane (`10/16` pane collisions, `min_pane_clr_med = 0.00 mm`, `peak_latF_med = 5.34 N`). `post` steers along the rail, opening median middle-finger clearance to **`9.28 mm`**, cutting lateral force to **`1.50 N`**, eliminating `8/10` collisions (`10 -> 2`), and rescuing `6` previously collided layouts (`C01bm, C05bm, C09bm, C10bm, C13bm, C16bm`). The only 2 `bm` losses (`C03bm` short contact `29.5 mm`; `C04bm` no contact `0.0 mm`, verified reproducible on post-scoring re-render) occur when translating away from the pane at tick 34 causes the unrotated fingers to miss or slip off the handle.
2. **Exact Dual Trade-Off on `bp` (`0/16` net: `W=3, D=3`, Collisions `5 -> 10`)**: Under `bp` (`+yaw`), `post` solves the under-reach / slip problem — `reached >= 120 mm` jumps `7/16 -> 12/16`, `grip_lost` drops `7/16 -> 1/16`, and `C07bp, C08bp, C12bp` convert from `short_contact` to clean `success`. **However**, because `post` rotates ONLY wrist XYZ translation (and slightly overshoots at `K = +1.115`) while leaving wrist yaw `R_cmd` unrotated, steering toward the `-X` angled door pane shrinks `bp` median pane clearance from **`2.49 mm -> 0.22 mm`**, inducing **5 brand-new post-grip middle-finger pane collisions** (`C02bp` t=55, `C04bp` t=76, `C09bp` t=73, `C10bp` t=75, `C16bp` t=68) — canceling all 3 `bp` wins (`C02bp, C10bp, C16bp` were clean under `off`). `C10` (`C10bm` win + `C10bp` pane-clip loss, plotted above) directly demonstrates both halves on the same anchor.
3. **Why `never_gripped` Increased by `+5` (`4 -> 9` on `large`)**:
   - **4 of the +5 (`C01bp, C05bp, C06bp, C13bp`)** are `bp` layouts that ALREADY suffered early (`t = 30–34`) pre-grip collisions under `off` (`first_grip` was late at `t = 36, 76, 44, 70` after grazing the glass/pane). Under `post`, rotating inward at tick 34 keeps the hand wedged against the pane/front glass so the handle contact trigger is never reached (`first_grip = none`).
   - **1 of the +5 (`C04bm`)** is a clean `off` layout (`g = 34`, `138.0 mm`) where `post`'s `-4.15°` rotation at tick 34 shifts the palm away from the handle right before initial contact (`g = none`, `max = 0.0003 mm`).

## 7. Explicit Evaluation Against Pre-Registered Practical Filter

| Pre-Registered Criterion (`PROTOCOL.md` §C) | Threshold | Observed (`post` vs `off`) | Status |
|---|---|---|---|
| 1. `post - off` `large` clean SR net gain | `>= +4 / 32` (`+12.5 pp`) | **`+4 / 32`** (`11/32` vs `7/32`, `W=9, D=5`, `+12.50 pp`) | **MET** (at threshold) |
| 2. No collision increase on `large` | `collision_delta <= 0` | **`-3`** (`12/32` vs `15/32`, though `bm -8` / `bp +5`) | **MET** (net, asymmetric) |
| 3. No `never_gripped` increase on `large` | `never_gripped_delta <= 0` | **`+5`** (`9/32` vs `4/32`: `bm +1`, `bp +4`) | **FAIL** |
| 4. Zero-angle (`b0`) clean loss bound | `D_zero <= 1 / 16` | **`0 / 16`** (`12/16` vs `12/16`, `W=0, D=0`) | **MET** |
| 5. Outperform `pre` and `reverse` on `large` | `post > pre` and `post > reverse` | **`11/32` vs `5/32` (`+6`) and `3/32` (`+8`)** | **MET** |

### Candid Scientific & Engineering Verdict

- **Mechanism Confirmed**: Combined with Stage P's offline flow probing (`g_8 = 0.046` for `turn`, `0.011` for `project05`), Stage C decisively proves that **direction correction must be applied as a post-Base execution constraint, not a pre-Base prior edit**: `post` turns `palm K` from `-0.016` to `+1.115` (`7.2x` cross-rail error drop), beats `off` (`+4/32`), `pre` (`+6/32`), and `reverse` (`+8/32`), and preserves `b0` with zero losses.
- **Practical Filter NOT Fully Passed**: Because `post` **fails the `never_gripped_delta <= 0` gate (`+5`)** and its clean-SR net gain (`+4/32`) is entirely concentrated in `bm` (`+4/16`), `far` (`+4/16`), and `+x+y` (`+4/8`) while `bp` incurs `+5` new mid/late-push pane collisions (`5 -> 10`), pure post-Base XYZ-only rotation with unrotated wrist pose `R_cmd` and fixed tick-34 activation is **not yet ready as a standalone deployment fix**.
- **Clear Next Diagnostic Directions (No Auto-Expansion Performed)**:
  1. **Wrist orientation coupling (`Rz(theta) @ R_cmd`) + gain calibration (`K ≈ 1.00` instead of `1.115`)**: Directly addresses the 5 new `bp` middle-finger pane collisions where fingers remained tilted toward the pane during `+yaw` translation.
  2. **Grip-gated or contact-aware onset (instead of blind `t = 34` rotation)** plus **pre-34 approach alignment**: Directly addresses the `+5` `never_gripped` regressions (`C04bm` + 4 early-collided `bp` layouts) and the `4` `pre_34` collisions that push-window rotation cannot fix.
  3. **Safety reminder**: `reverse` and this unvalidated pure-XYZ `post` rule remain strictly simulation-only and must NOT be run on hardware.
