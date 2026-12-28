# Stage E Report: 416-Rollout New-Holdout Cross-Evaluation (`U0` / `U1` × Matched-Budget `R0` / `Rnew`)

**Task**: `004-residual` / Stage `E` (`E/`)
**Locked Track**: `under-proto01__base-3facdb7d__u1-94679413`
**Locked Camera**: `under-proto01` (`q_preobs=None`, clean depth, `config_sha256 = 5cccc20fe0a81aede1ffcbe371d68459cfa0aa41bbff4fa52803e047e1cbdbcc`)
**Frozen Base (`Base_under`)**: `base_dexs0_v2_under_proto01_ep120_3facdb7d` (`3facdb7df4535e26b2ee5812d6a623a2fcbf7206ec1d819dc0c1d4fb7266d360`)
**Frozen Upstreams**: `U0 = U0_clean_local_fixed10` (fixed-10 replan `[0,10,...,80]`) and `U1 = L_under_proto01_alpha1_94679413` (`946794138ea4ef6dc4ae0a9ed9995cb85b0e0abddb9395227d13aae95966b379`, corner-11 replan `[0,10,12,20,24,34,44,54,64,74,78]`)
**Frozen Legacy Residual (`R1`)**: `R1_ablation_warm_v1_80679453` (`80679453fea41fcb16a7f699682ca76d94d8d3dd5f74b723612c9f8783cd500f`, deterministic `tanh(mean)`)
**Holdout Plan (`holdout.csv`) SHA-256**: `b04ea7f4134949b05f3ad4bbfc1101b6eb96b050ad14728a2df82a020f557c3b` (`32` layouts `h01..h32`, `8` blocks `k1..k8`, seeds `98401..98432`)
**Official Verifier**: `paired04.py main holdout.csv rollouts.csv > result.json` -> **EXIT 0** (`416/416` scored rows validated)

---

## 1. Executive Summary & Deployment Verdict (`PROTOCOL.md` §E)

Stage `E` evaluates all **416 scored holdout rollouts** (`32` unseen layouts × `13` arms: `5` fixed shared arms + `4` matched-budget Stage `T` `ckpt_ep240.pt` checkpoints × `2` test upstreams, single worker `batch=1`, video-free scoring, deterministic `tanh(mean)`).

> **Important Statistical Unit Note**: The `416` rollouts are **not** 416 independent layouts. All comparisons are paired over **`N = 32` holdout layouts** organized into **8 sign-factorial geometric blocks (`k1..k8`, 4 regimes per block)**, and the 5 fixed arms (`U0/off`, `U0/R1`, `U1/off`, `U1/R1`, `U1/slide`) are executed once and shared across both training seeds (`401` and `409`) without double-counting.

### Headline Findings
1. **No residual arm beats `off` on either upstream**: Both `U1/off` (**`18/32 = 56.25%`**, `9` collisions) and `U0/off` (**`18/32 = 56.25%`**, `6` collisions) are the strongest policies on their respective upstreams. Neither `Rnew/401` (`17/32 = 53.12%`, `−3.125 pp` vs `U1/off`) nor `Rnew/409` (`14/32 = 43.75%`, `−12.50 pp` vs `U1/off`) beats `U1/off`.
2. **Legacy `R1` negative transfer replicates verbatim on unseen holdout layouts**: `U1/R1 minus U1/off` drops **`18 -> 6`** (**`−37.50 pp`**, `W = 0, D = 12`, collision Δ = **`+11`**, loss rate `66.7%`) — matching the exact `−37.50 pp` drop observed on 003's 16 transfer layouts. Gating legacy `R1` to the slide window (`U1/slide`) recovers 8 of `R1`'s 12 losses (`6 -> 14`, `43.75%`), but still trails `U1/off` (`−12.50 pp`, `W = 0, D = 4`, collision Δ = `+2`).
3. **Matched retraining (`Rnew` vs `R0`) is strongly seed-dependent and fails consistency across the two seeds**:
   - **Train seed `401`**: `U1/Rnew/401` (`17/32 = 53.12%`, `4` col) decisively beats `U1/R0/401` (`10/32 = 31.25%`, `3` col) by **`+21.875 pp`** (`W = 8, D = 1`, collision Δ = `+1`) and beats `U1/slide` by **`+9.375 pp`** (`W = 5, D = 2`, collision Δ = `−7`). Relative to `U1/off`, `Rnew/401` cuts collisions nearly in half (`9 -> 4`, Δ = `−5`), keeps `normal` at `8/8`, and rescues 3 failures (`h11, h14, h27`), but still loses 4 layouts (`h06, h22, h23, h26`) for **`−3.125 pp`** net. Its cross-upstream interaction is **`+28.125 pp`** (`+21.875 pp` on `U1` minus `−6.25 pp` on `U0`).
   - **Train seed `409`**: `U1/Rnew/409` (`14/32 = 43.75%`, `11` col) **loses** to `U1/R0/409` (`16/32 = 50.00%`, `9` col) by **`−6.25 pp`** (`W = 1, D = 3`, collision Δ = `+2`), loses to `U1/off` by **`−12.50 pp`** (`W = 0, D = 4`, collision Δ = `+2`), and merely ties `U1/slide` (`0.00 pp`, `W = 1, D = 1`). On `U0`, `Rnew/409` (`14/32`) outperforms `R0/409` (`12/32`) by `+6.25 pp`, causing the cross-upstream interaction to flip sign to **`−12.50 pp`**.
4. **Cross-upstream transfer cost on `U0`**: Both `Rnew` seeds degrade when transferred back to `U0` relative to `U0/off` (`Rnew/401`: `18 -> 15`, `−9.375 pp`, `+7` collisions; `Rnew/409`: `18 -> 14`, `−12.50 pp`, `+2` collisions), though freshly trained `R0` on `U0` also trails `U0/off` (`R0/401`: `17/32`, `−3.125 pp`, `+4` col; `R0/409`: `12/32`, `−18.75 pp`, `+2` col).

### Clear Deployment Verdict (`PROTOCOL.md` §E Decision Rules)
- **Decision Gate**: Per `PROTOCOL.md` §E, expanding validation or adopting `Rnew` requires **both** training seeds to beat **both** `R0` and `off` on `U1` without increasing collisions or degrading `normal` layouts.
- **Outcome**: **FAILS deployment gate.**
  - Both `Rnew/401` (`17/32`) and `Rnew/409` (`14/32`) beat legacy `U1/R1` (`6/32`), which only demonstrates **mitigation of severe negative transfer**.
  - **Neither** seed exceeds `U1/off` (`18/32`), and seed `409` fails to beat `R0/409` (`16/32`) or improve upon simple `U1/slide` (`14/32`, `0.00 pp`).
- **Running Baseline**: **`U1/off` (`18/32 = 56.25%`) remains the running baseline.** No residual policy (`R1`, `slide`, `R0`, or `Rnew`) should be enabled in production under the current 240-episode `v1` PPO recipe.

![Stage E 416-Rollout Holdout Cross-Evaluation Summary](media/e_holdout_416_summary.png)

---

## 2. Holdout Integrity, Non-Overlap Confirmation & Locked Stage T Weights

### 2.1 Holdout Table & Non-Overlap Verification
- **Official Plan**: `exchange/to-ubuntu/004-residual/holdout.csv` (SHA-256 `b04ea7f4134949b05f3ad4bbfc1101b6eb96b050ad14728a2df82a020f557c3b`), `32` layouts (`h01..h32`), `8` geometric sign blocks (`k1..k8`, 4 regimes `normal, shift, yaw, shift_yaw` per block), unique seeds `98401..98432`, nominal physics (`mu_s = 0.85, mu_d = 0.40, damp = 0.95`), shared `init_q13` within each block, unique `reset_id` and `noise_id` across all 32 layouts.
- **Zero Overlap Confirmed**: Verified `0` seed/layout overlap between `holdout.csv` (`98401..98432`) and 003 `r01..r16` (`0` overlap), Stage `T` `dev_layouts_8` (`970001..970008`, `0` overlap), Stage `T` `train_layouts_401` (`971001..971240`, `0` overlap), Stage `T` `train_layouts_409` (`972001..972240`, `0` overlap), and all prior 001–003 archives.
- **Zero Holdout Leakage**: Holdout layouts were never used for hyperparameter tuning, checkpoint selection, threshold adjustment, or timing-window selection. All four trained checkpoints are the fixed `ep 240` (`ckpt_ep240.pt`) weights locked at the end of Stage `T`.

### 2.2 Locked Stage T `ckpt_ep240.pt` Weights Verified at Load Time

| Model Key | Train Upstream | Train Seed | Verified 64-Hex SHA-256 (`residual_id` in `rollouts.csv`) | Actor `v1` Invariance |
|---|---|---:|---|---|
| **`R0/401`** | `U0` | `401` | `22ef3851568f45da0f78c856f48d5dab0f90d653d2165d2023eae5044354bccb` | `max |Δu| == 0.0` |
| **`Rnew/401`** | `U1` | `401` | `9b0dc1b4322bec69f1525c1a5588732686b7d77f81dff41cbd5973b04143780e` | `max |Δu| == 0.0` |
| **`R0/409`** | `U0` | `409` | `43198ed72d6cf884192ec08203eb0cc3d8e865027623996b835c24ddeac14066` | `max |Δu| == 0.0` |
| **`Rnew/409`** | `U1` | `409` | `a4574fb3c75ff355dea13d63e948c8a962420e8f24e456989c8dec702fe96d6e` | `max |Δu| == 0.0` |

---

## 3. Fixed Arms Reported Once (`train_seed = "-"`, Shared Across Seeds)

Each fixed arm was executed **once** per layout (`5 arms × 32 layouts = 160` rollouts) and is shared across both seed analyses without double-counting.

| Fixed Arm | Active Ticks | Clean (`N=32`) | Clean SR | Collisions | `>=120mm` | Clean by Regime (`N / S / Y / SY`, each `/8`) | Mean `max_mm` | Mean `min_clr` (mm) | Mean Peak Lat F (N) | Mean `res_arm` (mm) |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| **`U1/off`** | 0 | **18 / 32** | **56.25%** | 9 | 26 | `8 / 7 / 2 / 1` | 122.16 | 3.64 | 11.06 | 0.000 |
| **`U1/R1`** | 89 | **6 / 32** | **18.75%** | 20 | 22 | `2 / 4 / 0 / 0` | 123.05 | 1.23 | 10.51 | 0.641 |
| **`U1/slide`** | 54 | **14 / 32** | **43.75%** | 11 | 22 | `8 / 4 / 1 / 1` | 117.49 | 2.95 | 5.29 | 0.388 |
| **`U0/off`** | 0 | **18 / 32** | **56.25%** | 6 | 24 | `8 / 4 / 5 / 1` | 108.74 | 4.52 | 6.13 | 0.000 |
| **`U0/R1`** | 89 | **14 / 32** | **43.75%** | 8 | 20 | `7 / 2 / 4 / 1` | 98.14 | 4.38 | 6.88 | 0.648 |

### Fixed-Arm Paired Contrasts (`result.json`, Reported Once)

| Contrast (`B minus A`) | Before -> After | `W` | `D` | `(W−D)/N` (pp) | `rescue_rate` | `loss_rate` | Collision Δ | Wins | Losses |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| **`U1/R1 minus U1/off`** | 18 -> 6 | 0 | 12 | **−37.500** | 0.000 | 0.667 | **+11** | `[]` | `h01, h02, h05, h06, h09, h10, h12, h13, h19, h21, h23, h29` |
| **`U1/slide minus U1/off`** | 18 -> 14 | 0 | 4 | **−12.500** | 0.000 | 0.222 | **+2** | `[]` | `h06, h18, h19, h22` |
| **`U0/R1 minus U0/off`** | 18 -> 14 | 1 | 5 | **−12.500** | 0.071 | 0.278 | **+2** | `h07` | `h03, h17, h18, h23, h30` |

*Collision object breakdown on fixed arms*: All `U1/off` (`9`), `U1/slide` (`11`), and `U0/off` (`6`) collisions are `right_door/pane` scrapes. Legacy `R1` adds hard `front_glass` crashes on both `U1` (`2`: `h10, h12`, plus `18` pane scrapes) and `U0` (`2`: `h17, h22`, plus `6` pane scrapes).

---

## 4. Seed-Separated Results: Train Seed `401` vs Train Seed `409`

### 4.1 Train Seed `401` (`R0/401` and `Rnew/401`)

#### Arm Outcomes (`N = 32` layouts)

| Arm | Active Ticks | Clean (`N=32`) | Clean SR | Collisions | `>=120mm` | Clean by Regime (`N / S / Y / SY`, each `/8`) | Mean `max_mm` | Mean `min_clr` (mm) | Mean Peak Lat F (N) | Mean `res_arm` (mm) | Mean `||u||` |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| **`U1/R0/401`** | 89 | **10 / 32** | **31.25%** | 3 | 13 | `6 / 4 / 0 / 0` | 73.66 | 6.44 | 2.62 | 0.784 | 0.092 |
| **`U1/Rnew/401`** | 89 | **17 / 32** | **53.12%** | **4** | 21 | `8 / 5 / 3 / 1` | 97.04 | 4.41 | 2.61 | 0.516 | 0.066 |
| **`U0/R0/401`** | 89 | **17 / 32** | **53.12%** | 10 | 27 | `8 / 5 / 2 / 2` | 118.82 | 3.05 | 5.75 | 0.795 | 0.095 |
| **`U0/Rnew/401`** | 89 | **15 / 32** | **46.88%** | 13 | 27 | `7 / 5 / 1 / 2` | 115.77 | 2.43 | 5.81 | 0.514 | 0.067 |

#### Paired Contrasts for Seed `401` (`result.json`, `B minus A`)

| Contrast (`B minus A`) | Before -> After | `W` | `D` | `(W−D)/N` (pp) | `rescue_rate` | `loss_rate` | Collision Δ | Wins | Losses |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| **`U1/Rnew/401 minus U1/R0/401`** *(Primary)* | 10 -> 17 | 8 | 1 | **+21.875** | 0.364 | 0.100 | **+1** | `h01, h11, h12, h18, h19, h25, h27, h30` | `h06` |
| **`U1/Rnew/401 minus U1/off`** | 18 -> 17 | 3 | 4 | **−3.125** | 0.214 | 0.222 | **−5** | `h11, h14, h27` | `h06, h22, h23, h26` |
| **`U1/Rnew/401 minus U1/slide`** | 14 -> 17 | 5 | 2 | **+9.375** | 0.278 | 0.143 | **−7** | `h11, h14, h18, h19, h27` | `h23, h26` |
| **`U1/R0/401 minus U1/off`** | 18 -> 10 | 1 | 9 | **−25.000** | 0.071 | 0.500 | **−6** | `h14` | `h01, h12, h18, h19, h22, h23, h25, h26, h30` |
| **`U0/Rnew/401 minus U0/R0/401`** *(Cross)* | 17 -> 15 | 2 | 4 | **−6.250** | 0.133 | 0.235 | **+3** | `h04, h06` | `h10, h13, h27, h32` |
| **`U0/Rnew/401 minus U0/off`** *(Transfer Cost)* | 18 -> 15 | 3 | 6 | **−9.375** | 0.214 | 0.333 | **+7** | `h04, h06, h22` | `h03, h10, h11, h13, h23, h31` |
| **`U0/R0/401 minus U0/off`** | 18 -> 17 | 3 | 4 | **−3.125** | 0.214 | 0.222 | **+4** | `h22, h27, h32` | `h03, h11, h23, h31` |

- **Seed `401` Cross-Upstream Interaction**:
  `[SR(U1, Rnew/401) − SR(U1, R0/401)] − [SR(U0, Rnew/401) − SR(U0, R0/401)] = (+21.875 pp) − (−6.250 pp) =` **`+28.125 pp`**.

---

### 4.2 Train Seed `409` (`R0/409` and `Rnew/409`)

#### Arm Outcomes (`N = 32` layouts)

| Arm | Active Ticks | Clean (`N=32`) | Clean SR | Collisions | `>=120mm` | Clean by Regime (`N / S / Y / SY`, each `/8`) | Mean `max_mm` | Mean `min_clr` (mm) | Mean Peak Lat F (N) | Mean `res_arm` (mm) | Mean `||u||` |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| **`U1/R0/409`** | 89 | **16 / 32** | **50.00%** | 9 | 24 | `8 / 6 / 2 / 0` | 120.65 | 2.25 | 5.44 | 0.437 | 0.066 |
| **`U1/Rnew/409`** | 89 | **14 / 32** | **43.75%** | 11 | 23 | `8 / 5 / 0 / 1` | 121.13 | 2.55 | 7.55 | 0.531 | 0.052 |
| **`U0/R0/409`** | 89 | **12 / 32** | **37.50%** | 8 | 20 | `7 / 4 / 1 / 0` | 102.61 | 4.39 | 6.08 | 0.434 | 0.065 |
| **`U0/Rnew/409`** | 89 | **14 / 32** | **43.75%** | 8 | 22 | `8 / 2 / 3 / 1` | 108.41 | 3.49 | 5.73 | 0.530 | 0.052 |

#### Paired Contrasts for Seed `409` (`result.json`, `B minus A`)

| Contrast (`B minus A`) | Before -> After | `W` | `D` | `(W−D)/N` (pp) | `rescue_rate` | `loss_rate` | Collision Δ | Wins | Losses |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| **`U1/Rnew/409 minus U1/R0/409`** *(Primary)* | 16 -> 14 | 1 | 3 | **−6.250** | 0.062 | 0.188 | **+2** | `h12` | `h07, h18, h23` |
| **`U1/Rnew/409 minus U1/off`** | 18 -> 14 | 0 | 4 | **−12.500** | 0.000 | 0.222 | **+2** | `[]` | `h06, h18, h19, h23` |
| **`U1/Rnew/409 minus U1/slide`** | 14 -> 14 | 1 | 1 | **0.000** | 0.056 | 0.071 | **0** | `h22` | `h23` |
| **`U1/R0/409 minus U1/off`** | 18 -> 16 | 1 | 3 | **−6.250** | 0.071 | 0.167 | **0** | `h07` | `h06, h12, h19` |
| **`U0/Rnew/409 minus U0/R0/409`** *(Cross)* | 12 -> 14 | 5 | 3 | **+6.250** | 0.250 | 0.250 | **0** | `h03, h11, h12, h21, h31` | `h10, h14, h23` |
| **`U0/Rnew/409 minus U0/off`** *(Transfer Cost)* | 18 -> 14 | 0 | 4 | **−12.500** | 0.000 | 0.222 | **+2** | `[]` | `h10, h18, h19, h23` |
| **`U0/R0/409 minus U0/off`** | 18 -> 12 | 1 | 7 | **−18.750** | 0.071 | 0.389 | **+2** | `h14` | `h03, h11, h12, h18, h19, h21, h31` |

- **Seed `409` Cross-Upstream Interaction**:
  `[SR(U1, Rnew/409) − SR(U1, R0/409)] − [SR(U0, Rnew/409) − SR(U0, R0/409)] = (−6.250 pp) − (+6.250 pp) =` **`−12.500 pp`**.

---

## 5. Cross-Upstream Interaction, `U0` Transfer Cost & Mechanism Diagnosis

### 5.1 Why the Interaction Flips Sign Between Seed `401` (`+28.125 pp`) and Seed `409` (`−12.500 pp`)
Inspecting the mean learned wrist residual translation vectors (`a_res[:, 0:3]` averaged across all 32 `U1` holdout layouts) explains the divergence between the two training seeds:

| Arm on `U1` | Early `t=0..23` Mean `(dx, dy, dz)` (mm) | Slide `t=24..77` Mean `(dx, dy, dz)` (mm) | `no_grip` (`N=32`) | `grip_lost` (`N=32`) | Collisions (`N=32`) | `short_no_collision` (`N=32`) | Clean (`N=32`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`U1/R1`** | `(+0.05, −0.64, +0.18)` | `(−0.01, −0.57, +0.21)` | 3 | 11 | 20 | 6 | 6 |
| **`U1/slide`** | `(+0.00, +0.00, +0.00)` | `(−0.01, −0.59, +0.21)` | 1 | 10 | 11 | 7 | 14 |
| **`U1/R0/401`** | `(+0.24, +0.70, +0.19)` | `(−0.02, +0.73, +0.17)` | **8** | **12** | **3** | **19** | 10 |
| **`U1/Rnew/401`** | `(−0.21, +0.28, +0.29)` | `(−0.25, +0.22, +0.32)` | **7** | 6 | **4** | 11 | **17** |
| **`U1/R0/409`** | `(+0.37, −0.20, +0.02)` | `(+0.40, −0.08, +0.02)` | 1 | 7 | 9 | 7 | 16 |
| **`U1/Rnew/409`** | `(+0.05, −0.37, −0.27)` | `(−0.02, −0.37, −0.33)` | 1 | 9 | 11 | 7 | 14 |

1. **Seed `401` learned a `+Y / +Z` conservative pull-back direction**:
   - Under `U0`, `R0/401`'s strong `+0.70 / +0.73 mm` `+Y` push helped pull 3 short doors past `120 mm` (`U0/R0/401 = 17/32`), **but under `U1`** that same `+Y` bias overshot/missed the handle (`8` `no_grip`, `12` `grip_lost`, **`19` `short_no_collision`**, only `3` collisions, `10/32` clean).
   - Trained on live `U1`, `Rnew/401` attenuated that `+Y` pull to `+0.28 / +0.22 mm` and shifted slightly outward (`−0.21 / −0.25 mm` in `X`), cutting collisions (`9 -> 4`, mean peak lateral force `11.06 N -> 2.61 N`) and rescuing `h11, h14, h27` (`17/32` clean). Consequently, seed `401`'s **`+28.125 pp`** interaction is **primarily driven by `U1/Rnew/401` outperforming `U1/R0/401` (`+21.875 pp`)**, with a secondary `−6.25 pp` `U0` transfer cost (`U0/Rnew/401` `15/32`, `+7` collisions vs `U0/off`, including `h10, h13, h27, h32` losses vs `U0/R0/401`).
2. **Seed `409` learned the opposite `−Y / −Z` direction**:
   - `Rnew/409` pushed `(−0.37 mm in Y, −0.27/−0.33 mm in Z)` — qualitatively milder than legacy `R1`'s `−0.64/−0.57 mm` `−Y` lag, avoiding `front_glass` crashes (`0` vs `2` for `R1`), yet still pushing the fingers closer to the pane (`11` collisions, `W = 0` rescues, `D = 4` losses vs `U1/off`), underperforming `U1/R0/409` (`+0.37/+0.40 mm` in `+X`, milder `−0.20/−0.08 mm` in `Y`, `16/32` clean).
   - Meanwhile on `U0`, `R0/409` degraded severely to `12/32` (`−18.75 pp` vs `U0/off`, 12 `short_no_collision`), whereas `Rnew/409` retained `14/32`, producing the **`−12.50 pp`** negative interaction.
3. **Why matched retraining alone did not surpass `off` under 240 episodes**: With only `200` active PPO episodes (`368–398` actor updates, `~24–31` clean training episodes per run) and `v1`'s vision-free `16×39` proprioceptive-only input, PPO can only learn a low-dimensional global bias rather than layout-conditioned handle/pane corrections — so one seed (`401`) lands in a safer collision-avoiding basin (`4` col, `17/32` clean, `−3.1 pp` vs `off`) while another seed (`409`) lands in a pane-scraping basin (`11` col, `14/32` clean, `−12.5 pp` vs `off`).

---

## 6. Stratified Rescue & Loss Analysis (by `off` Failure Type)

### 6.1 `U1` Arms Stratified by `U1/off` Event Type (`N = 32`)

| `U1/off` Stratum | `n` | `U1/off` | `U1/R1` | `U1/slide` | `U1/R0/401` | `U1/Rnew/401` | `U1/R0/409` | `U1/Rnew/409` | Layouts |
|---|---:|---|---|---|---|---|---|---|---|
| **`clean`** *(loss check)* | 18 | **18** (`0c, 0s`) | 6 (`11c, 1s`) | 14 (`2c, 2s`) | 9 (`0c, 9s`) | 14 (`1c, 3s`) | 15 (`2c, 1s`) | 14 (`2c, 2s`) | `h01,h02,h05,h06,h09,h10,h12,h13,h17..h19,h21..h23,h25,h26,h29,h30` |
| **`bad_after_grip`** | 7 | 0 (`7c`) | 0 (`7c`) | 0 (`7c`) | **1** (`3c, 3s`) | **1** (`3c, 3s`) | **1** (`6c, 0s`) | 0 (`7c`) | `h07, h08, h14, h15, h16, h31, h32` |
| **`bad_before_grip`** | 1 | 0 (`1c`) | 0 (`1c`) | 0 (`1c`) | 0 (`0c, 1s`) | **1** (`0c, 0s`) | 0 (`0c, 1s`) | 0 (`1c`) | `h11` |
| **`bad_no_grip`** | 1 | 0 (`1c`) | 0 (`1c`) | 0 (`1c`) | 0 (`0c, 1s`) | 0 (`0c, 1s`) | 0 (`1c`) | 0 (`1c`) | `h24` |
| **`short_no_collision`** | 5 | 0 (`5s`) | 0 (`5s`) | 0 (`5s`) | 0 (`5s`) | **1** (`0c, 4s`) | 0 (`5s`) | 0 (`5s`) | `h03, h04, h20, h27, h28` |
| **Total (`N = 32`)** | **32** | **18** (`9c, 5s`) | **6** (`20c, 6s`) | **14** (`11c, 7s`) | **10** (`3c, 19s`) | **17** (`4c, 11s`) | **16** (`9c, 7s`) | **14** (`11c, 7s`) | `h01..h32` |

*Format*: `clean_count (collisions` `c`, `short_no_collision` `s)`. *Note*: `U1/off` has `0` `bad_same_tick` layouts (rescue rate on `bad_same_tick` is **not estimable / `null`**). Among the `14` `U1/off` failures, `U1/Rnew/401` is the only arm rescuing more than 1 layout (`3/14 = 21.4%`: `h11` `bad_before_grip`, `h14` `bad_after_grip`, `h27` `short_no_collision`), whereas `U1/R1`, `U1/slide`, and `U1/Rnew/409` all have **`0/14` (`0.0%`)** rescue rate!

### 6.2 `U0` Arms Stratified by `U0/off` Event Type (`N = 32`)

| `U0/off` Stratum | `n` | `U0/off` | `U0/R1` | `U0/R0/401` | `U0/Rnew/401` | `U0/R0/409` | `U0/Rnew/409` | Layouts |
|---|---:|---|---|---|---|---|---|---|
| **`clean`** *(loss check)* | 18 | **18** (`0c, 0s`) | 13 (`2c, 3s`) | 14 (`4c, 0s`) | 12 (`6c, 0s`) | 11 (`3c, 4s`) | 14 (`2c, 2s`) | `h01..h03,h05,h09..h13,h17..h19,h21,h23,h25,h29..h31` |
| **`bad_after_grip`** | 6 | 0 (`6c`) | **1** (`5c`) | 0 (`6c`) | **1** (`5c`) | **1** (`5c`) | 0 (`6c`) | `h06, h07, h08, h14, h15, h16` |
| **`short_no_collision`** | 8 | 0 (`8s`) | 0 (`1c, 7s`) | **3** (`0c, 5s`) | **2** (`2c, 4s`) | 0 (`8s`) | 0 (`8s`) | `h04, h20, h22, h24, h26, h27, h28, h32` |
| **Total (`N = 32`)** | **32** | **18** (`6c, 8s`) | **14** (`8c, 10s`) | **17** (`10c, 5s`) | **15** (`13c, 4s`) | **12** (`8c, 12s`) | **14** (`8c, 10s`) | `h01..h32` |

*Note*: `U0/off` has `0` `bad_before_grip`, `bad_no_grip`, and `bad_same_tick` layouts (rescue rates on those strata are **not estimable / `null`**).

---

## 7. Per-Block (`k1..k8`) & Per-Regime Breakdown

### 7.1 Clean Counts by Geometric Block (`k1..k8`, 4 layouts per block)

| Arm | `k1` (`+,+,+`) | `k2` (`+,+,-`) | `k3` (`+,-,+`) | `k4` (`+,-,-`) | `k5` (`-,+,+`) | `k6` (`-,+,-`) | `k7` (`-,-,+`) | `k8` (`-,-,-`) | Total (`/32`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`U1/off`** | 2 | 2 | 3 | 1 | 3 | 3 | 2 | 2 | **18** |
| **`U1/R1`** | 0 | 0 | 0 | 0 | 2 | 1 | 2 | 1 | **6** |
| **`U1/slide`** | 2 | 1 | 3 | 1 | 1 | 2 | 2 | 2 | **14** |
| **`U1/R0/401`** | 1 | 2 | 2 | 2 | 1 | 1 | 0 | 1 | **10** |
| **`U1/Rnew/401`** | 2 | 1 | **4** | 2 | 3 | 1 | 2 | 2 | **17** |
| **`U1/R0/409`** | 2 | 2 | 2 | 1 | 2 | 3 | 2 | 2 | **16** |
| **`U1/Rnew/409`** | 2 | 1 | 3 | 1 | 1 | 2 | 2 | 2 | **14** |
| **`U0/off`** | 3 | 1 | **4** | 1 | 3 | 2 | 1 | 3 | **18** |
| **`U0/R1`** | 2 | 2 | **4** | 1 | 1 | 1 | 1 | 2 | **14** |
| **`U0/R0/401`** | 2 | 1 | 3 | 1 | 3 | 2 | 2 | 3 | **17** |
| **`U0/Rnew/401`** | 3 | 2 | 2 | 0 | 3 | 2 | 1 | 2 | **15** |
| **`U0/R0/409`** | 2 | 1 | 2 | 2 | 1 | 1 | 1 | 2 | **12** |
| **`U0/Rnew/409`** | 3 | 1 | 3 | 1 | 1 | 1 | 1 | 3 | **14** |

### 7.2 Signed `net_count_by_block` (`B minus A`, layout count delta in each block)

| Contrast (`B minus A`) | `k1` | `k2` | `k3` | `k4` | `k5` | `k6` | `k7` | `k8` | Sum (`W−D`) | Blocks Positive / Zero / Negative |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **`U1/Rnew/401 minus U1/R0/401`** | +1 | −1 | +2 | 0 | +2 | 0 | +2 | +1 | **+7** | `5 / 2 / 1` |
| **`U1/Rnew/401 minus U1/off`** | 0 | −1 | +1 | +1 | 0 | −2 | 0 | 0 | **−1** | `2 / 4 / 2` |
| **`U1/Rnew/401 minus U1/slide`** | 0 | 0 | +1 | +1 | +2 | −1 | 0 | 0 | **+3** | `3 / 4 / 1` |
| **`U1/Rnew/409 minus U1/R0/409`** | 0 | −1 | +1 | 0 | −1 | −1 | 0 | 0 | **−2** | `1 / 4 / 3` |
| **`U1/Rnew/409 minus U1/off`** | 0 | −1 | 0 | 0 | −2 | −1 | 0 | 0 | **−4** | `0 / 5 / 3` |
| **`U1/Rnew/409 minus U1/slide`** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | **0** | `0 / 8 / 0` |
| **`U1/R1 minus U1/off`** | −2 | −2 | −3 | −1 | −1 | −2 | 0 | −1 | **−12** | `0 / 1 / 7` |
| **`U1/slide minus U1/off`** | 0 | −1 | 0 | 0 | −2 | −1 | 0 | 0 | **−4** | `0 / 5 / 3` |
| **`U0/Rnew/401 minus U0/R0/401`** | +1 | +1 | −1 | −1 | 0 | 0 | −1 | −1 | **−2** | `2 / 2 / 4` |
| **`U0/Rnew/409 minus U0/R0/409`** | +1 | 0 | +1 | −1 | 0 | 0 | 0 | +1 | **+2** | `3 / 4 / 1` |

- **Geometric sign structure**: Legacy `U1/R1` fails catastrophically on **all four `+X` blocks (`k1..k4`: `0/16` clean!)**, dropping `8/16 -> 0/16` relative to `U1/off`. Both `U1/Rnew/401` (`9/16` on `k1..k4`, beating `U1/off`'s `8/16`) and `U1/Rnew/409` (`7/16`) eliminate that `+X` collapse, while `U1/Rnew/401`'s losses cluster in `k6` (`−X, +Y, −yaw`, `−2` layouts `h22, h23` to missed grip) and `U1/Rnew/409`'s losses cluster in `k5` (`h18, h19`).
- **Per-regime preservation (`normal`, `n = 8`)**: Both `U1/Rnew/401` (`8/8`) and `U1/Rnew/409` (`8/8`) preserve 100% `normal` performance (matching `U1/off = 8/8` and `U1/slide = 8/8`, vs `U1/R1 = 2/8` and `U1/R0/401 = 6/8`). However, on `shift` (`n = 8`), `U1/off` achieves `7/8`, whereas both `Rnew/401` (`5/8`) and `Rnew/409` (`5/8`) drop by 2 layouts.

---

## 8. Representative Paired Visual Comparisons

Three representative cases were re-rendered strictly **after** all 416 scored rollouts completed (using `record_video=True` in the same Isaac Sim session; all scoring metrics and `result.json` strictly come from the video-free 416-rollout run):

1. **Case 1 — `U1` `Rnew/401` Rescue vs `R0/401` & `off` (`h27`, `k7/yaw`, `dx=−4.14mm, dy=−3.90mm, yaw=+4.31°`)**:
   - In the scored video-free run, `U1/off` (`107.7 mm`), `U1/slide` (`119.4 mm`), and `U1/R0/401` (`56.3 mm`, early grip slip) all fall short without collision, whereas **`U1/Rnew/401` reaches `125.25 mm` (`CLEAN`, `0` col)** by sustaining grip through the high-yaw slide.
   - *Post-scoring video replay transparency note*: On this borderline high-yaw layout (`+4.31°`), enabling extra per-tick video flushes (`record_video=True`) perturbed handle slip on `U1/Rnew/401` (`vis_max_mm = 101.88 mm`, `SHORT`, `Δ = 23.37 mm`) and `U1/off` (`99.27 mm`, `Δ = 8.43 mm`), whereas `U1/R0/401` remained severely short (`47.24 mm`). This illustrates precisely why `PROTOCOL.md` mandates `record_video=False` during scoring.

![Case 1: U1 Rnew Win vs R0/off on h27 (seed 401)](media/e_case_1_u1_rnew_win_h27_s401.png)

2. **Case 2 — `U0` Cross-Upstream Transfer Cost (`h10`, `k3/shift`, `dx=+15.64mm, dy=−16.40mm, yaw=+0.76°`)**:
   - Under `U0`, `U0/off` (`138.0 mm`), `U0/R1` (`132.4 mm`), and `U0/R0/409` (`135.6 mm`) all succeed cleanly (`0` col), whereas **`U0/Rnew/409` scrapes `right_door/pane` at `t = 71`** (`133.6 mm`, `COL`, matched identically in replay at `t = 72`, `133.25 mm`, `Δ = 0.35 mm`). Notably, on `U1`, `Rnew/409` was clean on `h10` (`134.1 mm`) — a direct example of cross-upstream transfer cost.

![Case 2: U0 Cross-Upstream Transfer Cost on h10 (seed 409)](media/e_case_2_u0_transfer_h10_s409.png)

3. **Case 3 — `U1` Missed-Grip Regression of Seed `401` (`h23`, `k6/yaw`, `dx=−3.78mm, dy=+4.29mm, yaw=−4.38°`)**:
   - Both `U1/off` (`138.0 mm`, `CLEAN`) and `U1/slide` (`138.0 mm`, `CLEAN`) cleanly hook and open the door (reproduced to `0.000 mm` diff in replay), whereas **both `U1/R0/401` (`0.0 mm`, `no_grip`) and `U1/Rnew/401` (`0.01 mm`, `no_grip`)** drift past the handle due to seed `401`'s `+Y / +Z` approach bias (`Δ ≤ 0.007 mm` in replay).

![Case 3: U1 Contrast Case on h23 (seed 401)](media/e_case_3_u1_contrast_h23_s401.png)

---

## 9. Full 32-Layout Outcome Tables (`h01..h32`)

<details>
<summary>Full 32-Layout × 7-Arm Matrix on Test Upstream U1 (`L_under`)</summary>

| Layout | Block / Regime | `U1/off` | `U1/R1` | `U1/slide` | `U1/R0/401` | `U1/Rnew/401` | `U1/R0/409` | `U1/Rnew/409` |
|---|---|---|---|---|---|---|---|---|
| `h01` | `k1/normal` | **C 125** | PN@37 (132) | **C 124** | S 18 | **C 131** | **C 126** | **C 124** |
| `h02` | `k1/shift` | **C 127** | S 117 | **C 123** | **C 127** | **C 123** | **C 123** | **C 123** |
| `h03` | `k1/yaw` | S 116 | S 112 | S 115 | S 37 | S 90 | S 109 | S 112 |
| `h04` | `k1/shift_yaw` | S 48 | S 63 | S 57 | S 64 | S 84 | S 75 | S 61 |
| `h05` | `k2/normal` | **C 138** | PN@66 (135) | **C 135** | **C 138** | **C 135** | **C 130** | **C 131** |
| `h06` | `k2/shift` | **C 138** | PN@33 (138) | PN@66 (128) | **C 135** | PN@66 (133) | PN@75 (131) | PN@55 (130) |
| `h07` | `k2/yaw` | PN@66 (138) | PN@68 (138) | PN@68 (138) | S 0 | S 0 | **C 138** | PN@66 (136) |
| `h08` | `k2/shift_yaw` | PN@55 (138) | PN@38 (138) | PN@52 (138) | PN@69 (138) | PN@56 (138) | PN@64 (138) | PN@36 (138) |
| `h09` | `k3/normal` | **C 131** | PN@36 (136) | **C 127** | **C 136** | **C 132** | **C 131** | **C 126** |
| `h10` | `k3/shift` | **C 132** | FG@32 (131) | **C 133** | **C 132** | **C 130** | **C 135** | **C 134** |
| `h11` | `k3/yaw` | PN@33 (126) | PN@36 (112) | PN@34 (117) | S 58 | **C 126** | S 116 | PN@35 (119) |
| `h12` | `k3/shift_yaw` | **C 129** | FG@34 (111) | **C 125** | S 117 | **C 125** | PN@32 (129) | **C 124** |
| `h13` | `k4/normal` | **C 137** | PN@76 (131) | **C 128** | **C 135** | **C 134** | **C 133** | **C 128** |
| `h14` | `k4/shift` | PN@65 (134) | PN@34 (132) | PN@46 (136) | **C 135** | **C 134** | PN@48 (133) | PN@38 (137) |
| `h15` | `k4/yaw` | PN@64 (138) | PN@63 (138) | PN@64 (138) | S 0 | S 0 | PN@65 (138) | PN@62 (138) |
| `h16` | `k4/shift_yaw` | PN@36 (138) | PN@34 (138) | PN@35 (138) | PN@47 (138) | PN@40 (138) | PN@31 (138) | PN@36 (138) |
| `h17` | `k5/normal` | **C 130** | **C 132** | **C 122** | **C 136** | **C 132** | **C 124** | **C 122** |
| `h18` | `k5/shift` | **C 123** | **C 134** | S 118 | S 0 | **C 132** | **C 121** | S 120 |
| `h19` | `k5/yaw` | **C 122** | PN@37 (115) | PN@35 (115) | S 99 | **C 125** | S 115 | S 115 |
| `h20` | `k5/shift_yaw` | S 112 | S 108 | S 111 | S 22 | S 106 | S 99 | S 112 |
| `h21` | `k6/normal` | **C 129** | PN@81 (137) | **C 133** | **C 138** | **C 137** | **C 129** | **C 136** |
| `h22` | `k6/shift` | **C 123** | **C 132** | S 13 | S 0 | S 0 | **C 122** | **C 120** |
| `h23` | `k6/yaw` | **C 138** | PN@74 (138) | **C 138** | S 0 | S 0 | **C 138** | PN@81 (138) |
| `h24` | `k6/shift_yaw` | PN@79 (16) | PN@79 (38) | PN@79 (28) | S 0 | S 0 | PN@79 (30) | PN@79 (32) |
| `h25` | `k7/normal` | **C 129** | **C 129** | **C 124** | S 37 | **C 135** | **C 135** | **C 125** |
| `h26` | `k7/shift` | **C 134** | **C 121** | **C 125** | S 0 | S 0 | **C 127** | **C 127** |
| `h27` | `k7/yaw` | S 108 | S 116 | S 119 | S 56 | **C 125** | S 111 | S 120 |
| `h28` | `k7/shift_yaw` | S 61 | S 95 | S 74 | S 13 | S 44 | S 46 | S 61 |
| `h29` | `k8/normal` | **C 137** | PN@72 (132) | **C 129** | **C 137** | **C 138** | **C 132** | **C 138** |
| `h30` | `k8/shift` | **C 138** | **C 131** | **C 134** | S 75 | **C 138** | **C 133** | **C 134** |
| `h31` | `k8/yaw` | PN@66 (138) | PN@58 (138) | PN@66 (138) | PN@66 (138) | PN@62 (138) | PN@64 (138) | PN@61 (138) |
| `h32` | `k8/shift_yaw` | PN@65 (138) | PN@55 (138) | PN@64 (138) | S 0 | S 0 | PN@64 (138) | PN@61 (138) |

</details>

<details>
<summary>Full 32-Layout × 6-Arm Matrix on Test Upstream U0 (`U0_clean_local_fixed10`)</summary>

| Layout | Block / Regime | `U0/off` | `U0/R1` | `U0/R0/401` | `U0/Rnew/401` | `U0/R0/409` | `U0/Rnew/409` |
|---|---|---|---|---|---|---|---|
| `h01` | `k1/normal` | **C 132** | **C 133** | **C 132** | **C 130** | **C 134** | **C 133** |
| `h02` | `k1/shift` | **C 128** | **C 125** | **C 131** | **C 128** | **C 127** | **C 127** |
| `h03` | `k1/yaw` | **C 125** | S 119 | PN@35 (125) | PN@34 (124) | S 103 | **C 127** |
| `h04` | `k1/shift_yaw` | S 100 | S 72 | S 119 | **C 121** | S 99 | S 118 |
| `h05` | `k2/normal` | **C 136** | **C 135** | **C 132** | **C 132** | **C 136** | **C 134** |
| `h06` | `k2/shift` | PN@41 (136) | PN@50 (135) | PN@31 (136) | **C 138** | PN@32 (134) | PN@32 (136) |
| `h07` | `k2/yaw` | PN@70 (138) | **C 138** | PN@64 (138) | PN@67 (138) | PN@72 (138) | PN@63 (138) |
| `h08` | `k2/shift_yaw` | PN@42 (138) | PN@45 (138) | PN@35 (138) | PN@37 (138) | PN@40 (138) | PN@39 (138) |
| `h09` | `k3/normal` | **C 135** | **C 136** | **C 132** | **C 131** | **C 138** | **C 134** |
| `h10` | `k3/shift` | **C 138** | **C 132** | **C 135** | PN@72 (135) | **C 136** | PN@71 (134) |
| `h11` | `k3/yaw` | **C 126** | **C 128** | PN@33 (127) | PN@33 (127) | S 106 | **C 125** |
| `h12` | `k3/shift_yaw` | **C 131** | **C 128** | **C 130** | **C 127** | PN@29 (131) | **C 129** |
| `h13` | `k4/normal` | **C 134** | **C 132** | **C 133** | PN@75 (132) | **C 134** | **C 132** |
| `h14` | `k4/shift` | PN@61 (138) | PN@50 (138) | PN@32 (138) | PN@33 (138) | **C 138** | PN@38 (138) |
| `h15` | `k4/yaw` | PN@68 (138) | PN@71 (138) | PN@74 (138) | PN@56 (138) | PN@72 (138) | PN@61 (138) |
| `h16` | `k4/shift_yaw` | PN@40 (138) | PN@38 (138) | PN@35 (138) | PN@33 (138) | PN@45 (138) | PN@35 (138) |
| `h17` | `k5/normal` | **C 135** | FG@38 (31) | **C 131** | **C 138** | **C 137** | **C 134** |
| `h18` | `k5/shift` | **C 134** | S 0 | **C 131** | **C 129** | S 54 | S 101 |
| `h19` | `k5/yaw` | **C 121** | **C 124** | **C 125** | **C 127** | S 89 | S 120 |
| `h20` | `k5/shift_yaw` | S 53 | S 56 | S 62 | S 92 | S 38 | S 63 |
| `h21` | `k6/normal` | **C 138** | **C 137** | **C 136** | **C 138** | FG@35 (127) | **C 138** |
| `h22` | `k6/shift` | S 0 | FG@37 (86) | **C 134** | **C 132** | S 0 | S 0 |
| `h23` | `k6/yaw` | **C 138** | PN@77 (138) | PN@67 (138) | PN@70 (138) | **C 138** | PN@71 (138) |
| `h24` | `k6/shift_yaw` | S 0 | S 0 | S 0 | S 0 | S 0 | S 0 |
| `h25` | `k7/normal` | **C 138** | **C 138** | **C 136** | **C 136** | **C 138** | **C 138** |
| `h26` | `k7/shift` | S 0 | S 0 | S 0 | S 0 | S 0 | S 0 |
| `h27` | `k7/yaw` | S 97 | S 95 | **C 126** | PN@33 (127) | S 84 | S 107 |
| `h28` | `k7/shift_yaw` | S 0 | S 0 | S 13 | S 10 | S 0 | S 0 |
| `h29` | `k8/normal` | **C 138** | **C 133** | **C 134** | **C 134** | **C 135** | **C 134** |
| `h30` | `k8/shift` | **C 138** | S 0 | **C 138** | **C 138** | **C 138** | **C 138** |
| `h31` | `k8/yaw` | **C 138** | **C 138** | PN@65 (138) | PN@62 (138) | PN@74 (138) | **C 138** |
| `h32` | `k8/shift_yaw` | S 0 | S 0 | **C 138** | PN@71 (14) | S 0 | S 0 |

</details>

*Legend: `C <mm>` = strict clean (`max_mm >= 120` & `0` col); `PN@t (<mm>)` = `right_door/pane` collision at tick `t`; `FG@t (<mm>)` = `front_glass` collision at tick `t`; `S <mm>` = `short_no_collision`.*

---

## 10. Execution, Numerical Hygiene & Deliverable Audit

- **Runtime & Hardware**: Single RTX 5090, single Isaac Sim 5.1 session (`batch=1`, `20 Hz` control / `240 Hz` physics, `89` ticks `0..88`), `5,022.0 s` (`1h 23m 42s`, `~11.6 s/ep` scored + 12 post-scoring visual replays), peak VRAM **`4,919 / 32,607 MiB`**, post-exit idle VRAM **`22 MiB`**.
- **Determinism & Hygiene**:
  - Exogenous RF noise stream indexed strictly by `(layout_idx, tick)`: `seed = 700000 + layout_idx * 1000 + tick` (independent of arm call count).
  - `non_finite_count = 0` across all `416` scored episodes; exact `active_ticks` (`0` for `off`, `54` for `slide`, `89` for `R1/R0/Rnew`).
  - *Reset checksum note*: Identical `(init_q13, balance_offset_xyz, balance_yaw_deg, seed)` are passed to `bce.reset(settle_steps=24)` for all 13 arms per layout; as documented in Stage `D` §2.3, sub-micron PhysX settle velocity jitter (`~1e-6`) causes bitwise `float64` `reset_sha256` hashes to vary across resets while initial geometry stays within the `~0.4–1.0 mm` post-step-0 simulator noise floor (`max t=0 wrist spread 0.98 mm`, `door spread 0.009 mm`).
- **Official Verifier Command (Exit `0`)**:
  ```bash
  python -B exchange/to-ubuntu/004-residual/paired04.py main \
    exchange/to-ubuntu/004-residual/holdout.csv \
    exchange/from-ubuntu/004-residual/E/rollouts.csv \
    > exchange/from-ubuntu/004-residual/E/result.json
  ```
- **Staged Deliverables in `E/`**:
  - `rollouts.csv` (`416` rows, exact 26 columns `paired04.HEAD`, LF)
  - `result.json` (`paired04.py main` EXIT `0`, LF)
  - `events.csv` (`416` rows with full contact, clearance, lateral force, residual magnitude, IK, timing, and elapsed telemetry, LF)
  - `report.md` (this Stage `E` cross-evaluation report, LF)
  - `media/` (`841.3 KB` total `< 1.5 MB`): `e_holdout_416_summary.png` (`350.3 KB`), `e_case_1_u1_rnew_win_h27_s401.png` (`162.4 KB`), `e_case_2_u0_transfer_h10_s409.png` (`164.0 KB`), `e_case_3_u1_contrast_h23_s401.png` (`164.6 KB`).
