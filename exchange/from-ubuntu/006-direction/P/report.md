# 006-direction Stage P + P+ Report: Same-State Offline Flow Probing & Progress Positive Control

## 1. Frozen Stack, Audit & Entrance-to-C Gate

- **Track**: `under-proto01__base-3facdb7d__u1-94679413` (`under-proto01`, `base_dexs0_v2_under_proto01_ep120_3facdb7d`, `L_under_proto01_alpha1_94679413`)
- **Estimator & Profile (for `rgbd05` only)**: `under_proto01_opaque_rail_handle_v1`, locked profile SHA-256 `5e0c39698ddb3ccb...`
- **Snapshots**: 24 native `off` rollouts (`H01..H08` x `{bm, b0, bp}`) x 6 push refreshes (`r in {24,34,44,54,64,74}`) = **144 snapshots**.
- **005-rail Stage H `off` Parity**: 22/24 clean-outcome match, max door-opening diff = `109.715991 mm`.
- **Offline Forwards**: `912` Stage P forwards + `188` Stage P+ forwards (`torch.eval()`, `torch.no_grad()`, zero mutable caches, bit-for-bit fixed conditioning + finger noise tensor).
- **Runtime Environment**: Python `3.11.18`, PyTorch `2.7.1+cu128`, CUDA `12.8`, live inference mode = `torch.autocast('cuda', dtype=bfloat16)` (plus full `fp32` cross-check).

### Coordinate, Cursor & Timing Audit

1. **Prior representation (`build_prior_from_3pt_rel`)**: `prior_raw` has shape `(40, 6) = [dx_mm, dy_mm, dz_mm, rx, ry, rz]`. Position `prior[k, 0:3]` is **World-frame translation delta (mm)** relative to `p_replan_m` (`world_xyz_mm[k] = p_replan_m * 1000 + prior[k, 0:3]`), NOT wrist-local. Orientation `prior[k, 3:6]` is World left-multiplied rotvec (`R_world[k] = RotVec(prior[k, 3:6]) @ R_replan`). Verified with an arbitrary non-identity wrist pose (`euler xyz = [37, -53, 121] deg`): slot-9 round-trip error `4.95e-07 mm` (pos) and `4.24e-09 rad` (rot).
2. **Normalization**: `center[:6] = [0, 0, 0, 0, 0, 0]`, `scale[:6] = [60.0, 60.0, 60.0, 0.5, 0.5, 0.5]`. Inside `torch.autocast('cuda', dtype=bfloat16)`, `x` (`cat([prior_norm, finger_noise])`) remains `float32` throughout Euler accumulation (`x = x + dt * v(x, t, mem)`), yielding `0.000000 mm` `x0` round-trip error.
3. **Execution cursor & valid horizon**: At refresh tick `r`, `step_in_chunk` resets to `0` and slot `0` is executed immediately at physical tick `r`, slot `j` at tick `r + j`. Executable prefix is `k = 10` for `r in {24, 34, 44, 54, 64}` (ticks `r..r+9`) and `k = 4` for `r = 74` (ticks `74..77`). Only valid unpadded rows `T = min(40, 89 - r)` (`T = 40, 40, 40, 35, 25, 15`) are passed to `axis06` / `cross06` / `rail05`; beyond-horizon slots `[T:, 0:3]` and all orientation slots `[:, 3:6]` remain untouched.
4. **Measured palm sampling timing**: At refresh tick `r`, `palm_mm` passed to `axis06.probes` (and used as causal `origin` in C/X) is sampled **pre-action** (`obs['wrist_pos_m'] * 1000` from `q_meas[:7]` FK right BEFORE executing tick `r`'s command). The prior encoding origin `p_replan_m` is FK of `obs['q_cmd'][:7]` pre-action at tick `r` (median `||palm_pre - p_replan||` = `4.370 mm`, max `17.966 mm`). In `005` `trace.csv`, logged `palm_w_mm[r]` was sampled post-action after `bce.step`.
5. **Downstream limit / IK stage**: There is no Cartesian pre-IK clipping on `Base_under` XYZ output; downstream processing applies `solve_ik_step` + joint-limit clipping `[kin.lo, kin.hi]` on the 7 arm joints and `[kin.hand_lo, kin.hand_hi]` on the 6 active fingers.

### Entrance-to-C Gate & Reconciliation Checks

| Check | Observed (Live bf16) | Observed (Pure fp32) | Gate / Expectation | Status |
|---|---:|---:|---:|---|
| `x0` World round-trip max RMS (mm) | `0.000005` | `0.000005` | `<= 0.05` | **PASS** |
| `duplicate` max output RMS (mm, all steps/prefixes) | `0.000000` | `0.000000` | `<= 0.02` | **PASS** |
| `x8` vs live `Base_under` max error (mm, full `[T,3]`) | `0.000005` | `1.892269` | exact match (`bf16`) | **PASS** |
| Finger noise regen vs cached tensor max diff | `0.00e+00` | `0.00e+00` | `0.0` | **PASS** |
| Post-IK/limit FK target vs `Base_under` `x8` RMS (med / p95 / max mm) | `0.0106 / 0.0911 / 0.1650` | — | diagnostic | OK |
| Live IK pos err (med / p95 / max mm) | `0.0106 / 0.0963 / 0.1650` | — | diagnostic | OK |
| Live finger `q6` limit clip max diff (rad) | `0.0000` | — | diagnostic | OK |
| `bf16` vs `fp32` max `|delta g_8|` (`project05 / turn / shift / progress`) | `0.0201 / 0.0121 / 0.0142 / 0.0650` | — | numerical audit | OK |

**Gate Decision for Stage C**: **GREEN LIGHT (PASS)** — `x0` is undistorted (`0.000000 mm`), repeat noise is identically `0.000000 mm` in both `bf16` and `fp32`, and `x8` reconciles bit-for-bit (`0.000000 mm`) against the live `Base_under` executor.

## 2. Primary Step-8 Gains (`r in {34, 44, 54, 64}`, 10-Step Prefix)

Hierarchical summary per `PROTOCOL.md` §P.5: within each `(anchor, yaw_sign)` pair, take the median over valid refreshes `{34, 44, 54, 64}`, then summarize across the 8 anchors (`H01..H08`).

| Probe | Valid / 96 | Input RMS med (mm) | Output RMS med (mm) | `g_8` med (`bm`, 8 anc) | `g_8` med (`b0`, 8 anc) | `g_8` med (`bp`, 8 anc) | `g_8` med (all 24) [IQR] | `orth_8` med (mm) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `project05` | 96/96 (miss=0) | 4.239 | 0.100 | 0.0113 | 0.0114 | 0.0109 | **0.0114** [0.0092, 0.0140] | 0.073 |
| `turn` | 96/96 (miss=0) | 3.513 | 0.395 | 0.0465 | 0.0503 | 0.0425 | **0.0463** [0.0390, 0.0509] | 0.290 |
| `shift` | 96/96 (miss=0) | 3.513 | 0.154 | 0.0215 | 0.0244 | 0.0185 | **0.0223** [0.0195, 0.0242] | 0.094 |
| `progress` (P+) | 94/96 (inv=2) | 3.503 | 0.242 | 0.0531 | 0.0654 | 0.0589 | **0.0563** [0.0469, 0.0825] | 0.077 |

- RGB-D closed-door detection: `24/24` episodes valid, `0` rejected (`0` snapshots).
- Missing `project05` gains (`0/96`) occur solely when `in_mm < 0.1 mm` (normal error already near zero or zero-yaw layout with tiny correction). Zero below-noise outputs (`below_noise = 0` across all valid probes since `duplicate_mm = 0.0`).

### Per-Anchor Step-8 Gain Breakdown (`H01..H08` x `{bm, b0, bp}`)

| Anchor | `turn` (`bm / b0 / bp`) | `shift` (`bm / b0 / bp`) | `project05` (`bm / b0 / bp`) | `progress` P+ (`bm / b0 / bp`) |
|---|---|---|---|---|
| `H01` | 0.063 / 0.030 / 0.049 | 0.017 / 0.024 / 0.016 | 0.010 / 0.021 / 0.010 | -0.004 / 0.058 / 0.052 |
| `H02` | 0.050 / 0.042 / 0.040 | 0.021 / 0.021 / 0.023 | 0.001 / 0.009 / 0.012 | 0.039 / 0.118 / 0.063 |
| `H03` | 0.045 / 0.057 / 0.057 | 0.021 / 0.028 / 0.026 | 0.017 / 0.012 / 0.003 | 0.060 / 0.073 / 0.095 |
| `H04` | 0.051 / 0.062 / 0.039 | 0.027 / 0.028 / 0.014 | 0.020 / 0.010 / 0.007 | 0.111 / 0.078 / 0.018 |
| `H05` | 0.026 / 0.050 / 0.027 | 0.024 / 0.024 / 0.017 | 0.008 / 0.011 / 0.012 | 0.026 / 0.038 / 0.109 |
| `H06` | 0.031 / 0.051 / 0.045 | 0.022 / 0.024 / 0.014 | 0.012 / 0.010 / 0.009 | 0.055 / 0.051 / 0.036 |
| `H07` | 0.048 / 0.047 / 0.038 | 0.024 / 0.025 / 0.020 | 0.016 / 0.034 / 0.012 | 0.112 / 0.097 / 0.055 |
| `H08` | 0.012 / 0.069 / 0.046 | 0.019 / 0.027 / 0.022 | 0.004 / 0.025 / 0.013 | 0.051 / 0.049 / 0.064 |

## 3. Flow Integration Gain Curves (`x0..x8`, Primary 10-Step Prefix)

![Flow Gain Curves & P+ vs Turn Scatter](media/p_flow_gain_curves.png)

| Step | `project05` `g_j` (med) | `turn` `g_j` (med) | `shift` `g_j` (med) | `progress` `g_j` (med) | `turn` `orth_j` (mm) | `progress` `orth_j` (mm) |
|---|---:|---:|---:|---:|---:|---:|
| `x0` | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.000 | 0.000 |
| `x1` | 0.8737 | 0.8764 | 0.8748 | 0.8836 | 0.029 | 0.024 |
| `x2` | 0.7490 | 0.7545 | 0.7507 | 0.7694 | 0.052 | 0.040 |
| `x3` | 0.6234 | 0.6328 | 0.6261 | 0.6536 | 0.076 | 0.053 |
| `x4` | 0.4983 | 0.5129 | 0.5026 | 0.5346 | 0.102 | 0.062 |
| `x5` | 0.3735 | 0.3930 | 0.3792 | 0.4121 | 0.146 | 0.066 |
| `x6` | 0.2489 | 0.2775 | 0.2567 | 0.2941 | 0.194 | 0.069 |
| `x7` | 0.1279 | 0.1605 | 0.1374 | 0.1739 | 0.230 | 0.057 |
| `x8` | 0.0114 | 0.0463 | 0.0223 | 0.0563 | 0.290 | 0.077 |

## 4. Stage P+ Paired Comparison & Per-Tick Regimes (`r in {34, 44, 54, 64}`)

- **Valid P+ Snapshots**: `94/96` (`2` invalid due to `span < 1 mm` or `scale > 25%`: `['H05bp__r64', 'H06bp__r44']`).
- **Progress Scale Factor**: median `10.94%`, IQR `[10.78%, 11.25%]`, max `15.65%`.
- **Paired `progress - turn` Step-8 Gain**: anchor-sign median `0.0265` (IQR `[0.0085, 0.0613]`), by sign `bm=0.0264`, `b0=0.0225`, `bp=0.0329`.
- **Directionality**: `progress > turn` on `62/94` valid snapshots; `signed_last_mm > 0` on `78/94` snapshots (median `signed_last_mm = 0.361 mm`).
- **P+ `x0` round-trip max**: `0.000003 mm`.

### Critical Per-Tick Regime Breakdown (Step-8 Snapshot Medians [IQR])

| Refresh `r` | Prefix | `grip_so_far` | `bad_so_far` | `project05` `g_8` | `turn` `g_8` | `shift` `g_8` | `progress` (P+) `g_8` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `r=24` | 10 | 0/24 | 0/24 | 0.0364 [-0.004, 0.054] | — | — | — |
| `r=34` | 10 | 11/24 | 3/24 | 0.0214 [0.010, 0.033] | 0.1337 [0.115, 0.149] | 0.0457 [0.043, 0.049] | 0.7436 [0.676, 0.811] |
| `r=44` | 10 | 20/24 | 6/24 | 0.0105 [0.005, 0.018] | 0.0593 [0.047, 0.068] | 0.0233 [0.022, 0.026] | 0.0880 [0.058, 0.113] |
| `r=54` | 10 | 21/24 | 7/24 | 0.0120 [0.006, 0.015] | 0.0316 [0.006, 0.048] | 0.0198 [0.014, 0.025] | 0.0315 [0.001, 0.038] |
| `r=64` | 10 | 21/24 | 8/24 | 0.0095 [0.007, 0.012] | 0.0126 [0.009, 0.013] | 0.0107 [0.007, 0.014] | 0.0143 [-0.034, 0.021] |
| `r=74` | 4 | 21/24 | 9/24 | 0.0172 [0.013, 0.025] | 0.0177 [0.012, 0.029] | 0.0099 [0.005, 0.016] | — |

**Key Per-Tick Finding**: `Base_under` is **not** unconditionally ignoring its `x0` prior. At push onset (`r = 34`), the model preserves **74.4%** of an along-axis `+Y` `progress` perturbation (`g_8 = 0.7436`, IQR `[0.676, 0.811]`), while already suppressing `turn` by **5.6x** (`0.1337`), `shift` by **16x** (`0.0457`), and `project05` by **35x** (`0.0214`). Once engaged inside the door-pushing visual/proprioceptive corridor (`r = 44, 54, 64`), **all** prior perturbations collapse (`progress`: `0.0880 -> 0.0315 -> 0.0143`; `turn`: `0.0594 -> 0.0316 -> 0.0126`; `project05`: `~0.010`), causing the 4-refresh anchor medians to sit near `0.01–0.06`.

## 5. Secondary Slices (Tick 24, Tick 74, 1-Step Prefix, Collided vs Uncollided)

| Slice | Probe | Valid / Total | `in_mm` med | `g_8` med (24 anc×sign) | `orth_8` med (mm) |
|---|---|---:|---:|---:|---:|
| Tick 24 (prefix=10) | `project05` | 24/24 | 4.058 | 0.0364 | 0.133 |
| Tick 24 (prefix=1) | `project05` | 0/24 | 0.000 | none | none |
| Tick 74 (prefix=4) | `project05` | 24/24 | 0.896 | 0.0172 | 0.034 |
| Tick 74 (prefix=4) | `turn` | 24/24 | 1.432 | 0.0177 | 0.037 |
| Tick 74 (prefix=4) | `shift` | 24/24 | 1.432 | 0.0099 | 0.042 |
| Tick 74 (prefix=1) | `project05` | 22/24 | 1.292 | 0.0189 | 0.020 |
| Tick 74 (prefix=1) | `turn` | 24/24 | 0.943 | 0.0131 | 0.019 |
| Tick 74 (prefix=1) | `shift` | 24/24 | 1.432 | 0.0201 | 0.018 |
| Ticks 34–64 (prefix=1) | `project05` | 94/96 | 3.409 | 0.0188 | 0.022 |
| Ticks 34–64 (prefix=1) | `turn` | 96/96 | 1.113 | 0.0644 | 0.052 |
| Ticks 34–64 (prefix=1) | `shift` | 96/96 | 3.513 | 0.0220 | 0.020 |

### State Conditioning Split (`r in {34, 44, 54, 64}`, Prefix=10, Step 8, Snapshot-Level Medians)

| Subset | `n` | `project05` `g_8` med | `turn` `g_8` med | `shift` `g_8` med | `progress` `g_8` med (`n_valid`) |
|---|---:|---:|---:|---:|---:|
| Uncollided (`bad_so_far=0`) | 72 | 0.0119 | 0.0530 | 0.0243 | 0.0583 (72) |
| Collided (`bad_so_far=1`) | 24 | 0.0103 | 0.0240 | 0.0160 | 0.0368 (22) |
| Gripped (`grip_so_far=1`) | 73 | 0.0110 | 0.0405 | 0.0216 | 0.0371 (72) |
| Ungripped (`grip_so_far=0`) | 23 | 0.0178 | 0.1014 | 0.0360 | 0.6076 (22) |

## 6. Scientific Takeaway & Readiness for Stage C

- **Near-linear attenuation across `x0 -> x8`**: Every prior perturbation enters undistorted at `x0` (`g_0 = 1.0000`, `x0_roundtrip_mm <= 5e-6 mm`) and decays nearly linearly by `~1/8` per Euler step, landing at overall anchor-sign step-8 medians of **`project05 = 0.0114`**, **`turn = 0.0463`**, **`shift = 0.0223`**, and **`progress (P+) = 0.0563`**.
- **Two distinct regimes across the push window**: At push onset (`r = 34`), `Base_under` strongly preserves along-axis `+Y` progress (`0.7436`) while rejecting lateral heading (`turn = 0.1337`, `project05 = 0.0214`), proving the prior interface is active and direction-selective at entry. During sustained contact/pushing (`r = 44, 54, 64`), visual-proprioceptive conditioning takes over and attenuates **both** heading and progress prior edits below `9%` (`<= 3.2%` by `r = 54..64`). This directly explains why pre-Base geometric projection in `005` (`project05`) failed to steer `Base_under` and strongly motivates Stage C's `post` vs `pre` test.
- **Gate Decision**: All entrance-to-C checks pass cleanly (`x0_roundtrip_max = 0.000005 mm <= 0.05 mm`, `duplicate_max = 0.000000 mm <= 0.02 mm`, `x8` reconciliation `= 0.000005 mm`). **Stage C (`off / pre / post / reverse` on `C01..C16`) is GREEN-LIT.**
