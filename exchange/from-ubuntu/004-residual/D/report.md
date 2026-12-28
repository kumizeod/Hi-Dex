# Stage D Report: Timing-Window Ablation of Frozen Legacy R1 on U1 (`L_under`)

**Task**: `004-residual` / Stage `D` (`D/`)
**Locked Track**: `under-proto01__base-3facdb7d__u1-94679413`
**Upstream (`U1`)**: `L_under_proto01_alpha1_94679413` (corner-11 replan ticks `[0, 10, 12, 20, 24, 34, 44, 54, 64, 74, 78]`)
**Frozen Base**: `base_dexs0_v2_under_proto01_ep120_3facdb7d`
**Frozen Legacy Residual (`R1`)**: `R1_ablation_warm_v1_80679453` (`v1`, 16×39 proprioceptive history, deterministic `tanh(mean)`, zero retraining)
**Official Verifier**: `paired04.py diag` -> **EXIT 0** (`result.json`, 80/80 scored rows validated)

---

## 1. Executive Summary & Headline Contrasts

Stage D tests whether the `-37.5 pp` (`0` wins, `6` losses) negative transfer of frozen legacy `R1` under `U1` (`L_under`) originates primarily from **early approach (`t = 0..23`)**, **slide execution (`t = 24..77`)**, or **retraction (`t = 78..88`)**, using `paired04.enabled(residual, tick)` strictly before pose composition and IK while updating the 16×39 history identically on every tick.

> **Terminology note (`PROTOCOL.md` §D)**: Tick `24` is the script phase boundary (`open_approach` -> `open_shield`), **not** handle-contact onset (`first_grip` occurs at `t = 30..39` across clean episodes). Therefore `late` (`24..88`) and `slide` (`24..77`) are script-phase windows, not "post-contact" policies.

### Arm-Level Outcomes (`N = 16` layouts, `r01..r16`, `U1 = L_under`)

| Arm | Active Window | `active_ticks` | Clean (`N=16`) | Clean SR | Collisions | Reached ≥120 mm | `by_event` Breakdown | Mean Peak Lat Force (N) | Mean Min Pane Clr (mm) |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| `U1/off` | none | 0 | **7 / 16** | **43.75%** | 7 | 14 | 7 clean, 5 bad_after, 2 bad_before, 2 short | 2.85 | 2.170 |
| `U1/R1` | `0..88` | 89 | **1 / 16** | **6.25%** | 13 | 12 | 1 clean, 7 bad_after, 4 bad_before, 2 bad_no_grip, 2 short | 32.81 | 1.010 |
| `U1/early` | `0..23` | 24 | **2 / 16** | **12.50%** | 11 | 13 | 2 clean, 5 bad_after, 6 bad_before, 3 short | 27.43 | 1.277 |
| `U1/late` | `24..88` | 65 | **6 / 16** | **37.50%** | 7 | 12 | 6 clean, 4 bad_after, 3 bad_before, 3 short | 1.89 | 1.458 |
| `U1/slide` | `24..77` | 54 | **6 / 16** | **37.50%** | 7 | 13 | 6 clean, 4 bad_after, 3 bad_before, 3 short | 2.01 | 1.357 |

### Official Paired Contrasts (`result.json`, `B minus A`)

| Contrast (`B minus A`) | Before -> After | `W` | `D` | Net (pp) | Rescue Rate | Loss Rate | Collision Δ | Wins | Losses | Net by Block (`b1,b2,b3,b4`) |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|
| **`U1/R1 minus U1/off`** | 7 -> 1 | 0 | 6 | **−37.50** | 0.00 | 0.857 | **+6** | `[]` | `r01, r05, r06, r09, r13, r14` | `-1, -2, -1, -2` |
| **`U1/early minus U1/off`** | 7 -> 2 | 0 | 5 | **−31.25** | 0.00 | 0.714 | **+4** | `[]` | `r01, r05, r06, r10, r13` | `-1, -2, -1, -1` |
| **`U1/late minus U1/R1`** | 1 -> 6 | 6 | 1 | **+31.25** | 0.40 | 1.000 | **−6** | `r01, r05, r06, r09, r13, r14` | `r10` | `+1, +2, 0, +2` |
| **`U1/late minus U1/off`** | 7 -> 6 | 0 | 1 | **−6.25** | 0.00 | 0.143 | **0** | `[]` | `r10` | `0, 0, -1, 0` |
| **`U1/slide minus U1/late`** | 6 -> 6 | 0 | 0 | **0.00** | 0.00 | 0.000 | **0** | `[]` | `[]` | `0, 0, 0, 0` |
| **`U1/slide minus U1/off`** | 7 -> 6 | 0 | 1 | **−6.25** | 0.00 | 0.143 | **0** | `[]` | `r10` | `0, 0, -1, 0` |

### Core Diagnostic Conclusions
1. **Early approach (`t = 0..23`) alone reproduces almost the entire negative transfer**: Enabling `R1` **only** on ticks `0..23` (`early`, then strictly zero for `24..88`) still causes **5 losses** (`−31.25 pp`, `+4` collisions), reproducing **both** Type-A `front_glass` crashes (`r01`, `r06`) and slide-phase pane scrapes (`r05`, `r13`), plus nudging `r10` to `119.57 mm`.
2. **Disabling `R1` during `t = 0..23` (`late` and `slide`) eliminates all 6 collision losses**: `U1/late minus U1/R1` achieves **+31.25 pp (`W=6, D=1`, collision Δ = −6)**, recovering all 6 layouts that `R1` broke (`r01, r05, r06, r09, r13, r14`) and reducing mean peak lateral contact force from `32.81 N` -> `1.89 N`.
3. **Retract-window gating (`slide` vs `late`) is neutral (`0.00 pp`, `W=0, D=0`)**: `r09`'s `t=82` retract-phase pane collision under full `R1` is already eliminated by `late` alone (`min_clr = 2.97 mm` vs `0.002 mm` under `R1`), showing that `r09`'s retract failure was driven primarily by accumulated slide lag (`−17.55 mm` in Y at `t=77` under `R1` vs `−8.98 mm` under `late`), not solely by retract-window residual commands.
4. **Zero rescues against `U1/off` across all timing windows (`W = 0`)**: No timing window rescues any of the 9 layouts where `U1/off` already fails (`r02, r03, r04, r07, r08, r11, r12, r15, r16`). Moreover, `late` and `slide` still lose `r10` to collision-free slight under-opening (`115.7 / 117.0 mm` vs `122.8 mm` under `off`). Thus `U1/off` remains the strongest baseline prior to matched retraining (Stage T/E).

![Stage D Timing-Window Ablation Overview](media/d_summary_timing_ablation.png)

---

## 2. Protocol Compliance, 003 Reproduction Audit & Pre-Activation Equivalence

### 2.1 Execution & Integrity Audit
- **Environment & Determinism Controls**: Single worker, `batch=1`, 20 Hz control / 240 Hz physics (`substeps=12`), 89 steps (`0..88`), shared nominal physics (`mu_s=0.85, mu_d=0.40, damp=0.95`, clean `under-proto01` depth, `q_preobs=None`), deterministic per-`(layout_idx, step_i)` Rectified Flow noise (`seed = 600000 + layout_idx * 1000 + step_i`).
- **No Video Overhead During Scoring**: All 80 scored rollouts ran with `record_video=False`. Post-scoring visual re-renders (`r06`, `r09`, `r02`) were executed strictly afterward in the same session.
- **Masking & Numerical Hygiene**: Imported `HEAD, enabled` directly from `paired04.py`. Verified `active_ticks = {0, 89, 24, 65, 54}` and `non_finite_count = 0` across all 80 scored rollouts (peak VRAM `4874 / 32607 MiB`, total runtime `1634.2 s`).
- **Stage F World-Frame Reference Capture**: During Stage D's scored `U1/off` rollouts (16 layouts × 11 replan ticks × 40 steps) and 8 dev layouts (`dev01..dev08`), all 40-step World-frame coarse references, anchor poses `(p_replan, R_replan)`, 3-point knots `y_3x6`, `skill_id`, and `valid_mask` were archived locally. Forward/inverse rotation round-trip verification error:
  - `r01..r16`: `max |R_rt - R_world_exact| = 2.00e-09`, `max |R_rt - R_world_from_prior| = 0.0`, `max |prior_rt - prior_sent| = 0.0`.
  - `dev01..dev08`: `max |R_rt - R_world_exact| = 7.31e-09`, `max |R_rt - R_world_from_prior| = 0.0`, `max |prior_rt - prior_sent| = 0.0`.

### 2.2 Reproduction Audit vs 003 Archive (`U1/off` and `U1/R1`)

| Arm | `clean` Match | `collision` Match | `first_bad_pair` Match | `first_grip` Exact Match | `first_bad` Exact Match | Median `|Δmax_mm|` | Mean `|Δmax_mm|` | Max `|Δmax_mm|` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`U1/off`** | **16 / 16** | **16 / 16** | **16 / 16** | 12 / 16 (max Δ 3 ticks) | 10 / 16 (max Δ 6 ticks) | **0.40 mm** | 1.16 mm | 6.56 mm (`r11`) |
| **`U1/R1`** | **16 / 16** | **16 / 16** | **16 / 16** | 12 / 16 (max Δ 21 ticks*) | 10 / 16 (max Δ 8 ticks) | **0.48 mm** | 2.54 mm | 14.26 mm (`r01`) |

*\*On `r01` (`U1/R1`), both 003 and Stage D crash into `front_glass` at exact tick `t=33` (`clean=0, col=1`); in Stage D a late tangential brush touches the handle at `t=84` (`r03`: late brush at `t=66` vs `45` after `front_glass` crash at `t=35`).*

<details>
<summary>Full 16-Layout 003 Reproduction Diff Table (`U1/off` and `U1/R1`)</summary>

| Layout | Arm | 003 Clean | D Clean | 003 Col | D Col | 003 `max_mm` | D `max_mm` | Δ `max_mm` | 003 `grip` | D `grip` | 003 `bad` | D `bad` | `first_bad_pair` Match |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `r01` | `off` | 1 | 1 | 0 | 0 | 133.90 | 133.53 | −0.38 | 31 | 31 | none | none | exact (`none`) |
| `r02` | `off` | 0 | 0 | 1 | 1 | 130.36 | 131.02 | +0.66 | 30 | 30 | 29 | 35 | exact (`pane`) |
| `r03` | `off` | 0 | 0 | 1 | 1 | 127.60 | 129.67 | +2.07 | 44 | 45 | 32 | 32 | exact (`pane`) |
| `r04` | `off` | 0 | 0 | 1 | 1 | 129.60 | 129.94 | +0.34 | 40 | 37 | 29 | 30 | exact (`pane`) |
| `r05` | `off` | 1 | 1 | 0 | 0 | 126.59 | 127.23 | +0.63 | 36 | 35 | none | none | exact (`none`) |
| `r06` | `off` | 1 | 1 | 0 | 0 | 131.34 | 130.92 | −0.43 | 33 | 33 | none | none | exact (`none`) |
| `r07` | `off` | 0 | 0 | 1 | 1 | 138.00 | 133.68 | −4.32 | 33 | 33 | 73 | 72 | exact (`pane`) |
| `r08` | `off` | 0 | 0 | 1 | 1 | 136.49 | 136.71 | +0.22 | 32 | 32 | 61 | 58 | exact (`pane`) |
| `r09` | `off` | 1 | 1 | 0 | 0 | 126.55 | 126.02 | −0.54 | 35 | 36 | none | none | exact (`none`) |
| `r10` | `off` | 1 | 1 | 0 | 0 | 123.08 | 122.81 | −0.27 | 35 | 35 | none | none | exact (`none`) |
| `r11` | `off` | 0 | 0 | 0 | 0 | 100.00 | 93.45 | −6.56 | 36 | 36 | none | none | exact (`none`) |
| `r12` | `off` | 0 | 0 | 0 | 0 | 77.05 | 75.48 | −1.57 | 36 | 36 | none | none | exact (`none`) |
| `r13` | `off` | 1 | 1 | 0 | 0 | 130.73 | 130.96 | +0.23 | 33 | 33 | none | none | exact (`none`) |
| `r14` | `off` | 1 | 1 | 0 | 0 | 138.00 | 138.00 | 0.00 | 31 | 31 | none | none | exact (`none`) |
| `r15` | `off` | 0 | 0 | 1 | 1 | 137.63 | 138.00 | +0.37 | 32 | 32 | 69 | 67 | exact (`pane`) |
| `r16` | `off` | 0 | 0 | 1 | 1 | 138.00 | 138.00 | 0.00 | 30 | 30 | 64 | 67 | exact (`pane`) |
| `r01` | `R1` | 0 | 0 | 1 | 1 | 117.78 | 132.04 | +14.26 | none | 84 | 33 | 33 | exact (`front_glass`) |
| `r02` | `R1` | 0 | 0 | 1 | 1 | 132.82 | 138.00 | +5.18 | 41 | 42 | 32 | 31 | exact (`front_glass`) |
| `r03` | `R1` | 0 | 0 | 1 | 1 | 124.28 | 117.71 | −6.57 | 45 | 66 | 35 | 35 | exact (`front_glass`) |
| `r04` | `R1` | 0 | 0 | 1 | 1 | 124.62 | 130.35 | +5.73 | 43 | 43 | 32 | 32 | exact (`front_glass`) |
| `r05` | `R1` | 0 | 0 | 1 | 1 | 138.00 | 138.00 | 0.00 | 39 | 39 | 57 | 64 | exact (`pane`) |
| `r06` | `R1` | 0 | 0 | 1 | 1 | 98.68 | 99.67 | +0.99 | none | none | 35 | 35 | exact (`front_glass`) |
| `r07` | `R1` | 0 | 0 | 1 | 1 | 138.00 | 138.00 | 0.00 | 37 | 37 | 61 | 58 | exact (`pane`) |
| `r08` | `R1` | 0 | 0 | 1 | 1 | 138.00 | 137.64 | −0.36 | none | none | 35 | 35 | exact (`front_glass`) |
| `r09` | `R1` | 0 | 0 | 1 | 1 | 132.57 | 132.71 | +0.15 | 39 | 39 | 82 | 82 | exact (`pane`) |
| `r10` | `R1` | 1 | 1 | 0 | 0 | 123.49 | 124.10 | +0.61 | 39 | 38 | none | none | exact (`none`) |
| `r11` | `R1` | 0 | 0 | 0 | 0 | 105.18 | 106.97 | +1.79 | 39 | 39 | none | none | exact (`none`) |
| `r12` | `R1` | 0 | 0 | 0 | 0 | 104.76 | 104.59 | −0.16 | 39 | 39 | none | none | exact (`none`) |
| `r13` | `R1` | 0 | 0 | 1 | 1 | 133.11 | 138.00 | +4.89 | 37 | 37 | 54 | 55 | exact (`pane`) |
| `r14` | `R1` | 0 | 0 | 1 | 1 | 138.00 | 138.00 | 0.00 | 34 | 34 | 74 | 66 | exact (`pane`) |
| `r15` | `R1` | 0 | 0 | 1 | 1 | 138.00 | 138.00 | 0.00 | 36 | 36 | 53 | 53 | exact (`pane`) |
| `r16` | `R1` | 0 | 0 | 1 | 1 | 138.00 | 138.00 | 0.00 | 33 | 33 | 63 | 65 | exact (`pane`) |

</details>

### 2.3 Pre-Activation Trajectory Equivalence (`t = 0..23`) & Reproducibility Noise Floor

Before the first active tick of `late` and `slide` (`t = 24`), the applied residual command is **identically zero** (`max |a_res| = 0.000000` across all 16 layouts × 24 ticks). Yet comparing two live closed-loop `U1` episodes reveals a small, measurable simulator reproduction floor:

| Comparison | Window | `max |Δa_res|` | `t=0` Palm Mean / Max (mm) | `t=0` Ref Mean / Max (mm) | Window Palm Mean (mm) | Window Palm Max (mm) | Window Door Max (mm) |
|---|---|---:|---:|---:|---:|---:|---:|
| **`late` vs `off`** | `0..23` | `0.000000` | `0.021 / 0.068` | `0.101 / 0.239` | **0.436** | **1.847** (`r01`) | 0.025 |
| **`slide` vs `off`** | `0..23` | `0.000000` | `0.022 / 0.060` | `0.084 / 0.211` | **0.374** | **1.280** (`r05`) | 0.079 |
| **`early` vs `R1`** | `0..23` | `0.000` (`t=0`), `≤0.017` | `0.016 / 0.029` | `0.083 / 0.178` | **0.283** | **1.506** (`r06`) | 0.062 |
| **`slide` vs `late`** | `0..77` | `0.000` (`0..23`) | `0.019 / 0.047` | `0.058 / 0.138` | **0.654** | **3.864** | 4.473 |

**Root Cause of the ~0.4 mm Live Reproducibility Floor**: Even at `t = 0` before any control step executes, Isaac Sim 5.1's RTX camera rendering (sub-LSB RGB/depth pixel jitter across resets) and PhysX `settle_steps=24` sub-micron velocity noise (`~1e-6` rad/m) perturb `L_under`'s 384D visual projection by `~0.10 mm` on step 0 (`~0.8–1.0 mm` at step 10), which compounds slightly across the 4 approach replans (`t = 0, 10, 12, 20`) to a mean of `0.37–0.44 mm` (`max 1.28–1.85 mm`) by `t = 23`. Importantly:
- This `~0.4 mm` noise floor is **10×–25× smaller** than the `R1` early-approach drift signal (`−9.5 mm` in X on `r01/r06`, `−16 to −23 mm` in Y across the slide).
- It explains why Stage D matches 003 on **16/16** `clean`, `collision`, and `first_bad_pair` labels for both `off` and `R1`, while individual near-boundary contact ticks (`r02` off `t=29` vs `35`, `r09` R1 post-scoring video replay) can vary by a few ticks or `~0.4–1.8 mm` in trajectory — reinforcing both the `record_video=False` scoring rule and Stage F's need to measure its dev-set equivalence tolerance explicitly.

---

## 3. Stratified Rescue & Loss Analysis (by `U1/off` Failure Type & Regime)

| `U1/off` Failure Stratum | `n` | `off` Clean | `R1` Clean (Col) | `early` Clean (Col) | `late` Clean (Col) | `slide` Clean (Col) | Layouts |
|---|---:|---:|---:|---:|---:|---:|---|
| **`clean`** | 7 | **7** | 1 (6 col) | 2 (4 col, 1 short) | **6** (0 col, 1 short) | **6** (0 col, 1 short) | `r01, r05, r06, r09, r10, r13, r14` |
| **`bad_after_grip`** | 5 | 0 | 0 (5 col) | 0 (5 col) | 0 (5 col) | 0 (5 col) | `r02, r07, r08, r15, r16` |
| **`bad_before_grip`** | 2 | 0 | 0 (2 col) | 0 (2 col) | 0 (2 col) | 0 (2 col) | `r03, r04` |
| **`short_no_collision`** | 2 | 0 | 0 (0 col) | 0 (0 col) | 0 (0 col) | 0 (0 col) | `r11, r12` |
| **Total** | **16** | **7** | **1 (13 col)** | **2 (11 col)** | **6 (7 col)** | **6 (7 col)** | `r01..r16` |

- **By Regime (`normal / shift / yaw / shift_yaw`, `n=4` each)**:
  - `off`: `4/4, 3/4, 0/4, 0/4`
  - `R1`: `0/4, 1/4, 0/4, 0/4`
  - `early`: `1/4, 1/4, 0/4, 0/4`
  - `late` & `slide`: `4/4, 2/4, 0/4, 0/4` (100% recovery on `normal`; loses only `r10` in `shift` to `115.7/117.0 mm` short opening).

---

## 4. Focused Case Studies

### 4.1 `r01` & `r06` — Type-A `front_glass` Loss (`t = 20..24` Dive)
- Under both **`R1` (`0..88`)** and **`early` (`0..23`)**, the small inward/lagging residual applied during `t = 0..19` (`ΔY ≈ −3.2 mm` at `t=20`) triggers a catastrophic inward dive immediately after the `t = 20` `U1` replan: mean wrist X drift (`arm − off`) plunges from **`+0.76 / +1.43 mm` at `t = 20`** to **`−7.32 / −6.09 mm` at `t = 23`** and **`−9.48 / −7.97 mm` at `t = 24`**, causing `front_glass` crashes at `t = 33` (`r01`, peak lateral force `75.9 / 72.8 N`) and `t = 35 / 34` (`r06`, `43.2 / 70.5 N`).
- Notice that in `early`, `R1` is **completely OFF from `t = 24..88`**, yet the `−8.0 mm` inward offset already locked in by `t = 24` is irreversible — proving the damage occurs during `t = 0..23` (and specifically through the `t = 20` replan transition, which Stage F will directly isolate).
- Under **`late` (`24..88`)** and **`slide` (`24..77`)**, wrist X drift remains near zero (`+0.84 / +0.58 mm` at `t=24`, `+0.04 / −0.33 mm` at `t=77`), and **both `r01` (`126.8 / 128.0 mm`) and `r06` (`123.1 / 122.9 mm`) succeed cleanly** with `0` collisions and peak lateral force `≤ 0.12 N`.

![Case Study r06 Timing Ablation](media/d_case_r06_timing.png)
*Compact 5-arm comparison video: [d_r06_timing_clip.mp4](media/d_r06_timing_clip.mp4) (preview: [d_r06_timing_clip_preview.jpg](media/d_r06_timing_clip_preview.jpg)).*

### 4.2 `r05`, `r13`, `r14` — Slide-Phase `right_door/pane` Losses
- Under full `R1`, all three suffer slide-phase pane scrapes (`r05` `PN@64`, `r13` `PN@55`, `r14` `PN@66`) as `-Y` slide lag compounds to **`−15.97 mm`** by `t = 77` (`ΔX = −3.02 mm`).
- Under **`early` (`0..23`)**, the initial `−4.8 mm` lag at `t = 24` alone is enough to break **`r05` (`PN@69`)** and **`r13` (`PN@74`)**, while `r14` barely survives (`133.3 mm`, `min_clr = 0.82 mm`).
- Under **`late`** and **`slide`**, removing early approach drift cuts `t=77` `-Y` lag to `−10.05 / −10.88 mm` and keeps `ΔX` near `−0.78 mm`; **all three (`r05, r13, r14`) are 100% clean** under both `late` and `slide`!

### 4.3 `r09` — Retract-Phase (`t = 82`) Pane Loss
- Under `R1`, `r09` stays collision-free during the entire slide (`t = 0..77`), but accumulates **`−17.55 mm` of `-Y` lag** by `t = 77` (door open only `102.8 mm` vs `123.4 mm` under `off`) and scrapes `right_door/pane` at **`t = 82`** (`min_clr = 0.002 mm`, matching 003's exact `first_bad = 82`).
- Turning off `0..23` alone (`late`) cuts `t=77` lag to `−8.98 mm` and rescues `r09` cleanly (`123.92 mm`, `min_clr = 2.97 mm`, `0` collisions); turning off `78..88` as well (`slide`) also succeeds cleanly (`124.97 mm`, `min_clr = 2.14 mm`, `0` collisions), and `early` also succeeds (`121.75 mm`, `min_clr = 4.13 mm`). Thus `r09`'s `t=82` loss requires **both** approach-induced lag and slide-phase compounding rather than retract-window residuals alone.
- *(Post-scoring render note: on `r09` `U1/R1`, the knife-edge `min_clr = 0.002 mm` trajectory cleared the pane in the extra-flush video replay (`vid_clean=1`), whereas both 003 and Stage D's scored `record_video=False` rollouts reproduced `PN@82` identically. All curves and headers in the figure below reflect the scored traces.)*

![Case Study r09 Retract Analysis](media/d_case_r09_retract.png)

### 4.4 `r11` & `r12` — No-Collision Under-Opening (`short_no_collision`)
- Both layouts (`b3`, large `+4.8°` yaw) open without any collision under every arm (`0` collisions in all 10 rollouts), but lose handle contact (`grip_lost_tick = 71 / 66` under `off`) and fall short of `120 mm`:
  - `r11`: `off = 93.45 mm`, `early = 95.32 mm`, `R1 = 106.97 mm`, **`late = 110.90 mm`**, **`slide = 111.60 mm`** (`+18.1 mm` over `off`, zero collisions, `grip_lost_tick = none`).
  - `r12`: `off = 75.48 mm`, `early = 93.81 mm`, `late = 95.50 mm`, `slide = 95.98 mm`, **`R1 = 104.59 mm`** (`+29.1 mm` over `off`, zero collisions).
- Interestingly, legacy `R1`'s slide-phase action **consistently improves door opening by `+17..+29 mm`** on these high-yaw layouts without causing collisions, yet not enough to cross the `120 mm` strict threshold.

### 4.5 `r10` — The Lone Surviving `R1` Layout (Collision-Free Under-Opening Under `late`/`slide`)
- `r10` (`b3/shift`, `−16.0, +15.5 mm`, `+0.7°`) is the only layout clean under both `off` (`122.81 mm`) and full `R1` (`124.10 mm`).
- Under `early`, `late`, and `slide`, `r10` remains **100% collision-free** (`min_clr = 7.33 / 5.99 / 6.17 mm`, peak lateral force `≤ 0.15 N`), but `max_mm` dips just below `120 mm`: **`119.57 mm` (`early`), `115.73 mm` (`late`), `117.04 mm` (`slide`)**. Because `late`/`slide` introduce `−7.1 to −7.7 mm` of slide-phase `-Y` lag without `R1`'s slightly stronger late push on `r10`, `r10` becomes the sole `D=1` loss of `late` and `slide` relative to `off`.

### 4.6 `r02`, `r03`, `r04` — Early Pane / `bad_before_grip` Block (`b1`)
- In 003, `r02`, `r03`, `r04` all exhibited `bad_before_grip` under `U1/off` (`r02`: `bad=29<grip=30`; `r03`: `bad=32<grip=44`; `r04`: `bad=29<grip=40`). In Stage D's fresh scored `U1/off`, `r03` (`bad=32<grip=45`) and `r04` (`bad=30<grip=37`) remain `bad_before_grip`, while `r02` shifts slightly from `bad=29` to `bad=35` (`grip=30`, gentle pane graze `peak_lat_force = 0.28 N`) and reverts to `bad=29` under `late`/`slide`.
- **No timing window rescues `r02`, `r03`, or `r04`**:
  - `late` and `slide` preserve the same early gentle pane graze (`t = 29..32`, `1.0–2.3 N`) because the approach path before `t = 24` already places the middle finger on the pane boundary.
  - `R1` and `early` make all three **dramatically worse**, converting gentle pane grazes (`0.3–0.9 N`) into hard **`front_glass` collisions** at `t = 31..35` (`60–76 N` peak lateral force!).

![Case Study r02 Early Pane/Glass Failure](media/d_case_r02_bad_before_grip.png)

---

## 5. Full 16-Layout × 5-Arm Breakdown (`r01..r16`)

| Layout | Block / Regime | `off` (`max_mm` / ev) | `R1` (`0..88`) | `early` (`0..23`) | `late` (`24..88`) | `slide` (`24..77`) |
|---|---|---|---:|---:|---:|---:|
| **`r01`** | `b1 / normal` | **CLEAN 133.5** (`g=31`) | FG@33 (`132.0, g=84`) | FG@33 (`138.0, g=41`) | **CLEAN 126.8** (`g=32`) | **CLEAN 128.0** (`g=31`) |
| **`r02`** | `b1 / shift` | PN@35 (`131.0, g=30`) | FG@31 (`138.0, g=42`) | FG@31 (`130.7, g=40`) | PN@29 (`131.1, g=73`) | PN@29 (`131.4, g=78`) |
| **`r03`** | `b1 / yaw` | PN@32 (`129.7, g=45`) | FG@35 (`117.7, g=66`) | FG@34 (`127.9, g=42`) | PN@32 (`118.8, g=53`) | PN@32 (`120.7, g=56`) |
| **`r04`** | `b1 / shift_yaw` | PN@30 (`129.9, g=37`) | FG@32 (`130.3, g=43`) | FG@32 (`128.5, g=39`) | PN@30 (`125.3, g=42`) | PN@30 (`126.0, g=43`) |
| **`r05`** | `b2 / normal` | **CLEAN 127.2** (`g=35`) | PN@64 (`138.0, g=39`) | PN@69 (`132.8, g=38`) | **CLEAN 130.1** (`g=36`) | **CLEAN 132.0** (`g=36`) |
| **`r06`** | `b2 / shift` | **CLEAN 130.9** (`g=33`) | FG@35 (`99.7, g=none`) | FG@34 (`137.9, g=84`) | **CLEAN 123.1** (`g=34`) | **CLEAN 122.9** (`g=34`) |
| **`r07`** | `b2 / yaw` | PN@72 (`133.7, g=33`) | PN@58 (`138.0, g=37`) | PN@64 (`138.0, g=36`) | PN@68 (`135.6, g=34`) | PN@71 (`138.0, g=33`) |
| **`r08`** | `b2 / shift_yaw` | PN@58 (`136.7, g=32`) | FG@35 (`137.6, g=none`) | FG@35 (`138.0, g=41`) | PN@59 (`138.0, g=33`) | PN@55 (`138.0, g=33`) |
| **`r09`** | `b3 / normal` | **CLEAN 126.0** (`g=36`) | PN@82 (`132.7, g=39`) | **CLEAN 121.8** (`g=38`) | **CLEAN 123.9** (`g=36`) | **CLEAN 125.0** (`g=36`) |
| **`r10`** | `b3 / shift` | **CLEAN 122.8** (`g=35`) | **CLEAN 124.1** (`g=38`) | SHORT `119.6` (`g=37`) | SHORT `115.7` (`g=36`) | SHORT `117.0` (`g=36`) |
| **`r11`** | `b3 / yaw` | SHORT `93.4` (`g=36`) | SHORT `107.0` (`g=39`) | SHORT `95.3` (`g=38`) | SHORT `110.9` (`g=37`) | SHORT `111.6` (`g=37`) |
| **`r12`** | `b3 / shift_yaw` | SHORT `75.5` (`g=36`) | SHORT `104.6` (`g=39`) | SHORT `93.8` (`g=38`) | SHORT `95.5` (`g=37`) | SHORT `96.0` (`g=37`) |
| **`r13`** | `b4 / normal` | **CLEAN 131.0** (`g=33`) | PN@55 (`138.0, g=37`) | PN@74 (`129.5, g=36`) | **CLEAN 125.8** (`g=33`) | **CLEAN 126.8** (`g=33`) |
| **`r14`** | `b4 / shift` | **CLEAN 138.0** (`g=31`) | PN@66 (`138.0, g=34`) | **CLEAN 133.3** (`g=33`) | **CLEAN 134.0** (`g=31`) | **CLEAN 137.3** (`g=31`) |
| **`r15`** | `b4 / yaw` | PN@67 (`138.0, g=32`) | PN@53 (`138.0, g=36`) | PN@57 (`138.0, g=35`) | PN@65 (`138.0, g=32`) | PN@67 (`138.0, g=32`) |
| **`r16`** | `b4 / shift_yaw` | PN@67 (`138.0, g=30`) | PN@65 (`138.0, g=33`) | PN@67 (`138.0, g=32`) | PN@64 (`138.0, g=30`) | PN@62 (`138.0, g=30`) |

*Legend: `FG@t` = `front_glass` collision at tick `t`; `PN@t` = `right_door/pane` collision at tick `t`; `SHORT` = no collision, `max_mm < 120`; `g` = `first_grip` tick.*

---

## 6. Stage D Deliverables & Next-Stage Handoff

- **Deliverables in `D/`**:
  - `rollouts.csv` (80 rows, exact 26 columns `paired04.HEAD`, LF)
  - `result.json` (official `paired04.py diag` output, exit `0`)
  - `events.csv` (80 rows, full contact/clearance/force/residual/IK telemetry, LF)
  - `trace.csv` (1,815 rows aligned across all 16 layouts × 5 arms on all required ticks + event ±1 ticks, 259.6 KB, LF)
  - `media/` (822.7 KB total < 1.2 MB budget): `d_summary_timing_ablation.png`, `d_case_r06_timing.png`, `d_case_r09_retract.png`, `d_case_r02_bad_before_grip.png`, `d_r06_timing_clip.mp4`, `d_r06_timing_clip_preview.jpg`
- **Handoff to Stage F**: Exact 40-step World-frame coarse reference archives from Stage D's scored `U1/off` rollouts (`r01..r16`) and dev layouts (`dev01..dev08`) are saved and rotation round-trip verified (`≤ 7.3e-09`), ready to test whether freezing upstream world-frame replanning eliminates the `t = 20 -> 24` inward dive and negative transfer.
