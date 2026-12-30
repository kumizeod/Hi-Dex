# 007-preview Stage M Report — 432-Rollout Main Comparison (`A / B / C / N / P / O`)

Stage M evaluates all **72 test layouts** (`24` anchors `M01..M24` × `3` yaws `{bm, b0, bp}`, `stock` fixture) across all **6 arms `{A, B, C, N, P, O}`** (`432` rollouts, executed in strict ascending `order.csv` `job 1..432` order in one Isaac Sim 5.1 session on RTX 5090, `75.8 min`). All frozen Stage D assets were verified unchanged (`common07.py` SHA-256 `8733a7f16389...`, `config_id = 9deb844c9bb11df5`, `template_id = 9b03b6fee0025f12`, `D/cad.json`, `shared_prefix_replay_exact_r24`), and `score07.py M` passes with zero errors (`result.json` is exact stdout).

---

## Executive Verdict (Pre-Registered Decision Rule)

1. **Question 1 — Is action-preview collision warning more accurate?** **YES, decisively.** Evaluated strictly on the `72` unchanged `A` snapshots (`9` inside-window `24..33` collisions, `0` pre-24 collisions, `0` fallbacks), preview geometry **`P` (`clear0_preview < 1 mm`)** achieves **100.0% recall (`9/9`)**, **69.2% precision (`9/13`)**, **AUC `0.9806`**, `400 ms` median lead, and only **`2/44`** flags on clean `A` runs (`M01bp`, `M09bp`, both genuine sub-millimeter near-misses with live PhysX clearance `0.65 mm` and `0.29 mm`) — strictly outperforming current-state geometry **`N`** (`88.9%` recall, `50.0%` precision, AUC `0.9647`, `6/44` clean flags), palm `now` **`B`** (`47.4%` precision, `9/44` clean flags), and palm `plan` **`C`** (`60.0%` precision, `10/44` clean flags).
2. **Question 2 — Does better warning translate into higher closed-loop clean success over `N`?** **NO — fails the pre-registered filter (`P − N = +2/72`, 95% CI crosses zero, and `P` increases `never_gripped` vs `N`).**
   - **Clean success (`/72`)**: `A = 44 (61.1%)`, `O = 52 (72.2%)`, `N = 53 (73.6%)`, **`P = 55 (76.4%)`**, `B = 58 (80.6%)`, **`C = 59 (81.9%)`**.
   - **Primary contrast `P − N`**: **`+2/72 (+2.78%)`**, 24-anchor cluster bootstrap 95% CI **`[-5.56%, +11.11%]`** (`W = 6`, `L = 4`; `6` improved anchors vs `4` worse anchors).
   - **Pre-registered filter check (4/6 pass, 2/6 fail -> DO NOT advance `P` over `N/C` as-is)**:
     - **[FAIL]** `P − N >= +4/72`: observed `+2/72` (95% CI crosses 0).
     - **[PASS]** `>= 3` independent anchors net-improved: `6` improved vs `4` worse.
     - **[PASS]** `P − A > 0`: `+11/72 (+15.28%)`, 95% CI `[+5.56%, +25.00%]`.
     - **[PASS]** `P` collisions `<= N` and `<= A`: **`P = 5` vs `N = 8`, `A = 16`** (and **`0/72`** inside `24..33` vs `N = 2`, `A = 9`).
     - **[FAIL]** `P` `never_gripped <= N` and `<= A`: **`P = 9` vs `N = 4`**, `A = 11` (`+5` more misses than `N`).
     - **[PASS]** `P` A-successes broken `<= N`: **`P = 1/44` (`M01bp`, `119.7 mm`)** — strictly fewer than `N = 3/44`, `B = 3/44`, `C = 2/44`, `O = 3/44`.
   - **Causal diagnosis & noise sensitivity**: `P` delivers real collision prevention (**#1 arm on `+yaw` at `16/24`**, `0` inside-window collisions, lowest A-damage `1/44`), but loses **`0W / 4L`** to `N` on `-yaw/far` layouts (`M07bm, M08bm, M23bm, M24bm`) because uncompensated arm PD servo lag (`~3.8 mm` in Stage D) makes `P`'s decoded `plan_world` appear `2–3 mm` closer to the handle than the actual executed fingers, causing timid inward shifts (`+1.5..+3.0 mm`) that leave the fingers short of contact. Moreover, `3` of `P`'s `6` wins over `N` (`M02bp, M06bm, M10bm`) occurred with `u_P == u_N == 0.0 mm` (run-to-run threshold/PhysX/RGB jitter); excluding zero-intervention noise flips leaves **`3` genuine causal `P` collision wins vs `4` genuine `-yaw` reach losses (`-1/72`)**, confirmed by the reverse-order sensitivity appendix (`P − N` drops from `+2` to `0` on the first 4 flipped anchors). Meanwhile cheap palm-offset controllers **`C` (`59/72`)** and **`B` (`58/72`)** outperform all FK arms overall by aggressively pushing `+3.5..+6.0 mm` inward on `-yaw` layouts (`never_gripped = 2 / 1`) with `< 0.6 ms` compute.

![Stage M 432-Rollout Summary](media/m_summary_432.png)

---

## 1. Question 1 — Shadow Warning Accuracy on Unchanged `A` (`n = 72`)

All `72/72` layouts succeeded closed-door RGB-D registration (`0` fallbacks; handle 3D error med `0.513 mm` / p95 `0.897 mm` / max `0.946 mm`; rail axis error med `0.0115°` / p95 `0.0327°` / max `0.1099°`). On `A`, there were **`0` pre-24 collisions** and **`0` pre-24 grips** (all `72` layouts at-risk at `r = 24`), `9` first collisions inside `24..33`, `1` at boundary tick `34` (`M06bp`), `6` late (`> 34`), and `11` `never_gripped` episodes.

| Warning Signal (on identical `A` snapshots) | `hit24_33` TP / FP / FN | Recall (`24..33`) | Precision (`24..33`) | `<=34` TP / FP / FN | AUC (`24..33`) | Med Lead (ms) | Flags on Clean `A` (`n=44`) | `never_grip` (`g>1` or `e<-6`) TP / FP / FN |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`B: now` (`e_now > 6 mm`)** | `9 / 10 / 0` | `100.0%` | `47.4%` | `10 / 9 / 0` | `0.9630` | `400` | `9` | `8 / 4 / 3` |
| **`C: plan` (`e_plan > 6 mm`)** | `9 / 6 / 0` | `100.0%` | `60.0%` | `10 / 5 / 0` | `0.9806` | `400` | `10` | `8 / 7 / 3` |
| **`N: current` (`clear0 < 1 mm`)** | `8 / 8 / 1` | `88.9%` | `50.0%` | `9 / 7 / 1` | `0.9647` | `375` | `6` | `9 / 0 / 2` |
| **`P: preview` (`clear0 < 1 mm`)** | **`9 / 4 / 0`** | **`100.0%`** | **`69.2%`** | **`10 / 3 / 0`** | **`0.9806`** | **`400`** | **`2`** | `8 / 0 / 3` |
| *Exploratory: `Slot-6 FK` only (`c < 1 mm`)*\* | *`7 / 0 / 2`* | *`77.8%`* | *`100.0%`* | *`8 / 0 / 2`* | *`0.9841`* | — | *`0`* | — |

\* *Exploratory offline analysis per `PROTOCOL.md` (`slot6_offline_exploration.json`, NOT a pre-registered arm): evaluating single-frame slot-6 FK clearance on the frozen `A` snapshots gives AUC `0.9841` and `100%` precision (`0` clean flags, `7/9` recall; identical for static slot-6 and 2-segment NOW->slot-6), isolating that the geometric accuracy gain over `C` comes primarily from full hand-surface FK rather than only the 10-slot sweep.*

- **Shadow unnecessary interventions (`delta != 0` on clean `A`)**: `current_shadow (N)` = **`6/44`** (`M01bp, M09bp, M10bp, M14b0, M14bm, M17bp`), `preview_shadow (P)` = **`2/44`** (`M01bp, M09bp`), `avoid_shadow (O)` = **`2/44`** (`M01bp, M09bp`).
- **Disagreements (`delta_P != delta_N` on `A`)**: **`25/72`** layouts (`M01bp, M03bm, M04bp, M05b0, M05bp, M06bp, M07bm, M08bm, M09bp, M10bp, M11bm, M12bp, M14b0, M14bm, M14bp, M15bm, M16bm, M17bp, M18bp, M19bp, M21bm, M22b0, M22bp, M23bm, M24bm`).
- **Why did `P` emit 4 `hit24_33` FPs on `A`?** Every single one was physically meaningful:
  - `M06bp` (`c0_p = -1.48 mm`): collided at **tick `34`** (front glass, 1 tick past the `24..33` boundary).
  - `M21bm` (`c0_p = -0.32 mm`): collided at **tick `35`** (pane, 2 ticks past the boundary; `P` later rescued it cleanly with `u = -2.5 mm`).
  - `M01bp` (`c0_p = +0.76 mm`, clean `121.5 mm`) and `M09bp` (`c0_p = +0.27 mm`, clean `121.3 mm`): genuine sub-millimeter near-misses whose live PhysX minimum pane clearances were **`0.653 mm`** and **`0.292 mm`** — `P` predicted the true clearance to within **`0.10 mm`**.
- **Why did `N` miss `M19bp` (`FN = 1`)?** `M19bp` had `clear0_current = +1.81 mm` (safe under the training template) while the actual `Base_under` plan dove inward toward the pane (`clear0_preview = -0.81 mm`), colliding at tick `33`.

---

## 2. Question 2 — Closed-Loop Outcomes & Paired Contrasts (`432` Rollouts)

### 2.1 Overall Arm Summary (`n = 72` Layouts per Arm)

| Arm | Clean (`/72`) | Collision (`pre / 24-33 / 34 / >34`) | `never_gripped` | Opened `>=120 mm` | Med Door (mm) | Active (`u != 0`) | Mean `|u|` (mm) | Peak Lat Force `p95 / max` (N) | Infeasible |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **A** | `44` (`61.1%`) | `16` (`0 / 9 / 1 / 6`) | `11` | `54` | `127.88` | `0` | `0.000` | `44.72 / 106.04` | `0` |
| **B** | `58` (`80.6%`) | `3` (`1 / 1 / 0 / 1`) | `1` | `60` | `129.76` | `35` | `1.889` | `4.18 / 27.12` | `0` |
| **C** | **`59` (`81.9%`)** | `3` (`0 / 0 / 1 / 2`) | `2` | `60` | `129.41` | `32` | `1.681` | `3.96 / 25.56` | `0` |
| **N** | `53` (`73.6%`) | `8` (`1 / 2 / 1 / 4`) | `4` | `57` | `127.94` | `24` | `1.125` | `25.89 / 121.82` | `2` |
| **P** | `55` (`76.4%`) | `5` (`0 / 0 / 1 / 4`) | `9` | `55` | `127.46` | `21` | `0.806` | `17.30 / 96.76` | `1` |
| **O** | `52` (`72.2%`) | `6` (`0 / 0 / 1 / 5`) | `10` | `52` | `127.15` | `13` | `0.521` | `17.05 / 108.70` | `1` |

*Near-threshold `[119, 121] mm` episodes*: `A`: `M02bp, M05bp, M23b0`; `B`: `M05bp, M17bp`; `C`: `M02bp, M05bp, M09bp, M11bp`; `N`: `M01bp, M02bp, M05bp, M09bp, M21b0, M23b0`; `P`: `M01bp, M05bp, M21b0`; `O`: `M02bp, M05bp, M09bp, M11bp, M21b0`.

### 2.2 Paired Contrasts (`24`-Anchor Cluster Bootstrap `10,000` Resamples)

| Contrast | Net (`W − L`) | Clean Diff (`95% CI`) | Rescue Rate | Damage Rate | Anchors (`Imp / Wrs`) | Collisions `Δ` (Prev / Caus) | `miss` `Δ` | Wins / Losses IDs |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **`P − N` (PRIMARY)** | **`+2/72` (`6−4`)** | **`+2.78%` (`[-5.56%, +11.11%]`)** | `31.6%` (`6/19`) | `7.5%` (`4/53`) | `6 / 4` | `-4.17%` (`4 / 1`) | `+6.94%` | W: `M02bp, M05bp, M06bm, M10bm, M19bp, M21bm`<br>L: `M07bm, M08bm, M23bm, M24bm` |
| **`P − A`** | `+11/72` (`12−1`) | `+15.28%` (`[+5.56%, +25.00%]`) | `42.9%` (`12/28`) | **`2.3%` (`1/44`)** | `10 / 1` | `-15.28%` (`11 / 0`) | `-2.78%` | L: `M01bp` only |
| **`N − A`** | `+9/72` (`12−3`) | `+12.50%` (`[+4.17%, +22.22%]`) | `42.9%` (`12/28`) | `6.8%` (`3/44`) | `10 / 2` | `-11.11%` (`10 / 2`) | `-9.72%` | L: `M01bp, M06bm, M10bm` |
| **`P − O`** | `+3/72` (`4−1`) | `+4.17%` (`[-1.39%, +9.72%]`) | `20.0%` (`4/20`) | `1.9%` (`1/52`) | `4 / 1` | `-1.39%` (`1 / 0`) | `-1.39%` | W: `M02bp, M09bp, M11bp, M22bm`; L: `M01bp` |
| **`P − C`** | `-4/72` (`4−8`) | `-5.56%` (`[-13.89%, +2.78%]`) | `30.8%` (`4/13`) | `13.6%` (`8/59`) | `3 / 7` | `+2.78%` (`2 / 4`) | `+9.72%` | W: `M02bp, M11bp, M21bm, M22b0`; L: 8 `bm` cases |
| **`C − B`** | `+1/72` (`4−3`) | `+1.39%` (`[-5.56%, +8.33%]`) | `28.6%` (`4/14`) | `5.2%` (`3/58`) | `4 / 3` | `0.00%` (`2 / 2`) | `+1.39%` | W: `M05bp, M06b0, M09bp, M17bp`; L: `M01bp, M02bp, M22b0` |
| **`B − A`** | `+14/72` (`17−3`) | `+19.44%` (`[+9.72%, +27.78%]`) | `60.7%` (`17/28`) | `6.8%` (`3/44`) | `15 / 2` | `-18.06%` (`14 / 1`) | `-13.89%` | L: `M09bp, M11bp, M17bp` |
| **`C − A`** | `+15/72` (`17−2`) | `+20.83%` (`[+12.50%, +29.17%]`) | `60.7%` (`17/28`) | `4.5%` (`2/44`) | `15 / 1` | `-18.06%` (`13 / 0`) | `-12.50%` | L: `M01bp, M11bp` |
| **`O − A`** | `+8/72` (`11−3`) | `+11.11%` (`[+2.78%, +20.83%]`) | `39.3%` (`11/28`) | `6.8%` (`3/44`) | `9 / 2` | `-13.89%` (`11 / 1`) | `-1.39%` | L: `M09bp, M11bp, M22bm` |

- **A-successes broken (same `44` A-clean baseline)**:
  - `P`: **`1/44`** — `M01bp` (`u = -0.5 mm`, `119.7 mm` short contact, `0` col).
  - `C`: `2/44` — `M01bp` (`u = -3.0`, `118.8 mm`), `M11bp` (`u = 0.0`, `119.7 mm`).
  - `N`: `3/44` — `M01bp` (`u = -3.5`, `119.2 mm`), `M06bm` (`u = 0.0`, pre-24 `Boat <-> chassis` bounce at tick `4`), `M10bm` (`u = 0.0`, `17.7 mm` `r=24` RGB branch jump -> retract collision at tick `80`).
  - `B`: `3/44` — `M09bp` (`u = -6.0`, `118.6 mm`), `M11bp` (`u = 0.0`, `118.8 mm`), `M17bp` (`u = -5.0`, `119.9 mm`).
  - `O`: `3/44` — `M09bp` (`u = -1.0`, `119.7 mm`), `M11bp` (`u = 0.0`, `119.8 mm`), `M22bm` (`u = 0.0`, `41.5 mm` `r=24` RGB branch jump -> collision at tick `88`).
- **Note on `P − O`**: All `4` `P` wins over `O` (`M02bp, M09bp, M11bp, M22bm`) were near-threshold or `u=0` noise differences (on `M09bp`, `P` chose `u = -1.0` clean `120.7` vs `O` `u = -1.0` `119.7`); `P` never rescued a `-yaw` no-contact failure over `O` (`never_gripped`: `P = 9` vs `O = 10`). Thus Stage M shows **no causal evidence** that `P`'s `gap <= 1 mm` target constraint prevents empty-push misses as currently calibrated.

### 2.3 Diagnostic Stratification (Yaw Sign & Range)

| Stratum (`n`) | `A` | `B` | `C` | `N` | `P` | `O` | `P − N` (`W/L`) | `P − A` | `C − B` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`-yaw` (`24`)** | `15` (`62.5%`) | `23` (`95.8%`) | `23` (`95.8%`) | `17` (`70.8%`) | `16` (`66.7%`) | `15` (`62.5%`) | `-1` (`3/4`) | `+1` | `0` |
| **`0°` (`24`)** | `20` (`83.3%`) | `22` (`91.7%`) | `22` (`91.7%`) | `23` (`95.8%`) | `23` (`95.8%`) | `23` (`95.8%`) | `0` (`0/0`) | `+3` | `0` |
| **`+yaw` (`24`)** | `9` (`37.5%`) | `13` (`54.2%`) | `14` (`58.3%`) | `13` (`54.2%`) | **`16` (`66.7%`)** | `14` (`58.3%`) | **`+3` (`3/0`)** | `+7` | `+1` |
| **`near` (`36`)** | `28` (`77.8%`) | `32` (`88.9%`) | `32` (`88.9%`) | `29` (`80.6%`) | `32` (`88.9%`) | `30` (`83.3%`) | `+3` (`3/0`) | `+4` | `0` |
| **`far` (`36`)** | `16` (`44.4%`) | `26` (`72.2%`) | `27` (`75.0%`) | `24` (`66.7%`) | `23` (`63.9%`) | `22` (`61.1%`) | `-1` (`3/4`) | `+7` | `+1` |

The asymmetry is stark: on **`+yaw`** (pane encroaching), `P` is the **best arm overall (`16/24`)**; on **`-yaw`** (handle receded away from hand), `B/C` reach `23/24` (`95.8%`) while `P` stalls at `16/24` (`66.7%`) because servo lag makes its commanded `plan_world` look `~2–3 mm` closer to the target box than the executed fingers.

---

## 3. Contact Mechanics, Extreme Forces, Latency, Prefix & Hygiene Audit

- **Dual-finger vs single-finger grip (`PROTOCOL.md`)**: Across all `6` arms, pushing is predominantly single-finger (`median dual = 0` steps for every arm): `A`: `61/72` gripped, `27/72` had `>=1` dual-finger step (`326` dual vs `2,524` single steps, `0` lost); `B`: `71/72` gripped, `22/72` dual (`264` vs `3,091`, `1` lost); `C`: `70/72` gripped, `26/72` dual (`231` vs `3,056`, `1` lost); `N`: `68/72` gripped, `26/72` dual (`296` vs `2,795`, `3` lost); `P`: `63/72` gripped, `25/72` dual (`346` vs `2,590`, `0` lost); `O`: `62/72` gripped, `26/72` dual (`301` vs `2,578`, `0` lost). Preserving the target zone in `P` did not increase contact rate (`63/72` vs `N = 68/72`, `B = 71/72`).
- **Peak lateral force audit (`> 50 N`)**: `9/432` episodes exceeded `50 N` (`63.9–121.8 N`). Inspecting raw per-tick `trace.csv` confirmed **every single spike** is a sustained multi-tick collision (`bad == 1` across `3–4` consecutive ticks; units `sum_12_substeps(imp) * 20 Hz = N`): either a retract-phase pane jam (`t = 80..88`, `M07bm A/O/P`, `M10bm N`, `M15bm N/O/P`, door stuck at `15–26 mm`) or a push-phase front-glass wedge (`t = 36..45`, `M06b0 A`, `M18bp A`). Clean runs remain `< 5 N` (`B/C` p95 `4.18 / 3.96 N`).
- **Infeasible & clipping counts**: `infeasible = 4/432` (`M05bp N`, `M06bp N/P/O`; all `4` collided at `t = 33–34`). Hand `q6` limit clipping occurred on `0/432` episodes; arm `q7` IK joint boundary saturation occurred on `432/432` (baseline `fr3` workspace behavior identical across all arms).
- **Compute & wall latency**: Single-path `control_ms` (`p50 / p95`): `A = 0.36 / 0.48 ms`, `B = 0.42 / 0.58 ms`, `C = 0.41 / 0.58 ms`, `N = 34.93 / 65.75 ms`, `P = 35.33 / 66.65 ms`, `O = 36.43 / 64.96 ms`. Complementary `shadow_ms` median: `29.6–30.0 ms` (`N/P/O`) and `64.8–69.4 ms` (`A/B/C`). `Base_under` GPU inference at `r = 24`: median `39.6–44.0 ms`. Full simulator step wall time `p50 ~97.2 ms`, `p95 ~240 ms`, **`99.98–100.0% > 50 ms`** (headless PhysX + RTX rendering overhead while simulator waits — no real-time hardware claim is made).
- **Prefix replay & drift audit (`prefix` block in `result.json`)**:
  - `same_snapshot = 0/72` across non-A arms (`RTX RayTracedLighting` RGB denoiser jitter prevents bit-exact `state_id` reuse, as documented in Stage D).
  - Pre-24 palm drift is **`0.000000 mm`** on `66/72` layouts (`p95 = 0.05–0.20 mm`). Two far-range anchors (`M06`, `M16`) exhibited slight PhysX reset settling variance (`q0_err = 0.0036–0.0131 rad`, `pre24_max = 0.11–2.07 mm`), and `2` rare pre-24 `Boat <-> chassis` settling bounces occurred (`M06bp B` tick `5`, `M06bm N` tick `4`).
  - `r = 24` plan diff is `p95 = 0.22–0.31 mm` overall, with `5/432` rare RGB-triggered `Base_under` multimodal branch jumps (`M10bm N`: `17.7 mm`, `M19bm P`: `5.4 mm`, `M22b0 A/C`: `35.1–35.3 mm`, `M22bm O`: `41.5 mm`).

---

## 4. Reverse-Order Sensitivity Appendix (`sensitivity_reverse_anp.json`)

Because `10` anchors had at least one `P` vs `N` clean flip (`M02, M05, M06, M07, M08, M10, M19, M21, M23, M24`; `> 6`), we re-ran the **first `4` flipped anchors (`M02, M05, M06, M07`)** across all `3` yaws × `{A, N, P}` in **reverse anchor, layout, and arm order** (`36` rollouts; main `432` outputs untouched):

| Subset (`M02, M05, M06, M07`, `12` layouts) | `A` Clean | `N` Clean | `P` Clean | `P − N` | Exact Clean Match (`Main == Rev`) |
|---|---:|---:|---:|---:|---:|
| **Main 432 (forward order)** | `5/12` | `7/12` | `9/12` | **`+2`** | — |
| **Reverse-Order Sensitivity** | `4/12` | `6/12` | `6/12` | **`0`** | `A: 11/12`, `N: 11/12`, `P: 9/12` |

- **Causal flips replicated cleanly**: `M05bp` remained `P = clean (120.4 mm)` vs `N = fail (119.98 mm)` and `A = col` (`P − N = +1`); `M07bm` remained `N = clean (138.0 mm)` vs `P = col (20.1 mm)` and `A = col` (`P − N = -1`).
- **Noise flips vanished as predicted**: `M02bp` (`u_P = u_N = 0.0`) flipped back to `P = short_contact (119.9 mm)`, `N = short_contact (118.6 mm)` (`P − N: +1 -> 0`); `M06bm` (`u_P = u_N = 0.0`, unstable far anchor `M06`) had zero pre-24 `Boat` bounce and all three arms tied at `0` (`P − N: +1 -> 0`). This confirms that the `+2/72` nominal edge of `P` over `N` is within run-to-run sensitivity and does not support a claim of net closed-loop superiority.

---

## 5. Visual Case Studies & Replay-vs-Scored Diff (`IO.md`)

![Stage M Case Flip and Failure](media/m_case_flip_and_failure.png)

Synchronized 4-panel `A / N / P / O` clip (`640×480`, H.264 `yuv420p`, `83 KB`): [m_flip_M05bp_anpo.mp4](media/m_flip_M05bp_anpo.mp4).

1. **Smallest literal `pair_id` P/N flip — `M02bp` (`near, +4.80°`)**: Both `P` and `N` chose `u = 0.0 mm` (scored `P = 121.84 mm` clean vs `N = 119.15 mm` short_contact). In replay (`replay_vs_scored.json`), `P` dropped to `118.61 mm` short_contact (`diff = -3.23 mm`), matching `A (118.55)`, `N (119.03)`, and `O (118.71)` — confirming `M02bp` is a pure `120 mm` boundary-noise flip.
2. **Smallest causal (intervention-driven) P/N flip — `M05bp` (`far, +4.15°`)** *(shown in figure & MP4)*: Scored `A = col@33 (u=0, 120.9 mm)`, `N = col@33 (u=-3.5, 120.9 mm)`, `P = clean (u=-5.0, 120.0 mm)`, `O = clean (u=-5.0, 120.0 mm)`. In replay, all 4 clean labels matched (`4/4`): `A = col@32 (+0.52 mm)`, `N = short_contact (u=-6.0, 119.67 mm, -1.18 mm)`, `P = clean (u=-4.5, 121.41 mm, +1.39 mm)`, `O = clean (u=-4.5, 121.45 mm, +1.42 mm)`.
3. **Concrete `P` failure — `M07bm` (`far, -4.80°`)** *(shown in figure)*: Scored `A = col@80 (u=0, 20.7 mm)`, `N = clean (u=+4.5, 130.3 mm)`, `P = col@80 (u=+2.5, 19.8 mm)`, `O = col@80 (u=0, 20.6 mm)`. In replay, all 4 clean labels matched (`4/4`): `A = col@82 (13.3 mm, -7.40 mm)`, `N = clean (u=+4.0, 130.9 mm, +0.58 mm)`, `P = col@80 (u=+2.5, 20.0 mm, +0.21 mm)`, `O = col@82 (9.8 mm, -10.86 mm)`. The planned-vs-executed curve directly visualizes the `~2–3 mm` arm servo lag causing `P`'s `+2.5 mm` shift to fall short of the handle.
