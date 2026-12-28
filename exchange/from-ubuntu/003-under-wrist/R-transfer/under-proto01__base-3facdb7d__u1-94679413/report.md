# Batch R (`R-transfer/`): Zero-Retrain Four-Arm Upstream Transfer Report

**Locked Track**: `under-proto01__base-3facdb7d__u1-94679413`
**Protocol**: `CAMERA_RL.md §R` — 16 pre-locked brand-new unseen layouts (`4 blocks × 4 regimes`, `r01..r16`) × 4 frozen arms (`U0/U1 × off/R1`) = **64 paired rollouts**, plus a **separate** historical `U0` stress control table (`8` `hard_sticky_skew` seeds × `{off, R1}` = **16 rollouts**). Single worker, `batch=1`, deterministic `R1` (`tanh(mean)`), **zero retraining**.

---

## 1. Executive Summary & Headline Verdict

| Upstream | `off` Clean (`n=16`) | Frozen `R1` Clean (`n=16`) | Wins (`W`) | Losses (`D`) | Both / Neither | Net `(W−D)/N` | Rescue Rate | Loss Rate | Collisions (`off -> R1`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`U0`** (`U0_clean_local_fixed10`) | **6 / 16 (37.5%)** | **6 / 16 (37.5%)** | `0` | `0` | `6 / 10` | **`0.0 pp`** | `0.0%` (`0/10`) | `0.0%` (`0/6`) | `7 -> 7` (`±0`) |
| **`U1`** (`L_under_proto01_alpha1_94679413`) | **7 / 16 (43.75%)** | **1 / 16 (6.25%)** | `0` | **`6`** | `1 / 9` | **`−37.5 pp`** | `0.0%` (`0/9`) | **`85.7%` (`6/7`)** | **`7 -> 13` (`+6`)** |
| **Upstream Switch Effect (`U1 − U0`)** | `+6.25 pp` | `−31.25 pp` | `0` | `+6` | — | **`−37.5 pp`** | `0.0 pp` | **`+85.7 pp`** | **`+6` collisions** |

- **Official audit**: `python -B residual_check.py plan.csv rollouts.csv > result.json` exited **`0`** (all 64 rows, exact pairing, unrounded `max_mm`, strict `clean` & `first_bad` invariants verified; see [result.json](result.json)).
- **Headline Finding — Zero-Retrain `R1` Transfer Across `U0 -> U1` Fails Decisively (`−37.5 pp`)**:
  1. **No execution bottleneck on `U1` itself**: With `R1` OFF, `U1 + off` actually **outperforms** `U0 + off` (`7/16 = 43.75%` vs `6/16 = 37.5%`), reaching handle contact on **`16/16`** layouts (`100%` grip), scoring **`4/4` (`100%`)** on `normal` and **`3/4` (`75%`)** on `±16 mm` out-of-envelope `shift` (vs `1/4` for `U0 + off`).
  2. **Frozen `R1` is still functional on its own `U0` distribution (even after the `Base_under` swap)**:
     - On clean `U0` (`U0_clean_local_fixed10`), frozen `R1` is completely benign: **`6/16 -> 6/16` (`0.0 pp`)**, `0` losses, `0` added collisions (`4/4 -> 4/4` on `normal`).
     - On the **separate historical `U0_stress` control table** (`8` `hard_sticky_skew` seeds `85000..85007` under the exact same locked `(under-proto01, Base_under)`), frozen `R1` still delivers a positive rescue gain of **`+12.5 pp`** (`5/8 -> 6/8`, `W=1 [85005]`, `D=0`, mean max door `117.16 -> 132.51 mm`, collisions `2 -> 2`).
  3. **Yet attaching the exact same frozen `R1` to `U1` collapses clean SR from `43.75%` to `6.25%` (`−37.5 pp`, `loss_rate = 85.7%`, `6` losses: `r01, r05, r06, r09, r13, r14`)**, including a **`−100.0 pp` collapse on `normal` (`4/4 -> 0/4`, `0 -> 4` collisions)** and **`−50.0 pp` on `shift` (`3/4 -> 1/4`)**.
  4. **Verified root cause**: Frozen `R1` (`v1`) emits the same small per-step proprioceptive bias (`a_res ≈ [0.0, −0.60, +0.20] mm/step`, `||a_res_hand|| ≈ 0.033 rad`) on both upstreams. `U0`'s open-loop world-anchored approach (`t=0, 10, 20`) keeps wrist drift bounded (`< 2 mm` at `t=24`). By contrast, `U1` (`L_under`, a linear ridge model conditioned on 61D proprioception + 384D `under-proto01` vision without sub-phase tags, replanning palm-relatively at 11 corner ticks `{0,10,12,20,24,...}`) enters a **closed-loop destabilizing feedback**: the `−3 mm` `-Y` lag accumulated by `t=20` drives `L_under`'s `t=20` palm-relative prediction out of its unperturbed training manifold, triggering either an abrupt **`−10 mm` `-X` inward plunge in 4 ticks (`t=20 -> 24`)** straight into the front glass (`r01, r06`: `31.7–46.1 N`, `grip=none`), or a compounding **`−11.5..-19.2 mm` `-Y` lag + `−0.9..-4.4 mm` `-X` drift** that scrapes the sliding door pane (`r05, r09, r13, r14`).

![Batch R 4-Arm Summary and Drift Mechanism](media/r_summary_4arm_and_drift.png)

---

## 2. Locked Frozen Track & Parity Configuration

Full machine-readable specification is in [u0_r1_config.json](u0_r1_config.json). Every artifact SHA-256 and `R1` runtime parity check passed before the 64-rollout session:

| Component | Locked Identifier | SHA-256 | Notes / Parity Verified |
|---|---|---|---|
| `track` | `under-proto01__base-3facdb7d__u1-94679413` | — | Single isolated track (`old-run02` scores never mixed) |
| `camera_id` | `under-proto01` (`q_preobs=None`) | `5cccc20fe0a81aede1ffcbe371d68459cfa0aa41bbff4fa52803e047e1cbdbcc` | `eye=(+0.054,0,+0.020)`, `target=(+0.030,0,+0.165)`, `up=(-1,0,0)` |
| `base_id` | `base_dexs0_v2_under_proto01_ep120_3facdb7d` | `3facdb7df4535e26b2ee5812d6a623a2fcbf7206ec1d819dc0c1d4fb7266d360` | Locked Batch B adapted Base (`bf16`, 8-step Euler, world action frame) |
| `U0` (`planner_id`) | `U0_clean_local_fixed10` | Deterministic code | True historical non-privileged `U0` (`bias=0, skew=0`, world-anchored approach/retract, **local-anchored `open_shield`** `24..77`, fixed-10 replan `{0,10,20,30,40,50,60,70,80}` = 9 replans) |
| `U1` (`planner_id`) | `L_under_proto01_alpha1_94679413` | `946794138ea4ef6dc4ae0a9ed9995cb85b0e0abddb9395227d13aae95966b379` | Locked Batch B `L_under` (61D clean base-frame state + 384D `under-proto01` visual -> 3-point palm-relative, corner-11 replan `{0,10,12,20,24,34,44,54,64,74,78}` = 11 replans) |
| `R1` (`residual_id`) | `R1_ablation_warm_v1_80679453` | `80679453fea41fcb16a7f699682ca76d94d8d3dd5f74b723612c9f8783cd500f` | Frozen `ResidualAblationActor(version="v1")`, `293,048` params, strict invariance to `(a_base, f_vision)` (`diff == 0.0`), `hist (16,39) = [q, dq, tau_unclamped]` initialized with 16 copies of reset `frame0`, `10*tanh((hist/hist_scale)/10)`, deterministic `tanh(mean)`, scale `[18,18,18 mm, 0.10*3 rad, 0.75*6 rad]`, pre-IK world insertion (`p_tgt = p_base + a_res[:3]/1000`, `R_tgt = RotVec(a_res[3:6]) @ R_base`, `q6_tgt = clip(f_base + a_res[6:], lo, hi)`). **Zero retraining.** |
| Shared `env_id` | `bce224_v2_under_proto01_nominal_clean` | — | Nominal clean physics (`mu_s=0.85, mu_d=0.40, damp=0.95`, clean depth, zero artificial skew/bias on `U0`). Per-step RF noise seeded deterministically by `(layout_idx, step_i)`. Single worker, `batch=1`, peak VRAM `4,808 / 32,607 MiB`, total sim wall time `1,093.1 s`. |

---

## 3. Main 64-Rollout Results: Regime-by-Regime & Block-by-Block

Per `CAMERA_RL.md §R`, the 16 layouts (`r01..r16`) form **4 paired blocks (`b1..b4`)** of 4 factorial regimes (`normal, shift, yaw, shift_yaw`) with identical initial hand pose inside each block and cross-balanced `(±X shift × ±yaw)` signs across blocks (they are NOT 64 independent layouts).

### 3.1 Regime-by-Regime Breakdown (From Official [result.json](result.json))

| Group (`n`) | Arm | `off` | `R1` | `W` | `D` | `Both` | `Neither` | Net `(W−D)/N` | Rescue Rate | Loss Rate | Col (`off -> R1`) | `U1 − U0` Net Diff | Exact Win / Loss `pair_id`s |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **`all` (`16`)** | `U0` | 6 | 6 | 0 | 0 | 6 | 10 | `0.0 pp` | `0.0%` | `0.0%` | `7 -> 7` | **`−37.5 pp`** | W: `[]` / L: `[]` |
| **`all` (`16`)** | `U1` | 7 | 1 | 0 | **6** | 1 | 9 | **`−37.5 pp`** | `0.0%` | **`85.7%`** | **`7 -> 13`** | — | W: `[]` / L: **`[r01, r05, r06, r09, r13, r14]`** |
| **`normal` (`4`)** | `U0` | 4 | 4 | 0 | 0 | 4 | 0 | `0.0 pp` | `—` | `0.0%` | `0 -> 0` | **`−100.0 pp`** | W: `[]` / L: `[]` |
| **`normal` (`4`)** | `U1` | 4 | 0 | 0 | **4** | 0 | 0 | **`−100.0 pp`** | `—` | **`100.0%`** | **`0 -> 4`** | — | W: `[]` / L: **`[r01, r05, r09, r13]`** |
| **`shift` (`4`)** | `U0` | 1 | 1 | 0 | 0 | 1 | 3 | `0.0 pp` | `0.0%` | `0.0%` | `2 -> 2` | **`−50.0 pp`** | W: `[]` / L: `[]` |
| **`shift` (`4`)** | `U1` | 3 | 1 | 0 | **2** | 1 | 1 | **`−50.0 pp`** | `0.0%` | **`66.7%`** | **`1 -> 3`** | — | W: `[]` / L: **`[r06, r14]`** |
| **`yaw` (`4`)** | `U0` | 1 | 1 | 0 | 0 | 1 | 3 | `0.0 pp` | `0.0%` | `0.0%` | `3 -> 3` | `0.0 pp` | W: `[]` / L: `[]` |
| **`yaw` (`4`)** | `U1` | 0 | 0 | 0 | 0 | 0 | 4 | `0.0 pp` | `0.0%` | `—` | `3 -> 3` | — | W: `[]` / L: `[]` |
| **`shift_yaw` (`4`)** | `U0` | 0 | 0 | 0 | 0 | 0 | 4 | `0.0 pp` | `0.0%` | `—` | `2 -> 2` | `0.0 pp` | W: `[]` / L: `[]` |
| **`shift_yaw` (`4`)** | `U1` | 0 | 0 | 0 | 0 | 0 | 4 | `0.0 pp` | `0.0%` | `—` | `3 -> 3` | — | W: `[]` / L: `[]` |

### 3.2 Block-by-Block Breakdown (`b1..b4`, 4 Regimes Each)

| Block | Sign Design (`X, yaw`) | `U0 + off` Clean (Col) | `U0 + R1` Clean (Col) | `U0` `W / D` | `U1 + off` Clean (Col) | `U1 + R1` Clean (Col) | `U1` `W / D` | `U1` Loss `pair_id`s |
|---|---|---:|---:|---:|---:|---:|---:|---|
| **`b1`** (`r01..r04`) | `(+X, +yaw)` | `1/4` (`3`) | `1/4` (`3`) | `0 / 0` | `1/4` (`3`) | `0/4` (`4`) | `0 / 1` | `r01` (`normal`, FG@33) |
| **`b2`** (`r05..r08`) | `(+X, −yaw)` | `1/4` (`3`) | `1/4` (`3`) | `0 / 0` | `2/4` (`2`) | `0/4` (`4`) | `0 / 2` | `r05` (`normal`, PN@57), `r06` (`shift`, FG@35) |
| **`b3`** (`r09..r12`) | `(−X, +yaw)` | `2/4` (`0`) | `2/4` (`0`) | `0 / 0` | `2/4` (`0`) | `1/4` (`1`) | `0 / 1` | `r09` (`normal`, PN@82) |
| **`b4`** (`r13..r16`) | `(−X, −yaw)` | `2/4` (`1`) | `2/4` (`1`) | `0 / 0` | `2/4` (`2`) | `0/4` (`4`) | `0 / 2` | `r13` (`normal`, PN@54), `r14` (`shift`, PN@74) |
| **Total (`4` blocks)** | Balanced `2×2` | **`6/16` (`7`)** | **`6/16` (`7`)** | **`0 / 0`** | **`7/16` (`7`)** | **`1/16` (`13`)** | **`0 / 6`** | **Losses occur in all 4/4 blocks!** |

Notice the block consistency: `U1 + R1` loses at least 1 clean rollout in **every single block (`b1, b2, b3, b4`)** regardless of `(+X/-X)` or `(+yaw/-yaw)` sign, with only one layout (`r10`, `b3/shift`, `−16 mm` X shift which gave `U1+off` an unusually large `+6.82 mm` pane clearance margin) surviving `R1`'s inward drift (`+6.82 -> +3.49 mm`).

---

## 4. Failure Categorization by Off-Arm Contact Logs & Contact-Sequence Shifts

Full 64-row per-episode PhysX event logs (`first_grip`, `first_motion`, `grip_steps`, `grip_lost_tick`, `first_bad`, `first_bad_pair`, `min_pane_clr_mm`, `mean/peak_lat_force_N`, `mean_res_arm_mm`, `mean_res_hand_rad`) are in [events.csv](events.csv).

### 4.1 Categorization of `off`-Arm Failures by True PhysX Handle Contact (`off_failure_grip`)

| Upstream | `off` Failures (`n`) | `off` Had Valid Handle Grip (`grip`) | `off` Never Reached Handle (`no_grip`) | Failure Breakdown of `off` Arms | Rescued by `R1` (`W`) |
|---|---:|---:|---:|---|---:|
| **`U0`** | `10` | `9` (`90%`) | `1` (`r16`: `0.08 mm`, `−16.5 mm` X, `−4.2°`) | `7` pane collisions (`r02,r03,r04,r06,r07,r08,r15`) + `2` early grip-loss short slides (`r10`: `48.2 mm`, lost@53; `r12`: `40.3 mm`, lost@51) + `1` no-grip miss (`r16`) | **`0 / 10`** |
| **`U1`** | `9` | **`9` (`100%`)** | **`0` (`0%`)** | `7` pane collisions (`r02,r03,r04,r07,r08,r15,r16`) + `2` late grip-loss short slides (`r11`: `100.0 mm`, lost@73; `r12`: `77.0 mm`, lost@66) | **`0 / 9`** |

Crucially, **`100%` (16/16)** of `U1 + off` rollouts and **`93.8%` (15/16)** of `U0 + off` rollouts reached valid handle contact before any failure; thus the `0/9` rescue rate on `U1` cannot be dismissed as an upstream reachability failure.

### 4.2 Did Frozen `R1` Alter Contact Sequences? (Aggregate & Per-Loss Audit)

| Metric (`R1 − off`, across 16 layouts) | `U0` (`U0_clean_local_fixed10`) | `U1` (`L_under`, corner-11) | Interpretation |
|---|---:|---:|---|
| Episodes achieving handle grip (`off -> R1`) | `15 -> 14` (lost grip on `r10`: `48.2 -> 0.02 mm`) | **`16 -> 13`** (**destroyed grip on `r01, r06, r08`!**) | `R1` breaks handle contact on 3 `U1` episodes (2 of which were clean!) |
| Mean `first_grip` shift (paired gripped eps) | `+1.57` ticks (`n=14`, `~0.08 s`) | **`+3.85` ticks (`n=13`, `~0.19 s`)** | `2.5×` larger contact delay under `U1` |
| Mean `min_pane_clr_mm` shift | `−0.42 mm` | **`−1.10 mm`** | Squeezes `+2..+4 mm` clean margin to `0 mm` |
| Mean episode `mean_lat_force_N` shift | `−0.09 N` | **`+4.37 N`** (peaks up to **`76.1 N`**!) | Severe `front_glass` & `pane` impact loading |
| `front_glass` collisions (`off -> R1`) | `0 -> 0` | **`0 -> 6`** (`r01, r02, r03, r04, r06, r08`) | **New failure mode** created solely by `U1 + R1`! |
| `right_door/pane` collisions (`off -> R1`) | `7 -> 7` | `7 -> 7` (4 new on `r05,r09,r13,r14`; 4 converted to `front_glass`) | Total `U1` collisions jump `7 -> 13` |
| Mean residual magnitude (`arm / hand / ||u||`) | `0.642 mm / 0.0332 rad / 0.0651` | `0.646 mm / 0.0339 rad / 0.0651` | `R1` outputs virtually identical small magnitudes on both upstreams! |

### 4.3 Detailed Contact-Shift Audit of All 6 `U1` Losses (`off -> R1`)

| `pair_id` | Block / Regime | `U1 + off` Outcome (`max`, `grip`, `clr`, `lat_pk`) | `U1 + R1` Outcome (`max`, `grip`, `bad`, `clr`, `lat_pk`) | Wrist Drift `(dx, dy)` at `t=24 / t=58` (mm) | Loss Mode |
|---|---|---|---|---|---|
| **`r01`** | `b1 / normal` | CLEAN `133.9 mm`, `g@31`, `+5.74 mm`, `0.10 N` | **COL `FG@33`**, `117.8 mm`, **`grip=none`**, `+0.42 mm`, **`31.7 N`** | `(-10.0, -9.3)` / `(-12.2, -20.5)` | **Type A (`front_glass` slam)**: `t=20` replan plunges `−10 mm` in `-X` |
| **`r06`** | `b2 / shift` | CLEAN `131.3 mm`, `g@33`, `+2.02 mm`, `0.10 N` | **COL `FG@35`**, `98.7 mm`, **`grip=none`**, `+1.88 mm`, **`46.1 N`** | `(-10.0, -7.1)` / `(-13.5, -18.6)` | **Type A (`front_glass` slam)**: identical `t=20 -> 24` `−10 mm` `-X` plunge |
| **`r05`** | `b2 / normal` | CLEAN `126.6 mm`, `g@36`, `+2.02 mm`, `0.04 N` | **COL `PN@57`**, `138.0 mm`, `g@39 (+3)`, `+0.01 mm`, `4.68 N` | `(-0.8, -4.8)` / `(-2.8, -13.4)` | **Type B (`pane` scrape)**: compounding `-Y` lag + `-X` inward drift |
| **`r09`** | `b3 / normal` | CLEAN `126.6 mm`, `g@35`, `+4.19 mm`, `0.04 N` | **COL `PN@82`**, `132.6 mm`, `g@39 (+4)`, `+0.01 mm`, `1.68 N` | `(+0.9, -4.2)` / `(-0.7, -13.0)` | **Type B (`pane` scrape)**: `-15.6 mm` `-Y` lag causes late retract scrape |
| **`r13`** | `b4 / normal` | CLEAN `130.7 mm`, `g@33`, `+3.00 mm`, `0.12 N` | **COL `PN@54`**, `133.1 mm`, `g@37 (+4)`, `0.00 mm`, `3.75 N` | `(-2.5, -5.8)` / `(-4.4, -13.9)` | **Type B (`pane` scrape)**: `-4.4 mm` `-X` drift wipes `+3.0 mm` pane margin |
| **`r14`** | `b4 / shift` | CLEAN `138.0 mm`, `g@31`, `+2.03 mm`, `0.23 N` | **COL `PN@74`**, `138.0 mm`, `g@34 (+3)`, `−0.01 mm`, `1.62 N` | `(+0.5, -4.2)` / `(-1.5, -13.2)` | **Type B (`pane` scrape)**: `-19.2 mm` `-Y` lag by `t=74` scrapes door pane |

*Note on non-collision `U1` partial improvements*: On the two `b3` `yaw`/`shift_yaw` short-slide failures (`r11`, `r12`), `U1 + R1` did prevent early grip loss (`r11`: `100.0 -> 105.2 mm`, `lost@73 -> none`; `r12`: `77.0 -> 104.8 mm`, `lost@66 -> none`, both `0` collisions), though neither crossed the `120 mm` clean threshold. Conversely, on `r10` (`U0` `shift`), `U0 + R1` dropped `48.2 -> 0.02 mm` (`grip@37 -> none`, `0` collisions).

---

## 5. Mechanistic Explanation: Why `0.65 mm/step` Breaks `U1` But Not `U0`

1. **Frozen `R1` has a consistent signed proprioceptive bias**: Averaged over all 16 layouts × 89 steps, `R1`'s deterministic `tanh(mean)` outputs virtually the exact same vector on both upstreams:
   - `U0 + R1`: `a_res_pos = [+0.02, −0.60, +0.19] mm/step`, `rot = [−0.0016, −0.0014, +0.0020] rad`, `hand = [−0.015, +0.016, −0.020, −0.002, −0.004, +0.011] rad`.
   - `U1 + R1`: `a_res_pos = [−0.02, −0.57, +0.21] mm/step`, `rot = [−0.0015, −0.0012, +0.0018] rad`, `hand = [−0.015, +0.017, −0.020, −0.004, −0.004, +0.011] rad`.
   - Notice the persistent **`−0.60 mm/step` along `-Y`** (opposing the `+Y` slide direction) active from **`t=0`** onward.
2. **Why `U0` stays stable**: During `open_approach` (`t=0..23`), `U0` replans at `{0, 10, 20}` using **world-anchored** targets (`tgt_p = coarse_pos[idx]`). At `t=10` and `t=20`, `U0` resets the approach reference to nominal world coordinates, preventing `-Y` lag from compounding (`|dp| < 2 mm` at `t=24`, and `< 3.5 mm` even at `t=74` after 5 local-anchored slide replans `{30,40,50,60,70}`).
3. **Why `U1` destabilizes in closed loop**: `L_under` is a closed-loop linear ridge planner (`61D proprioceptive state + 384D under-proto01 visual -> 3-point palm-relative targets`) fitted strictly on unperturbed demonstrations (`R1 = 0`) with **zero 3D script sub-phase one-hot** and replanning at **11 corner ticks (`{0, 10, 12, 20, 24, 34, 44, 54, 64, 74, 78}`)**.
   - By `t=20`, `R1`'s `−0.60 mm/step` bias + `0.033 rad` finger perturbation has already shifted the wrist `−2.9 to −3.5 mm` behind in `-Y` (and perturbed `q_meas / dq_meas / tau_unclamped` in `L_under`'s 61D input + shifted the wrist RGB-D view).
   - At the **`t=20` replan**, `L_under` extrapolates out of its unperturbed demonstration manifold: on `r01` and `r06`, `dx` plunges from `+0.17 / +0.85 mm` at `t=20` to **`−9.98 / −9.96 mm` at `t=24`** (a `−10 mm` inward swing in 4 ticks!), driving the middle fingertip straight into `chassis/Collisions/front_glass/Geom` at `t=33/35` before handle entry.
   - Even when `t=20` does not trigger a `front_glass` plunge (`r05, r09, r13, r14`), each subsequent palm-relative replan (`24, 34, 44, 54, 64, 74`) compounds the `-Y` lag (`−4.2 -> −13.0..-19.2 mm`) and `-X` inward drift (`−0.7..-4.4 mm`), exhausting the `+2..+4 mm` pane clearance and causing `right_door/pane` collisions.

![Same-Layout Off vs Frozen-R1 Comparisons](media/r_compare_off_vs_r1_cases.png)

---

## 6. Separate Historical `U0` Stress Control Table (`hard_sticky_skew`, `n=8`)

Per `CAMERA_RL.md §R` (*"历史压力工况另表"*), we evaluated **8 historical `hard_sticky_skew` stress seeds (`85000..85007`)** (`10–15°` skew, `±12 mm` coarse bias, `2.0–3.5 N` sticky rail, `0.85` glass depth degradation) under the exact same locked `(under-proto01, Base_under)` pairing, strictly separate from the main 64-rollout table. Full per-seed logs are in [stress_u0_rollouts.csv](stress_u0_rollouts.csv) and [stress_u0_summary.json](stress_u0_summary.json).

| Control Condition (`under-proto01` + `Base_under`, `hard_sticky_skew`, `n=8`) | Clean (`n=8`) | `W / D` | Net `(W−D)/N` | Collisions | Grip Reached | Mean Max Door (mm) | Mean `||a_res_arm||` |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`U0_stress + off`** | `5 / 8 (62.5%)` | — | — | `2 / 8` | `6 / 8` | `117.16 mm` | `0.000 mm` |
| **`U0_stress + R1` (frozen)** | **`6 / 8 (75.0%)`** | **`1 / 0`** (`W=[85005]`) | **`+12.5 pp`** | `2 / 8` | **`7 / 8`** | **`132.51 mm`** | `0.653 mm` |
| *Historical ref (`old-run02 + Base_old`, `n=10`, NOT mixed)* | *`1/10 (10%) -> 4/10 (40%)`* | *`+3 / 0`* | *`+30.0 pp`* | — | — | — | — |

**Per-seed highlight (`85005` rescue)**: With `bias_x = +11.97 mm` (away from the handle) and `skew = +14.55°`, `U0_stress + off` missed the handle completely (`0.00 mm`, `grip=none`). Frozen `R1` produced a bounded `dp = (−1.14, −3.46, +2.19) mm` correction at `t=36` under `U0`'s world-anchored approach, catching the handle at `t=36` and cleanly sliding the door to **`122.50 mm` (`0` collisions)**.

**Why this control matters**: It rules out the trivial explanation that swapping from `(old-run02, Base_old)` to `(under-proto01, Base_under)` broke `R1`. Under `Base_under`, frozen `R1` **still rescues `U0_stress` (`+12.5 pp`, `0` losses)** and remains completely harmless on clean `U0` (`0.0 pp`, `0` losses). The **`−37.5 pp` collapse occurs exclusively when switching the upstream planner from `U0` to `U1` (`L_under`)**.

---

## 7. Representative Side-by-Side Media (`media/`)

All figures above (`r_summary_4arm_and_drift.png`, `r_compare_off_vs_r1_cases.png`) are plotted strictly from the main 64-rollout traces. In addition, two representative `U1` loss pairs were re-rendered at 20 Hz (wide + `under-proto01` views, side-by-side `off` vs `R1`):

- **`r06` (`b2 / shift`, `U1` front-glass loss — `off` CLEAN `131.3 mm`, `g@33` -> `R1` LOSS `FG@35`, `grip=none`, `46.1 N`)**:
  - Preview (`t=00, 24, 50, 78`): ![r06 U1 Loss Preview](media/r_r06_U1_loss_off_vs_r1_preview.jpg)
  - Full 20 Hz H.264 clip (`174 KB`): [media/r_r06_U1_loss_off_vs_r1.mp4](media/r_r06_U1_loss_off_vs_r1.mp4) *(video replay matched main run within `0.17 / 0.69 mm` and identical `first_grip`, `first_motion`, and `first_bad=35` ticks)*.
- **`r01` (`b1 / normal`, `U1` front-glass loss — `off` CLEAN `133.9 mm`, `g@31` -> `R1` LOSS `FG@33`, `31.7 N`)**:
  - Preview (`t=00, 24, 50, 78`): ![r01 U1 Loss Preview](media/r_r01_U1_loss2_off_vs_r1_preview.jpg)
  - Full 20 Hz H.264 clip (`173 KB`): [media/r_r01_U1_loss2_off_vs_r1.mp4](media/r_r01_U1_loss2_off_vs_r1.mp4) *(video replay matched `clean`, `collision`, and exact `first_bad=33`; rendering every 20 Hz step introduced minor post-collision contact integration variance on `r01` after `t=33`, while all tables/plots use strictly the main 64-rollout run)*.

---

## 8. Scope, Limitations & Implications

1. **`Base_under` swap scope (`CAMERA_RL.md §B`)**: Because `Base_old` suffered `0/5` clean (`5/5` glass collisions) under `under-proto01` depth, Batch B supervised-adapted `Base_under` (`3facdb7d`) on the 48 `under-proto01` train demos. Accordingly, Batch R's conclusions are scoped specifically to **frozen historical `R1` (`80679453`) running under `(under-proto01, Base_under)`**, measuring sensitivity to switching the upstream planner from `U0` to `U1`.
2. **Whole upstream-switch cadence declaration (`CAMERA_RL.md §R`)**: `U0` preserves its true historical fixed-10 replan cadence (`{0,10,20,30,40,50,60,70,80}`, 9 replans) and local-anchored `open_shield`, while `U1` (`L_under`) uses its locked corner-11 cadence (`{0,10,12,20,24,34,44,54,64,74,78}`, 11 replans). Thus `U1 − U0 = −37.5 pp` measures the **whole upstream switch** (planner architecture + palm-relative conditioning + cadence). Both the state-conditioned `L_under` feedback at `t=20` and the denser palm-relative replanning contribute to the instability.
3. **No mixing across camera tracks**: Historical `old-run02` stress numbers are listed solely as non-mixed context; all official metrics in `result.json` belong strictly to `under-proto01__base-3facdb7d__u1-94679413`.
4. **Actionable engineering conclusion**: A proprioceptive residual policy trained atop an open-loop world-anchored planner (`U0`) **cannot be transferred zero-shot** onto a closed-loop state-and-vision-conditioned palm-relative planner (`U1`), even when the residual outputs `< 0.7 mm/step`. Safe residual deployment atop `U1` requires either (a) retraining/co-adapting the residual directly inside the `U1` closed loop (so `R` learns not to push `L_under` off-manifold), and/or (b) gating residual insertion to contact/slide phases (`open_shield` only, zeroing `a_res` during free-space `open_approach`) or decoupling `L_under`'s proprioceptive input from residual-induced lag.
