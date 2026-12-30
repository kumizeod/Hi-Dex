# 007-preview Stage G Report — 64-Rollout Real Clearance Transfer (`stock` vs `guard2`)

Stage G evaluates **intra-mechanism geometry transfer** across all **16 layouts** (`8` anchors `G01..G08` × `{stock, guard2}`) and **4 arms `{A, N, P, O}`** (`64` rollouts, executed in strict ascending `order.csv` `job 433..496` order inside a single Isaac Sim 5.1 session on RTX 5090, `11.7 min`). All frozen Stage D assets were verified unchanged (`common07.py` SHA-256 `8733a7f163896bf9...`, `config_id = 9deb844c9bb11df5`, `template_id = 9b03b6fee0025f12`, `D/cad.json`, `shared_prefix_replay_exact_r24`), zero parameters were tuned on Stage G, and `score07.py G` passes with zero errors (`result.json` is exact stdout).

---

## Executive Verdict (Honest Transfer Assessment)

1. **Did `guard2` create real physical clearance and controller decision differences?** **YES — clearly and reproducibly.**
   - **Real PhysX clearance dropped as expected**: thickening the right sliding pane by `+2.0 mm` along `-n` reduced live minimum PhysX finger-to-pane clearance (`min_pane_clr_mm`) by **`-1.65 to -2.17 mm`** across the untouched anchors (`G03: -1.65 mm`, `G05: -1.75 mm`, `G07: -2.17 mm`, `G08: -2.03 mm` on arm `A`). Across all 8 anchors (`guard2 − stock`), median `Δmin_pane_clr` was **`-1.01 mm` (`A`), `-0.92 mm` (`N`), `-1.33 mm` (`P`), `-1.36 mm` (`O`)** — and **`-1.65 / -1.34 / -1.64 / -1.60 mm`** excluding the visual branch flip on `G02`.
   - **CAD-driven decision shifts responded directly to `guard2`**:
     - On **`G01`** (`near, +4.5°`, baseline `A` collides with `right_door/pane` on both fixtures), all three geometry arms automatically shifted **`-1.5 mm`** further away from the thickened glass (`N: -3.0 -> -4.5 mm`, `P/O: -3.5 -> -5.0 mm`), preserving clean opening (`124.7–125.1 mm`) with positive live PhysX clearance (`+0.84` / `+1.24` / `+1.11 mm`) and zero collisions.
     - On **`G06`** (`far, +4.5°`), `guard2` pushed the required clearance past the `[-6, +6] mm` correction budget (`infeasible = 1` for `N/P/O`): `P` and `O` saturated at `-4.0 -> -6.0 mm` (`clear1 = -0.26 mm`), avoiding the `70.3 N` `front_glass` jam and leaving only a mild `0.8–1.0 N`, `3`-tick pane graze (`123.8–124.2 mm` opened), whereas `N` fell back to `u = 0.0 mm` (`+6.0 mm` shift vs `stock`'s `-6.0 mm`) because its non-monotonic current-state table made `u = -6.0` look worse than `u = 0.0`, slamming into `front_glass` (`62.0 N`, `56` bad steps, `never_gripped`).
     - On **`G05`** (`far, -4.5°`), `guard2` lowered live `A` clearance from `+2.73` to `+0.98 mm`: `P/O` stayed at `u = 0.0 mm` (clean `138.0 mm`), while `N` raised a false alarm (`c0N = -0.39 mm`) and shifted `0.0 -> -1.5 mm` (still clean `138.0 mm`).
2. **Did `P` causally separate from `A`, `N`, or `O` on Stage G?**
   - **`P` vs `A` (baseline)**: **YES on `stock`, modestly positive on `guard2`.** `P − A = +3/8 (+37.5%, 95% CI [+12.5%, +75.0%])` on `stock` (`3/3` collisions prevented, `0` damage) and **`+1/8 (+12.5%, 95% CI [0.0%, +37.5%])`** on `guard2` (`G01t` rescued, `0` damage; `G06t` exceeded the `6 mm` budget).
   - **`P` vs `N` (primary) and `P` vs `O`**: **NO causal separation in binary clean success.**
     - On **`stock`**, `P` and `N` tied **`7/8 vs 7/8`** (`P − N = 0/8`, `0W/0L`); `P − O` was nominally `+1/8` (`G07s`), but both `P` and `O` chose **`u = 0.0 mm`** (`120.42 mm` vs `119.35 mm`, pure `120 mm` threshold jitter).
     - On **`guard2`**, `P` led `N` nominally **`6/8 vs 5/8`** (`P − N = +1/8`, `W = G07t`, `L = 0`, 95% CI `[0.0%, +37.5%]`), **but `G07t` also had `u_P == u_N == 0.0 mm`** (`120.41 mm` vs `117.89 mm` threshold jitter), and `P` tied `O` **`6/8 vs 6/8`** (`P − O = 0/8`).
     - *Where `P` did separate mechanistically from `N` on `guard2`*: (a) **shadow collision warning** on `A` (`P` kept `100%` recall and `100%` precision with `0` clean flags, while `N` dropped to `66.7%` precision with a false alarm on clean `G05t`), and (b) **graceful degradation on infeasible `G06t`** (`P` shifted `-6.0 mm`, `0.8 N` graze, `3` bad steps, `123.8 mm` opened vs `N` `u = 0.0 mm`, `62.0 N` jam, `56` bad steps, `never_gripped`), though neither met the binary `clean` bar on `G06t`.
3. **Important visual-policy confound documented on `G02`**: Because `guard2` thickens both the collision and rendered transparent glass in-place (`3 mm -> 5 mm`), closed-door RGB-D handle registration stayed unchanged (`est_h_diff = 0.002 mm`), **but** the altered glass refraction in live RTX RGB frames switched `Base_under` to a wider-clearance approach mode on `G02t` (`pre24_palm_diff = 9.15 mm`, `r24_base_dx = +15.69 mm`), turning `A` from `COL@30 (79.3 N)` on `G02s` into `clean (132.2 mm, clr = +3.98 mm)` on `G02t` with `u = 0.0 mm` across all 4 arms. This explains why `A` clean rate rose nominally from `4/8 (stock)` to `5/8 (guard2)` despite `guard2` being geometrically tighter.

![Stage G 64-Rollout Summary](media/g_summary_64.png)

---

## 1. Fixture & Perception Verification (`stock` vs `guard2`)

- **Physical & static CAD consistency (`D/cad.json`)**:
  - `stock`: right door pane `X_bal in [92.5, 95.5] mm` (`3.0 mm` thick, `right_pane_outer_n_mm = 5.5 mm`, `exposed_handle_n_mm = 11.0 mm`, CAD SHA-256 `b4cb2a7b...`).
  - `guard2`: modified **in-place** on `/World/Balance/Links/right_door/{Collisions,Visuals}/pane` (no duplicate overlapping collider) with collision `translate_x = +1.0 mm`, `scale_x = 5.0 mm` (`visual_scale_x = 1.6667`, `right_pane_outer_n_mm = 3.5 mm`, `exposed_handle_n_mm = 9.0 mm`, CAD SHA-256 `a80544a2...`). Back glass surface fixed (`8.5 mm`); door mass, inertia, friction (`static=0.85`, `dynamic=0.40`, `damping=0.95`), and collision whitelist unchanged. Static CAD full-stroke (`0..138 mm`) and threshold reachability were verified free in Stage D (`D/cad.json` `guard2_static_cad_audit`).
  - Static CAD selection uses strictly the known assembly spec `lay["fixture"]`; simulator ground-truth pose, clearance, and collision are never read by the controller.
- **Fresh closed-door RGB-D capture & registration (`16/16` succeeded, `0` fallbacks)**:
  - Every `stock` (`Gxxs`) and `guard2` (`Gxxt`) layout captured its own fresh closed-door RGB-D image (`distinct_rgbd_capture = true` and `stock_image_id != guard2_image_id` on **`8/8`** anchors; `reset_id` unique across all `16` layouts; `q0_id` and `noise_id` shared strictly within each anchor).
  - **`stock` (`n = 8`)**: `8/8` RGB-D (`0` fallback); handle 3D error med **`0.8606 mm`** / max **`1.0344 mm`**; rail axis error med **`0.0150°`** / max **`0.0283°`**.
  - **`guard2` (`n = 8`)**: `8/8` RGB-D (`0` fallback); handle 3D error med **`0.8591 mm`** / max **`1.0318 mm`**; rail axis error med **`0.0136°`** / max **`0.0341°`**.
  - Anchor-paired handle localization difference `||h_guard2 - h_stock||`: `0.000–0.018 mm` across all 8 anchors (thickening the transparent glass did not degrade opaque-rail/handle RGB-D registration).

---

## 2. `stock` vs `guard2` Outcomes & Paired Contrasts (`score07.py G`)

### 2.1 Arm Performance by Fixture (`n = 8` Layouts Each)

| Fixture | Arm | Clean (`/8`) | Collision (`pre / 24-33 / 34 / >34`) | `never_gripped` | Opened `>=120 mm` | Active (`u != 0`) | Mean `\|u\|` (mm) | Med / Mean Min Pane Clr (mm) | `ΔMin Clr` (`g2−s`) Med / Mean | Peak Lat `p95 / max` (N) | Bad Steps | Infeasible |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`stock`** | **A** | `4` (`50.0%`) | `3` (`0 / 3 / 0 / 0`) | `1` | `7` | `0` | `0.000` | `+2.70 / +3.87` | — | `53.73 / 79.25` | `37` | `0` |
| **`stock`** | **N** | `7` (`87.5%`) | `0` (`0 / 0 / 0 / 0`) | `1` | `7` | `4` | `1.688` | `+2.82 / +3.97` | — | `2.52 / 2.89` | `0` | `1` (`G06s`) |
| **`stock`** | **P** | `7` (`87.5%`) | `0` (`0 / 0 / 0 / 0`) | `1` | `7` | `4` | `2.188` | `+2.71 / +3.55` | — | `3.14 / 4.00` | `0` | `1` (`G02s`) |
| **`stock`** | **O** | `6` (`75.0%`) | `0` (`0 / 0 / 0 / 0`) | `1` | `6` | `3` | `1.688` | `+2.65 / +4.04` | — | `2.63 / 3.05` | `0` | `1` (`G02s`) |
| **`guard2`** | **A** | `5` (`62.5%`) | `2` (`0 / 2 / 0 / 0`) | `1` | `7` | `0` | `0.000` | `+2.85 / +3.34` | `-1.01 / -0.53` (`-1.65` excl `G02`) | `46.91 / 70.29` | `39` | `0` |
| **`guard2`** | **N** | `5` (`62.5%`) | `1` (`0 / 1 / 0 / 0`) | `2` | `5` | `3` | `1.188` | `+2.98 / +3.32` | `-0.92 / -0.65` (`-1.34` excl `G02`) | `41.47 / 61.96` | `56` | `1` (`G06t`) |
| **`guard2`** | **P** | `6` (`75.0%`) | `1` (`0 / 1 / 0 / 0`) | `1` | `7` | `3` | `1.875` | `+2.81 / +2.83` | `-1.33 / -0.72` (`-1.64` excl `G02`) | `3.36 / 3.39` | `3` | `1` (`G06t`) |
| **`guard2`** | **O** | `6` (`75.0%`) | `1` (`0 / 1 / 0 / 0`) | `1` | `7` | `2` | `1.375` | `+2.71 / +3.24` | `-1.36 / -0.80` (`-1.60` excl `G02`) | `3.18 / 3.29` | `3` | `1` (`G06t`) |

*Near-threshold `[119, 121] mm` episodes*: `G07s` on all 4 arms (`A=120.26`, `N=120.41`, `P=120.42`, `O=119.35`) and `G07t` on `A/P/O` (`120.30 / 120.41 / 120.28`, with `N=117.89`).

### 2.2 Paired Contrasts (`stock` vs `guard2`, `8`-Anchor Cluster Bootstrap `10,000` Resamples)

| Fixture | Contrast | Net (`W − L`) | Clean Diff (`95% CI`) | Rescue Rate | Damage Rate | Col `Δ` (Prev / Caus) | `miss` `Δ` | Wins / Losses IDs & Causal Note |
|---|---|---:|---:|---:|---:|---:|---:|---|
| **`stock`** | **`P − N`** | **`0/8` (`0−0`)** | `0.0%` (`[0.0%, 0.0%]`) | `0.0%` (`0/1`) | `0.0%` (`0/7`) | `0.0%` (`0 / 0`) | `0.0%` | Exact tie on all 8 layouts |
| **`stock`** | **`P − A`** | **`+3/8` (`3−0`)** | `+37.5%` (`[+12.5%, +75.0%]`) | `75.0%` (`3/4`) | `0.0%` (`0/4`) | `-37.5%` (`3 / 0`) | `0.0%` | **Causal**: W `G01s, G02s, G06s` |
| **`stock`** | **`P − O`** | `+1/8` (`1−0`) | `+12.5%` (`[0.0%, +37.5%]`) | `50.0%` (`1/2`) | `0.0%` (`0/6`) | `0.0%` (`0 / 0`) | `0.0%` | **Non-causal**: W `G07s` (`u_P=u_O=0`, `120.42` vs `119.35`) |
| **`stock`** | **`N − A`** | `+3/8` (`3−0`) | `+37.5%` (`[+12.5%, +75.0%]`) | `75.0%` (`3/4`) | `0.0%` (`0/4`) | `-37.5%` (`3 / 0`) | `0.0%` | **Causal**: W `G01s, G02s, G06s` |
| **`stock`** | **`O − A`** | `+2/8` (`3−1`) | `+25.0%` (`[-25.0%, +75.0%]`) | `75.0%` (`3/4`) | `25.0%` (`1/4`) | `-37.5%` (`3 / 0`) | `0.0%` | W `G01s, G02s, G06s`; L `G07s` (`u=0` noise) |
| **`guard2`** | **`P − N`** | **`+1/8` (`1−0`)** | `+12.5%` (`[0.0%, +37.5%]`) | `33.3%` (`1/3`) | `0.0%` (`0/5`) | `0.0%` (`0 / 0`) | `-12.5%` | **Non-causal**: W `G07t` (`u_P=u_N=0`, `120.41` vs `117.89`) |
| **`guard2`** | **`P − A`** | **`+1/8` (`1−0`)** | `+12.5%` (`[0.0%, +37.5%]`) | `33.3%` (`1/3`) | `0.0%` (`0/5`) | `-12.5%` (`1 / 0`) | `0.0%` | **Causal**: W `G01t` (`u=-5.0 mm` prevents pane col) |
| **`guard2`** | **`P − O`** | `0/8` (`0−0`) | `0.0%` (`[0.0%, 0.0%]`) | `0.0%` (`0/2`) | `0.0%` (`0/6`) | `0.0%` (`0 / 0`) | `0.0%` | Exact tie on all 8 layouts |
| **`guard2`** | **`N − A`** | `0/8` (`1−1`) | `0.0%` (`[-37.5%, +37.5%]`) | `33.3%` (`1/3`) | `20.0%` (`1/5`) | `-12.5%` (`1 / 0`) | `+12.5%` | W `G01t` (causal); L `G07t` (`u=0` noise) |
| **`guard2`** | **`O − A`** | `+1/8` (`1−0`) | `+12.5%` (`[0.0%, +37.5%]`) | `33.3%` (`1/3`) | `0.0%` (`0/5`) | `-12.5%` (`1 / 0`) | `0.0%` | **Causal**: W `G01t` (`u=-5.0 mm`) |

---

## 3. Per-Anchor `stock -> guard2` Table (`G01..G08`)

Every row compares `Gxxs` (`stock`) against `Gxxt` (`guard2`) sharing identical `init_q13`, `noise_id`, and nominal handle pose (`paired_guard_change = clean_guard2 - clean_stock`).

| Anchor (`range, yaw`) | Arm | `stock -> guard2` Outcome (`paired_guard_change`) | `u_stock -> u_guard2` (`Δu` mm) | `min_pane_clr` `s -> g2` (`Δclr` mm) | First Bad (`s -> g2`) & Notes |
|---|---|---|---:|---:|---|
| **`G01`** (`near, +4.5°`) | **A** | `COL -> COL` (`0`) | `0.0 -> 0.0` (`0.0`) | `-0.21 -> -0.08` (`+0.13`) | `33 -> 33` (`pane`) |
| | **N** | `OK -> OK` (`0`) | `-3.0 -> -4.5` (**`-1.5`**) | `+1.00 -> +0.84` (`-0.16`) | `none -> none` (**clean `-1.5 mm` transfer**) |
| | **P** | `OK -> OK` (`0`) | `-3.5 -> -5.0` (**`-1.5`**) | `+1.43 -> +1.24` (`-0.19`) | `none -> none` (**clean `-1.5 mm` transfer**) |
| | **O** | `OK -> OK` (`0`) | `-3.5 -> -5.0` (**`-1.5`**) | `+1.41 -> +1.11` (`-0.30`) | `none -> none` (**clean `-1.5 mm` transfer**) |
| **`G02`** (`near, -4.5°`) | **A** | `COL -> OK` (**`+1`**) | `0.0 -> 0.0` (`0.0`) | `+1.82 -> +3.98` (`+2.15`) | `30 (front_glass) -> none` (**RGB branch flip** `dx=+15.7 mm`) |
| | **N** | `OK -> OK` (`0`) | `-1.0 -> 0.0` (`+1.0`) | `+1.77 -> +3.93` (`+2.16`) | `none -> none` (`G02s` also had `21.6 mm` `r=24` branch jump) |
| | **P** | `OK -> OK` (`0`) | `-6.0 -> 0.0` (`+6.0`) | `+0.78 -> +4.04` (`+3.26`) | `none -> none` (`G02s` infeasible rescue; `G02t` wide branch) |
| | **O** | `OK -> OK` (`0`) | `-6.0 -> 0.0` (`+6.0`) | `+0.75 -> +3.97` (`+3.21`) | `none -> none` (same as `P`) |
| **`G03`** (`near, -4.5°`) | **A** | `OK -> OK` (`0`) | `0.0 -> 0.0` (`0.0`) | `+5.05 -> +3.40` (**`-1.65`**) | `none -> none` (pure `-2 mm` pane shift, ample clearance) |
| | **N** | `OK -> OK` (`0`) | `0.0 -> 0.0` (`0.0`) | `+5.12 -> +3.38` (**`-1.74`**) | `none -> none` |
| | **P** | `OK -> OK` (`0`) | `0.0 -> 0.0` (`0.0`) | `+4.99 -> +3.35` (**`-1.64`**) | `none -> none` |
| | **O** | `OK -> OK` (`0`) | `0.0 -> 0.0` (`0.0`) | `+5.06 -> +3.18` (**`-1.87`**) | `none -> none` |
| **`G04`** (`near, +4.5°`) | **A** | `OK -> OK` (`0`) | `0.0 -> 0.0` (`0.0`) | `+2.67 -> +2.30` (`-0.36`) | `none -> none` (small `dx=+1.7 mm` visual drift offset) |
| | **N** | `OK -> OK` (`0`) | `0.0 -> 0.0` (`0.0`) | `+2.73 -> +2.24` (`-0.49`) | `none -> none` |
| | **P** | `OK -> OK` (`0`) | `0.0 -> 0.0` (`0.0`) | `+2.63 -> +2.27` (`-0.36`) | `none -> none` |
| | **O** | `OK -> OK` (`0`) | `0.0 -> 0.0` (`0.0`) | `+2.64 -> +2.25` (`-0.40`) | `none -> none` |
| **`G05`** (`far, -4.5°`) | **A** | `OK -> OK` (`0`) | `0.0 -> 0.0` (`0.0`) | `+2.73 -> +0.98` (**`-1.75`**) | `none -> none` (live clearance drops to `0.98 mm`) |
| | **N** | `OK -> OK` (`0`) | `0.0 -> -1.5` (**`-1.5`**) | `+2.77 -> +2.57` (`-0.20`) | `none -> none` (`N` false alarm on clean `A`, `c0N=-0.39 mm`) |
| | **P** | `OK -> OK` (`0`) | `0.0 -> 0.0` (`0.0`) | `+2.78 -> +1.11` (**`-1.68`**) | `none -> none` (`P` accurately predicts `c0P=+1.23 mm >= 1`) |
| | **O** | `OK -> OK` (`0`) | `0.0 -> 0.0` (`0.0`) | `+2.66 -> +1.07` (**`-1.60`**) | `none -> none` |
| **`G06`** (`far, +4.5°`) | **A** | `COL -> COL` (`0`) | `0.0 -> 0.0` (`0.0`) | `+0.12 -> +1.57` (`+1.45`) | `31 (pane) -> 31 (front_glass, 70.3 N)` |
| | **N** | `OK -> COL` (**`-1`**) | `-6.0 -> 0.0` (**`+6.0`**) | `+2.88 -> +1.49` (`-1.39`) | `none -> 31 (front_glass, 62.0 N, miss)` (infeasible `u=0` fallback) |
| | **P** | `OK -> COL` (**`-1`**) | `-4.0 -> -6.0` (**`-2.0`**) | `+0.88 -> -0.15` (`-1.03`) | `none -> 32 (pane graze, 0.8 N, 123.8 mm)` (infeasible `-6` sat.) |
| | **O** | `OK -> COL` (**`-1`**) | `-4.0 -> -6.0` (**`-2.0`**) | `+0.97 -> -0.15` (`-1.12`) | `none -> 32 (pane graze, 1.0 N, 124.2 mm)` (infeasible `-6` sat.) |
| **`G07`** (`far, +4.5°`) | **A** | `OK -> OK` (`0`) | `0.0 -> 0.0` (`0.0`) | `+8.59 -> +6.42` (**`-2.17`**) | `none -> none` (`120.26 -> 120.30 mm`, near `120 mm` cutoff) |
| | **N** | `OK -> SH` (**`-1`**) | `0.0 -> 0.0` (`0.0`) | `+8.57 -> +7.23` (`-1.34`) | `none -> none` (`120.41 -> 117.89 mm`, `u=0` threshold jitter) |
| | **P** | `OK -> OK` (`0`) | `0.0 -> 0.0` (`0.0`) | `+8.53 -> +6.43` (**`-2.10`**) | `none -> none` (`120.42 -> 120.41 mm`) |
| | **O** | `SH -> OK` (**`+1`**) | `0.0 -> 0.0` (`0.0`) | `+8.62 -> +6.42` (**`-2.20`**) | `none -> none` (`119.35 -> 120.28 mm`, `u=0` threshold jitter) |
| **`G08`** (`far, -4.5°`) | **A** | `MS -> MS` (`0`) | `0.0 -> 0.0` (`0.0`) | `+10.19 -> +8.16` (**`-2.03`**) | `none -> none` (`0.0 mm`, `never_gripped`) |
| | **N** | `MS -> MS` (`0`) | `+3.5 -> +3.5` (`0.0`) | `+6.91 -> +4.86` (**`-2.05`**) | `none -> none` (`0.0 mm`, `never_gripped` despite `+3.5 mm`) |
| | **P** | `MS -> MS` (`0`) | `+4.0 -> +4.0` (`0.0`) | `+6.39 -> +4.37` (**`-2.02`**) | `none -> none` (`0.0 mm`, `never_gripped` despite `+4.0 mm`) |
| | **O** | `MS -> MS` (`0`) | `0.0 -> 0.0` (`0.0`) | `+10.22 -> +8.08` (**`-2.14`**) | `none -> none` (`0.0 mm`, `never_gripped`) |

---

## 4. Shadow Warning Accuracy on Unchanged `A` (`stock` vs `guard2`)

Evaluated strictly on the `8` unchanged `A` snapshots per fixture (`0` fallbacks; `0` pre-24 collisions; all `A` collisions occurred inside ticks `24..33`: `G01s@33, G02s@30, G06s@31` on `stock` and `G01t@33, G06t@31` on `guard2`; `1` `never_gripped` per fixture: `G08s, G08t`).

| Fixture | Shadow Signal (on `A`) | `hit24_33` TP / FP / FN | Recall | Precision | AUC (`24..33`) | Med Lead (ms) | Clean Flags | `never_grip` TP / FP / FN |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **`stock`** (`n=8`) | `B: now` (`e_now > 6`) | `2 / 0 / 1` | `66.7%` | `100.0%` | `0.9333` | `400` | `1` (`G03s`) | `1 / 1 / 0` (`FP: G03s`) |
| **`stock`** | `C: plan` (`e_plan > 6`) | `3 / 0 / 0` | `100.0%` | `100.0%` | `1.0000` | `350` | `1` (`G03s`) | `1 / 1 / 0` (`FP: G03s`) |
| **`stock`** | `N: current` (`clear0 < 1`) | `3 / 0 / 0` | `100.0%` | `100.0%` | `1.0000` | `350` | `0` | `1 / 0 / 0` |
| **`stock`** | **`P: preview` (`clear0 < 1`)** | **`3 / 0 / 0`** | **`100.0%`** | **`100.0%`** | **`1.0000`** | **`350`** | **`0`** | **`1 / 0 / 0`** |
| **`guard2`** (`n=8`) | `B: now` (`e_now > 6`) | `2 / 0 / 0` | `100.0%` | `100.0%` | `1.0000` | `400` | `1` (`G03t`) | `1 / 1 / 0` (`FP: G03t`) |
| **`guard2`** | `C: plan` (`e_plan > 6`) | `2 / 0 / 0` | `100.0%` | `100.0%` | `1.0000` | `400` | `1` (`G03t`) | `1 / 1 / 0` (`FP: G03t`) |
| **`guard2`** | `N: current` (`clear0 < 1`) | `2 / 1 / 0` | `100.0%` | `66.7%` | `1.0000` | `400` | `1` (`G05t`) | `1 / 0 / 0` |
| **`guard2`** | **`P: preview` (`clear0 < 1`)** | **`2 / 0 / 0`** | **`100.0%`** | **`100.0%`** | **`1.0000`** | **`400`** | **`0`** | **`1 / 0 / 0`** |

- **`P` vs `N` shadow disagreement**: `4/8` on `stock` (`G01s, G02s, G06s, G08s`) and `4/8` on `guard2` (`G01t, G05t, G06t, G08t`).
- Across both fixtures combined (`16` unchanged `A` runs), **`P` (`preview`) achieved `5/5` collision recall, `5/5` collision precision, `0/9` clean flags, `2/2` `never_grip` recall, and `2/2` `never_grip` precision** — transferring its Stage M warning accuracy cleanly to the altered `guard2` geometry.

---

## 5. Prefix Replay, Compute Latency & Hygiene Audit

- **Prefix replay & determinism (`prefix` block in `result.json`)**:
  - Pre-24 palm drift was **`0.0000 mm`** for `N` (`p95 = 0.0000 mm`) and **`<= 0.0039 mm`** max for `P` and `O` across all 16 layouts (`0` pre-24 collisions, `0` pre-24 grips).
  - `r = 24` base plan drift was `p95 <= 0.34 mm` for `P` and `O` across all 16 layouts. One `Base_under` multimodal RGB branch jump occurred on `G02s N` (`21.60 mm`). As in Stage D/M, `same_snapshot = 0/16` due to RTX denoiser RGB jitter.
- **Compute & wall latency (`64` rollouts)**:
  - Single-path `control_ms` (`p50`): `A = 0.41 ms`, `N = 30.14 ms`, `P = 40.42 ms`, `O = 32.65 ms` (`p95`: `A <= 0.54 ms`, `N <= 41.1 ms`, `P <= 59.3 ms`, `O <= 40.1 ms`).
  - Complementary `shadow_ms` median: `60.05 ms` (`A`), `28.65–30.58 ms` (`N/P/O`); `Base_under` GPU inference at `r = 24`: `41.7–43.5 ms`; full simulator step wall time `p50 ~96–98 ms`, `p95 ~214–227 ms`, `100.0% > 50 ms` (simulator rendering/physics wait — no real-time hardware claim).
  - Hand `q6` limit clipping: `0/64` episodes. Dual-finger vs single-finger grip remains single-finger dominated across both fixtures (`stock`: `35–71` dual vs `261–279` single steps; `guard2`: `2–18` dual vs `280–311` single steps).
- **Scope boundary**: Stage G supports **intra-mechanism geometry transfer** (updating static CAD forbidden boxes for a thicker door pane within the same sliding-door balance). It confirms that preview-based collision avoidance transfers its warning accuracy (`5/5` TP, `0` FP) and CAD-conditioned shifts (`G01`: `-1.5 mm`; `G06`: `-2.0 mm` to `-6.0 mm` bound), while also exposing two real limits: (1) a fixed `±6 mm` correction budget can saturate on tight far-range layouts (`G06t`), and (2) `P` does not achieve a causal binary clean-rate advantage over `N` or `O` on this 8-anchor transfer set.
