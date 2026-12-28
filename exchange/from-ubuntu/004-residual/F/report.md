# Stage F Report: Frozen-World-Reference Upstream Replay Diagnostic (`off_world_replay`)

**Task**: `004-residual` / Stage `F` (`F/`)
**Locked Track**: `under-proto01__base-3facdb7d__u1-94679413`
**Reference Source (`reference_source`)**: `off_world_replay` (exact 40-step world-frame coarse references captured from Stage D scored `U1/off` rollouts across all 11 U1 replan ticks `[0, 10, 12, 20, 24, 34, 44, 54, 64, 74, 78]`)
**Frozen Base**: `base_dexs0_v2_under_proto01_ep120_3facdb7d`
**Frozen Legacy Residual (`R1`)**: `R1_ablation_warm_v1_80679453` (`v1`, 16×39 proprioceptive history, deterministic `tanh(mean)`)
**Official Verifier**: `paired04.py replay` -> **EXIT 0** (`result.json`, 32/32 scored rows validated)
**Scope Notice (`PROTOCOL.md` §F)**: Frozen-world-reference replay is strictly a **simulation diagnostic**, not a deployable policy or training data source.

---

## 1. Executive Summary & Headline Findings

Stage F tests the mechanistic hypothesis raised by Stage D: **is legacy `R1`'s early approach deviation amplified into catastrophic collisions through closed-loop upstream `U1` (`L_under`) replanning?**

To isolate upstream replanning without freezing any downstream component, we replayed the exact world-frame 40-step coarse trajectories recorded from Stage D's live `U1/off` rollouts at all 11 U1 replan ticks, re-expressing each world reference into the current live palm/anchor frame `(p_now, R_now)` for `Base_under` while keeping local `under-proto01` depth, proprioceptive history `16×39`, `Base_under`, `R1`, URDF hand clipping, differential IK, and 240 Hz PhysX **100% live**. A shadow live `L_under` model was evaluated at every replan tick strictly for diagnostic logging (never overwriting the replayed reference).

### Live U1 (`D`) vs Frozen World-Ref (`F`) Headline Comparison (`N = 16`, `r01..r16`)

| Mode | `U1/off` Clean | `U1/R1` Clean | `W` | `D` | Net (pp) | Loss Rate | Collision Δ (`off -> R1`) | `front_glass` Slams (`R1`) | Losses (`D`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **Live U1 (`D`)** | **7 / 16** (43.75%) | **1 / 16** (6.25%) | 0 | **6** | **−37.50** | 0.857 | **+6** (`7 -> 13`) | **6 / 16** (`r01,r02,r03,r04,r06,r08`) | `r01, r05, r06, r09, r13, r14` |
| **Frozen Ref (`F`)** | **7 / 16** (43.75%) | **5 / 16** (31.25%) | 0 | **2** | **−12.50** | 0.286 | **+2** (`7 -> 9`) | **0 / 16** (all eliminated) | `r05, r06` |

### Wrist Trajectory Separation (`R1 − off`, `||dp||` in mm across all 16 layouts)

| Checkpoint | Live U1 (`D`) Mean [Min, Max] | Frozen Ref (`F`) Mean [Min, Max] | Mean Reduction | Shadow Live `L_under` Ref Jump on Frozen `R1` |
|---|---:|---:|---:|---:|
| **`t = 20`** | 3.42 mm [2.92, 3.91] | **2.28 mm** [1.94, 2.97] | **−33.3%** | 20.93 mm [17.90, 24.94] |
| **`t = 24`** | 6.50 mm [3.98, 12.70] | **3.20 mm** [1.85, 6.71] | **−50.8%** | 21.42 mm [19.05, 26.27] |
| **Pre-first-bad (`t_bad−1` or `t=50`)** | 13.09 mm [5.46, 16.86] | **3.63 mm** [0.82, 7.27] | **−72.3%** | Peak over ep: 35.84 mm [26.15, 68.18] |

### Core Mechanistic Answer (`PROTOCOL.md` §F.4)
1. **Upstream `L_under` replanning IS the primary amplifier**:
   - Freezing the world-frame coarse reference cuts `t = 24` separation by **50.8%** (and **68%–79%** on the runaway layouts `r01`: `12.70 -> 4.07 mm`, `r08`: `12.50 -> 2.66 mm`), cuts pre-first-bad separation by **72.3%**, eliminates **6 / 6 `front_glass` slams (`6 -> 0`)**, reduces excess collisions by **67% (`+6 -> +2`)**, and recovers **4 of the 6 R1 losses** (`r01, r09, r13, r14` flip from FAIL -> CLEAN, lifting `U1/R1` from `1/16` to `5/16`).
   - Shadow live `L_under` diagnostics confirm the causal loop directly: even when `R1`'s wrist is only `~2.0–2.3 mm` away from `off` at `t = 20` under frozen replay, a live `L_under` replan at that exact state already outputs a **`17.9–24.9 mm` jumped coarse reference** (and `19.0–26.3 mm` at `t = 24`).
2. **A secondary downstream residual mechanism STILL remains (`r05, r06`)**:
   - Even with **identically zero** world-reference difference (`ref_diff = 0.000 mm`), `r05` and `r06` (`b2`, tight `off` pane clearances of `2.11 mm` and `1.96 mm`) still lose clean status to `right_middle_distal_link <-> right_door/pane` collisions (`r06` at `t=34`, `r05` at `t=57`), and `2.0–6.7 mm` of `t = 24` separation persists across layouts.
   - Trace decomposition reveals **secondary closed-loop divergence inside `Base_under` itself**: on `r06`, `Base_under`'s generated target `p_base` is only `1.04 mm` from `off` at `t=19`, then jumps immediately at the `t=20` replan (`2.54 -> 5.06 -> 6.66 -> 7.30 -> 7.43 mm` across `t=20..24`) despite receiving the **exact same world-frame reference**, driven by `Base_under` conditioning on live shifted `under-proto01` depth, R1-perturbed fingers (`~0.033 rad` norm), and the anchor-shifted relative prior `(p_now, R_now)`. Combined with R1's ongoing wrist (`~0.65 mm/step`) and finger perturbations, this exhausts `b2`'s `~2 mm` pane clearance.
3. **Scope boundary**: Per `PROTOCOL.md` §F.4, these results support upstream replanning as a major amplifier alongside downstream `Base_under`/finger/IK coupling, without claiming any single input dimension or single replan tick is the sole root cause. Neither timing gating (`D`) nor frozen replay (`F`) produces any rescues over `U1/off` (`W = 0`), confirming the need for matched-upstream end-to-end retraining in Stage `T`.

![Stage F Live vs Frozen Drift & Outcome Audit](media/f_live_vs_frozen_drift_16layouts.png)

---

## 2. Interface Boundary, Round-Trip Exactness & Equivalence Audit

### 2.1 Frozen vs Live Quantities (`equivalence_audit.json`)
- **Fixed / Replayed**:
  1. The 40-step world-frame coarse reference `(p_world[40,3], R_world[40,3,3])` from Stage D's live `U1/off` rollout at each of the 11 U1 replan ticks `[0, 10, 12, 20, 24, 34, 44, 54, 64, 74, 78]`, transformed at runtime into the current live anchor frame `(p_now, R_now)` via exact float64 SE(3) prior conversion (`world_ref_to_prior`).
  2. Replan schedule `[0, 10, 12, 20, 24, 34, 44, 54, 64, 74, 78]` and deterministic `skill_id(tick)`.
  3. Exogenous Rectified Flow sampling seed (`600000 + layout_idx * 1000 + step_i` for `r01..r16`; `800000 + d_idx * 1000 + step_i` for `dev01..dev08`).
- **100% Live**:
  - `under-proto01` local wrist RGB & depth (`224×224`, 3-frame flush).
  - Proprioception & unclamped PD torque proxy history `hist (16, 39)`.
  - `Base_under` (`3facdb7d`) flow-matching action chunk generation.
  - `R1` (`80679453`, `v1`) deterministic `tanh(mean)` residual & pre-IK world insertion.
  - URDF hand clipping, differential IK (`solve_ik_step`), and 240 Hz PhysX dynamics.
  - Shadow live `L_under` (`94679413`) prediction (logged only; never fed to `Base_under`).

### 2.2 SE(3) World-Frame Round-Trip Verification
- Loaded `u1_off_world_refs.npz` (`16 × 11 × 40`, SHA-256 `c8e0fc5e...`): `max ||R_rec - R_world||_F = 1.338e-15`, `max ||p_rec - p_world||_2 = 1.153e-16 m`, `max |prior_rec - prior_sent| = 0.0` (bit-for-bit float32 match).
- Main 32 rollouts runtime SE(3) round-trip (`world -> palm -> prior -> world`): `max_rot_rt_frob = 1.466e-15`, `max_pos_rt_m = 1.153e-16 m` (**PASS**, `< 1e-12`).
- Dev 8 rollouts runtime SE(3) round-trip: `max_rot_rt_frob = 1.310e-15`, `max_pos_rt_m = 3.433e-16 m` (**PASS**, `< 1e-12`).

### 2.3 Dev Equivalence Check (`dev_layouts_8.json`: `live1` vs `live2` vs `frozen_off`)
Pre-recorded reproducibility tolerance on the 8 independent dev layouts (`dev01..dev08`, same `noise_seed_base = 800000 + d_idx * 1000` as Stage D's saved `dev_u1_off_world_refs.npz`):

| Comparison (8 Dev Layouts) | `clean` Match | `collision` Match | `first_grip` Match | `first_bad` Match | Max `|Δmax_mm|` | Max Wrist Diff (Non-Colliding / All) |
|---|---:|---:|---:|---:|---:|---:|
| **`live1` vs `live2` (baseline repro tolerance)** | **8 / 8** | **8 / 8** | 6 / 8 (`dev02, dev05`) | 7 / 8 (`dev08`: 46 vs 55) | 1.11 mm | 1.96 mm / 25.59 mm (`dev08`) |
| **`frozen_off` vs `live1`** | **8 / 8** | **8 / 8** | 7 / 8 (`dev02`: 69 vs 76) | 7 / 8 (`dev08`: 55 vs 46) | 6.22 mm (`dev02`*) | 3.87 mm / 31.87 mm (`dev08`*) |
| **`frozen_off` vs Stage D saved `dev` ref** | **8 / 8** | **8 / 8** | 7 / 8 (`dev02`: 69 vs none) | **8 / 8** | **0.67 mm** | — |

*\*On colliding `dev02` and `dev08`, PhysX contact bounces introduce run-to-run variance even between `live1` and `live2` (which causes live `L_under` to diverge by up to `214.6 mm` on `dev02`). Notably, `frozen_off` matches `live2` identically on `dev02` (`first_grip=69, first_bad=34`) and `dev08` (`first_bad=55`), and matches Stage D's saved `dev` outcomes on `8/8 clean`, `8/8 collision`, `8/8 first_bad`, and `max |Δmax_mm| = 0.67 mm`.*

### 2.4 Main 16-Layout Equivalence Check (`F/off` vs Stage `D/off`, `r01..r16`)
**Equivalence PASSES `16 / 16`**:
- **`clean` match**: **16 / 16** (exact 7 clean layouts: `r01, r05, r06, r09, r10, r13, r14`).
- **`collision` match**: **16 / 16** (exact 7 colliding layouts: `r02, r03, r04, r07, r08, r15, r16`).
- **`first_grip` match**: **14 / 16** exact (`r04`: 37 -> 39, `r09`: 36 -> 35; max Δ 2 ticks).
- **`first_bad` match**: **15 / 16** exact (`r02`: 35 -> 34; Δ 1 tick).
- **Trajectory diff (`max ||p_F_off - p_D_off||`)**: **<= 0.90 mm on 15 / 16 layouts** (median `0.25 mm`, max `3.54 mm` on `r01`, where `max_mm` differed by `4.31 mm` during late opening while remaining clean with zero collision; all other 15 layouts had `|Δmax_mm| <= 0.55 mm`). This is substantially tighter than the `live1` vs `live2` dev reproducibility tolerance.

---

## 3. Full 16-Layout Live (`D`) vs Frozen World-Ref (`F`) Drift & Outcome Table

| ID | Block / Regime | `off` Clean | `D` (`Live R1`) Clean / Bad / Pair | `F` (`Frozen R1`) Clean / Bad / Pair | `t=20` `||dp||` (`D -> F`, mm) | `t=24` `||dp||` (`D -> F`, mm) | Pre-Bad (`t`) `||dp||` (`D -> F`, mm) | Shadow `L` `t=20 / t=24` (mm) |
|---|---|---:|---|---|---:|---:|---:|---:|
| **`r01`** | `b1` / `normal` | 1 | 0 / `33` / `front_glass` | **1 / `none` / RESCUED** | 3.91 -> 2.16 | **12.70 -> 4.07** | (`32`) **16.53 -> 4.35** | 19.98 / 26.27 |
| `r02` | `b1` / `shift` | 0 | 0 / `31` / `front_glass` | 0 / `29` / `pane` (no FG) | 3.26 -> 2.13 | 7.56 -> 2.69 | (`28`) 9.76 -> 3.09 | 22.84 / 23.66 |
| `r03` | `b1` / `yaw` | 0 | 0 / `35` / `front_glass` | 0 / `34` / `pane` (no FG) | 3.25 -> 2.19 | 4.17 -> 2.75 | (`33`) 5.46 -> 2.68 | 24.13 / 20.47 |
| `r04` | `b1` / `shift_yaw` | 0 | 0 / `32` / `front_glass` | 0 / `31` / `pane` (no FG) | 2.92 -> 1.96 | 5.35 -> 1.85 | (`30`) 7.50 -> 2.10 | 21.26 / 22.13 |
| **`r05`** | `b2` / `normal` | 1 | 0 / `64` / `pane` | **0 / `57` / `pane` (LOSS)** | 3.69 -> 2.29 | 4.89 -> 4.21 | (`56`) 14.12 -> 4.58 | 20.92 / 21.69 |
| **`r06`** | `b2` / `shift` | 1 | 0 / `35` / `front_glass` | **0 / `34` / `pane` (LOSS, no FG)** | 3.08 -> 2.00 | **12.70 -> 6.71** | (`33`) **16.58 -> 7.27** | 18.13 / 24.07 |
| `r07` | `b2` / `yaw` | 0 | 0 / `58` / `pane` | 0 / `66` / `pane` | 3.68 -> 2.10 | 6.44 -> 2.33 | (`57`) 15.80 -> 2.98 | 19.99 / 24.30 |
| `r08` | `b2` / `shift_yaw` | 0 | 0 / `35` / `front_glass` | 0 / `55` / `pane` (no FG) | 3.32 -> 1.96 | **12.50 -> 2.66** | (`34`) **16.42 -> 2.93** | 24.94 / 20.18 |
| **`r09`** | `b3` / `normal` | 1 | 0 / `82` / `pane` | **1 / `none` / RESCUED** | 3.02 -> 2.66 | 4.28 -> 3.62 | (`81`) **16.76 -> 0.82** | 21.28 / 20.00 |
| `r10` | `b3` / `shift` | 1 | 1 / `none` / clean | 1 / `none` / clean | 3.44 -> 2.72 | 4.49 -> 3.12 | (`50`) 10.87 -> 3.47 | 22.22 / 20.09 |
| `r11` | `b3` / `yaw` | 0 | 0 / `none` / short (`108.5`) | 0 / `none` / short (`111.0`) | 3.70 -> 2.95 | 4.31 -> 3.31 | (`50`) 10.13 -> 3.37 | 21.20 / 19.05 |
| `r12` | `b3` / `shift_yaw` | 0 | 0 / `none` / short (`87.2`) | 0 / `none` / short (`86.5`) | 3.59 -> 2.97 | 4.40 -> 3.39 | (`50`) 10.82 -> 3.61 | 21.72 / 20.71 |
| **`r13`** | `b4` / `normal` | 1 | 0 / `55` / `pane` | **1 / `none` / RESCUED** | 3.60 -> 2.18 | 5.79 -> 2.83 | (`54`) **14.01 -> 3.12** | 21.02 / 21.65 |
| **`r14`** | `b4` / `shift` | 1 | 0 / `66` / `pane` | **1 / `none` / RESCUED** | 3.49 -> 2.13 | 4.58 -> 2.71 | (`65`) **16.86 -> 6.37** | 18.80 / 20.41 |
| `r15` | `b4` / `yaw` | 0 | 0 / `53` / `pane` | 0 / `67` / `pane` | 3.79 -> 2.18 | 5.88 -> 2.47 | (`52`) 14.75 -> 4.09 | 17.90 / 19.68 |
| `r16` | `b4` / `shift_yaw` | 0 | 0 / `65` / `pane` | 0 / `64` / `pane` | 2.98 -> 1.94 | 3.98 -> 2.45 | (`63`) 13.12 -> 3.27 | 20.50 / 22.20 |
| **Mean** | **16 layouts** | **7/16** | **1/16** (13 col) | **5/16** (9 col) | **3.42 -> 2.28** | **6.50 -> 3.20** | **13.09 -> 3.63** | **20.93 / 21.42** |

### Key Case Breakdowns
- **`r01` & `r06` (Type-A `front_glass` slams)**: Under live `U1`, both reached `12.70 mm` wrist drift by `t=24` (`dx = -8.61 / -10.35 mm`, `dy = -9.19 / -7.26 mm`) and slammed `front_glass` at `t=33/35`. Under frozen `U1`, **`front_glass` slam vanishes on both**. `r01` drops to `4.07 mm` at `t=24`, preserves `0.97 mm` pane clearance (from `off`'s `4.38 mm`), and finishes **CLEAN** (`131.24 mm`). `r06` drops from `12.70 -> 6.71 mm` and lifts `max_mm` from `99.67 -> 129.39 mm`, but `Base_under`'s own `t=20` chunk divergence (`7.43 mm` by `t=24`) still overwhelms `off`'s narrow `1.96 mm` clearance and causes a `right_door/pane` contact at `t=34` with no handle grip.
- **`r09`, `r13`, `r14` (Late/slide pane scrapes)**: Freezing `U1` prevents the cumulative `14.0–16.9 mm` slide/withdraw drift (`r09` pre-withdraw `t=81` drift drops **−95%**, `16.76 -> 0.82 mm`, `min_pane_clr = 6.05 mm`; `r13` drops `14.01 -> 3.12 mm`; `r14` drops `16.86 -> 6.37 mm`), flipping all three from FAIL -> **CLEAN**.
- **`r05` (Remaining slide pane loss)**: Even with `t=56` drift cut `14.12 -> 4.58 mm`, `r05` retains the second-largest frozen `t=24` drift (`4.21 mm`, `Base_under` target drift `4.56 mm`) against a tight `2.11 mm` `off` clearance, causing a `pane` rub at `t=57`.
- **IK & Tracking**: Differential IK and tracking errors are comparable across frozen `off` (`track_err` mean `5.28 mm`) and frozen `R1` (`track_err` mean `5.25 mm`, `ik_pos_err` mean `11.17 mm` vs `14.76 mm`), showing that IK saturation is not what drives the residual `r05/r06` losses — rather, it is `Base_under`'s live visual/proprioceptive re-conditioning plus `R1`'s direct wrist/finger perturbation.

---

## 4. Deliverables & Reproduction

- `rollouts.csv` — 32 scored rows (`r01..r16 × U1 × {off, R1}`), exact `paired04.HEAD`, LF.
- `result.json` — Official `paired04.py replay` output (EXIT 0).
- `events.csv` — 32 rows with `reference_source=off_world_replay`, contact/clearance/force/residual/shadow-`L` metrics.
- `trace.csv` — Aligned per-step trajectories across all 16 layouts × 2 arms (fixed schedule + `[e-1, e, e+1]` event neighbors).
- `equivalence_audit.json` — Dev-8 reproducibility & equivalence audit, main 16-layout `F/off` vs `D/off` audit, SE(3) round-trip bounds, and frozen vs live interface list.
- `drift_16layouts.csv` — All 16 layouts live vs frozen-ref `R1 − off` drift vectors at `t=20`, `t=24`, `pre_bad`, and shadow `L_under` divergence.
- `media/f_live_vs_frozen_drift_16layouts.png` — Multi-panel diagnostic visualization.
- **Runtime**: 675.8 s total (24 dev + 32 main episodes), peak VRAM `4874 / 32607 MiB`, post-exit GPU VRAM `22 MiB`.

```bash
# Official validation command (run from repo root)
python -B exchange/to-ubuntu/004-residual/paired04.py replay \
  exchange/from-ubuntu/003-under-wrist/R-transfer/under-proto01__base-3facdb7d__u1-94679413/plan.csv \
  exchange/from-ubuntu/004-residual/F/rollouts.csv > exchange/from-ubuntu/004-residual/F/result.json
```
