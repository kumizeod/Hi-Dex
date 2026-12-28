# Batch B (`B-adapt/`): Under-Wrist Visual Re-Rendering, `L_under` Re-Fit & `Base_under` Supervised Adaptation

## Executive Summary

Batch A (`A2`) proved on the 5 calibration layouts (`92000–92004`) that under the locked `under-proto01` camera (`config_sha256=5cccc20fe0a81aede1ffcbe371d68459cfa0aa41bbff4fa52803e047e1cbdbcc`, `q_preobs=None`):
- Frozen `L_old` fails **0/5 clean** (`0.00 mm` door opening, `0/5` handle grip, pulls `+27.1 mm` back from the handle), and
- Frozen `Base_old` ALSO fails **0/5 clean** (`5/5` glass collisions even under the exact 40-step `Ref`, shifting `-15.9..-18.9 mm` into the glass pane).

In Batch B, we followed `CAMERA_RL.md` §B strictly:
1. **B1 — Synchronous Re-Rendering (`60/60` reusable)**: All **60/60** existing demos (`48 train / 12 dev`, exact original split from `run02_explicit`, **0 discarded, 0 re-collected**) replayed with sub-millimeter physical fidelity (`door_final_err` mean `0.024 mm`, max `0.091 mm`; worst arm joint error `0.00436 rad`; **0 unintended contacts**; assumed housing+bracket clearances `>= +7.16 mm` self and `>= +40.33 mm` environment). Synchronously re-rendered **5,923** `under-proto01` RGB-D frames into an isolated `camera_id="under-proto01"` dataset (`data_under_proto01/`).
2. **B2 — `L_under` Re-Fit (`48 train / 12 dev`)**: Keeping the exact 61D clean base-frame state (zero 3D script sub-phase one-hot), 384D 8×8 local visual interface, 3-point decoding, and ridge `alpha=1.0`, re-fitting `L_under` on the 48 `under-proto01` train demos reduced 12-demo dev error from **`35.27 / 50.41 / 42.03 mm`** (frozen `L_old` on `under-proto01`) to **`6.12 / 7.60 / 10.48 mm`** (`0.36 / 0.40 / 0.40 deg`) — **28% more accurate** than `L_old` on `old-run02` (`8.56 / 10.58 / 13.14 mm`) because `under-proto01` has an unoccluded direct view of the handle from `t=0`.
3. **B3 — `Base_under` Supervised Adaptation (independent copy)**: Initializing from frozen `Base Dex-S0 v2` (`9d549743...9a9a`) and training strictly on the 48 `under-proto01` train demos' open-door windows (`open_approach`, `open_shield`, `open_retract`; zero dev/cal/test data):
   - Small-sample pilot (`Pilot-12`, 12 train demos, 60 epochs, 720 steps) dropped 12-demo dev Rectified Flow loss (`val_loss_mix`) **14.6×** from **`1.62650` -> `0.11159`**.
   - Full-48 adaptation (`Full-48`, 48 train demos, 180 epochs, 8,460 steps, `best.pt` strictly selected by dev `val_loss_mix` at **epoch 120 / step 5,640**) dropped `val_loss_mix` **15.7×** to **`0.10340`** (22% below `Base_old` on `old-run02`, `0.13295`), restoring `open_shield` clean-prior MAE from **`15.38 mm` -> `1.26 mm`** (`deg85 = 1.29 mm`) and preserving **93.7%** `+20 mm` bias recovery on `open_shield` and **`0.30 mm`** free-space prior tracking on `open_retract`.
4. **B4 — Calibration & Readiness Verification (`92000–92004`, R1 OFF, `batch=1`)**:
   - `Ref + Base_under`: **5/5 clean (100%)**, 0 collisions, mean max door **`135.81 mm`** (vs `0/5` for `Ref + Base_old`).
   - `U0_clean + Base_under` (exact local-anchored `U0`, fixed 10-step replan): **5/5 clean (100%)**, 0 collisions, mean max door **`134.31 mm`**, 5/5 handle grip.
   - `L_under (U1) + Base_under` (corner 11-step replan): **5/5 clean (100%)**, 0 collisions, mean max door **`130.31 mm`**, 5/5 handle grip (vs `0/5`, `0.00 mm` for `L_old + Base_old` under `under-proto01`).
   - Control `L_under + Base_old`: **0/5 clean**, 5/5 glass collisions (`138.00 mm`, 5/5 grip) — proving `L_under` alone restores handle targeting, while `Base_under` is strictly necessary to eliminate the depth-OOD glass collision shift.

Both `U0` and `U1` now reliably reach the handle (`5/5` grip, `5/5` clean) under `under-proto01` with `Base_under`. Batch B is **READY** to advance to Batch R (`R-transfer/`).

---

## Locked Track & Artifact Registry for Batch R

Per `CAMERA_RL.md` §B: because `Base` was supervised-adapted to `under-proto01` (`Base_under`), Batch R (`R-transfer/`) conclusions are explicitly scoped to **frozen historical `R1` under `under-proto01` and locked `Base_under`**, measuring sensitivity to switching the upstream planner from `U0` to `U1`.

| Field | Locked Value | Full SHA-256 |
|---|---|---|
| `track` | `under-proto01__base-3facdb7d__u1-94679413` | — |
| `camera_id` | `under-proto01` (`q_preobs=None`) | `5cccc20fe0a81aede1ffcbe371d68459cfa0aa41bbff4fa52803e047e1cbdbcc` |
| `base_id` | `base_dexs0_v2_under_proto01_ep120_3facdb7d` | `3facdb7df4535e26b2ee5812d6a623a2fcbf7206ec1d819dc0c1d4fb7266d360` |
| `base_init_id` (frozen control) | `base_dexs0_v2_best_9d549743` | `9d549743211bd5a03e1e5f2edc6ec6af953057b3e1a81b255dd5c1a8cdaf9a9a` |
| `u1_planner_id` | `L_under_proto01_alpha1_94679413` | `946794138ea4ef6dc4ae0a9ed9995cb85b0e0abddb9395227d13aae95966b379` |
| `u0_planner_id` | `U0_clean_local_open_shield_fixed10` | (deterministic non-privileged planner, `bias=0, skew=0`) |
| `residual_id` (Batch R) | `R1_ablation_warm_v1_best_80679453` / `off` | `80679453fea41fcb16a7f699682ca76d94d8d3dd5f74b723612c9f8783cd500f` |

---

## Step B1: 60-Demo Synchronous Re-Render & Replay Fidelity Audit

All 60 demos (`e000..e059`) from the original `48 train / 12 dev` split (verified 1-to-1 against `A-camera/a1_t0_60demos.csv`) were replayed synchronously in a single Isaac Sim 5.1 session across `0 .. min(T_full, max(open_end_oracle, open_end_vlm) + 5)` so every `open_approach`, `open_shield`, and `open_retract` step (both oracle and VLM) has synchronized `under-proto01` RGB (`224x224 uint8`), Depth (`224x224 float16`, optical `Z_cv`, clipped to `0.30 m`), and valid depth mask (`0.01 < d < 0.298 m`). Zero synthetic warping, flipping, or inpainting of old RGB-D was used. Full per-episode audit is in [b_replay_audit_60.csv](b_replay_audit_60.csv).

| Metric | Value Across All 60 Demos (`48 train / 12 dev`) |
|---|---|
| Reusable & synchronously re-rendered | **60 / 60** (`48 train`, `12 dev`) |
| Re-collected / Discarded / Flagged | **0 / 0 / 0** |
| Total synchronized `under-proto01` frames rendered | **5,923** (`T_render` range `89–115`) |
| Worst arm joint replay error (`q_arm_max_err_rad`) | `0.00436 rad` |
| Worst hand joint replay error (`q_hand_max_err_rad`) | `0.01316 rad` |
| Final door opening replay error (`door_final_err_mm`) | mean **`0.024 mm`**, max **`0.091 mm`** |
| Max intermediate door replay error (`door_max_err_mm`) | max **`0.822 mm`** |
| `old-run02` depth temporal sync MAE vs original `.npz` | mean **`2.108 mm`**, max **`4.647 mm`** |
| Unintended contacts across all 60 replays | **0** |
| Min assumed housing+bracket self-clearance (palm/thumb/fingers) | **`+7.16 mm`** (zero self-collision) |
| Min assumed housing+bracket env clearance (overall / pane / stand / table) | **`+40.33 mm`** (`+122.86` / `+62.80` / `+70.02 mm`) |

---

## Step B2: `L_under` Re-Fit & Offline Dev Comparison

Fitted strictly on the **48 `train` demos (403 anchor rows)** and evaluated on the **12 `dev` demos (106 anchor rows)** using the exact `run02_explicit` 61D clean base-frame state (NO 3D script sub-phase one-hot), 384D 8×8 current-frame local visual feature (`extract_local_visual`), 3-point palm-relative interface (`0.5 / 1.0 / 2.0 s`), and ridge regularization `alpha=1.0`.

| Head & Camera Eval (12 Dev Demos, 106 Rows) | Pos Mean `0.5 / 1.0 / 2.0 s` (mm) | Pos P90 `0.5 / 1.0 / 2.0 s` (mm) | Rot Mean `0.5 / 1.0 / 2.0 s` (deg) | Rot P90 `0.5 / 1.0 / 2.0 s` (deg) |
|---|---:|---:|---:|---:|
| `L_old` on `old-run02` (historical baseline) | `8.56 / 10.58 / 13.14` | `11.50 / 12.39 / 16.87` | `0.40 / 0.44 / 0.44` | `0.63 / 0.67 / 0.67` |
| `L_old` on `under-proto01` (unadapted shift) | `35.27 / 50.41 / 42.03` | `39.73 / 54.90 / 47.12` | `2.18 / 2.56 / 2.56` | `2.57 / 3.03 / 3.03` |
| **`L_under` on `under-proto01` (locked, `alpha=1.0`)** | **`6.12 / 7.60 / 10.48`** | **`8.39 / 9.79 / 15.15`** | **`0.36 / 0.40 / 0.40`** | **`0.48 / 0.52 / 0.52`** |

*Note*: Diagnostic ridge sweep on dev (`alpha=0.3: 5.53/7.12/9.85`, `1.0: 6.12/7.60/10.48`, `3.0: 6.89/8.38/11.48`, `10.0: 8.43/10.42/14.09 mm`) confirmed well-conditioned fit; we locked exact original `alpha=1.0` without hyperparameter tuning on dev.

---

## Step B3: `Base_under` Supervised Adaptation (Pilot-12 -> Full-48)

An independent supervised trainer (`train_base_under.py`, zero edits to `bce_dexs0_v2/`) initialized from frozen `Base Dex-S0 v2` (`9d549743...9a9a`, `37,085,228` parameters, 12D world-frame action semantics) and adapted on `under-proto01` open-door windows (`vlm_skill <= 2`, `4,469` train frames across 48 train demos; `1,154` dev frames across 12 dev demos) with exact Table IV RBF GP priors on `open_approach`/`open_shield`, Table V free-space synthetic augmentation (`p=0.85`) on `open_retract`, GPU transparent-glass depth degradation augmentation (`p_aug=0.35`, `p_heavy=0.10`), AdamW (`wd=1e-6`, cosine LR `1e-4 -> 1e-5`, warmup 5 epochs, `batch_size=96`, `bfloat16` autocast). `best.pt` was selected **strictly by lowest 12-demo dev `val_loss_mix = 0.65 * clean + 0.35 * deg85`** (zero test/calibration feedback).

![Base_under Training Curves](media/b3_base_under_curves.png)

### Offline 12-Demo Dev Validation Comparison

| Model / Stage | Camera | Train Demos / Steps | Dev `val_clean` | Dev `val_deg85` | Dev `val_mix` | Contact 8-Step Euler MAE (clean / deg85, mm) | `open_shield` Clean-Prior MAE (clean / deg85, mm) | Free `+20 mm` Track MAE (mm) |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Frozen `Base_old` | `old-run02` | — | `0.13298` | `0.13289` | `0.13295` | `2.75` / `2.75` | `1.49` / `1.49` | `0.44` |
| Frozen `Base_old` (unadapted OOD) | `under-proto01` | 0 / 0 | `1.61586` | `1.64625` | `1.62650` | `16.91` / `16.57` | `15.38` / `14.95` | `0.68` |
| `Pilot-12` (small-sample check) | `under-proto01` | 12 / 720 (60 ep) | `0.11022` | `0.11414` | `0.11159` | `2.51` / `2.63` | `1.20` / `1.25` | `0.20` |
| **`Full-48 best.pt` (locked, ep 120)** | **`under-proto01`** | **48 / 5,640** | **`0.10342`** | **`0.10335`** | **`0.10340`** | **`2.50` / `2.47`** | **`1.26` / `1.29`** | **`0.30`** |
| `Full-48 final.pt` (ep 180) | `under-proto01` | 48 / 8,460 | `0.10630` | `0.10310` | `0.10518` | `2.31` / `2.27` | `1.11` / `1.06` | `0.19` |

### Per-Skill Offline `+20 mm` Bias-Recovery Diagnostic (`Base_under best.pt`, 12 Dev Demos)

| Skill | Free % | Residual Bias (mm) | `+20 mm` Bias Correction (%) | MAE vs GT (mm) | MAE vs Biased Prior (mm) | Finger MAE (rad) |
|---|---:|---:|---:|---:|---:|---:|
| `open_approach` | `0.0%` | `+4.17` | **`79.1%`** | `2.77` | `6.62` | `0.0038` |
| `open_shield` | `0.0%` | `+1.25` | **`93.7%`** | `1.39` | `7.05` | `0.0038` |
| `open_retract` (free-space) | `100.0%` | `+19.79` | `1.0%` (follows prior) | `6.80` | **`0.30`** | `0.0131` |

---

## Step B4: Calibration & Readiness Verification on `92000–92004`

Evaluated in a single Isaac Sim 5.1 session (`batch=1`, single worker, R1 OFF, `q_preobs=None`, identical physics & scene to A2). Per-episode logs are in [b_cal_rollouts.csv](b_cal_rollouts.csv).

| Arm (5 Seeds: `92000–92004`) | Camera | Upstream & Cadence | Base | Clean (`>=120 mm`, 0 col) | Collisions | Grip Reached | Mean Max Door (mm) | Min..Max Door (mm) | Min Pane Clr (mm) | Mean Replan (ms) |
|---|---|---|---|---:|---:|---:|---:|---|---:|---:|
| *A2 ref*: `Ref_old` | `old-run02` | `Ref` (corner 11) | `Base_old` | `5/5 (100%)` | `0/5` | `5/5` | `133.81` | `130.05..136.56` | `+3.28` | `56.3` |
| *A2 ref*: `L_old` | `old-run02` | `L_old` (corner 11) | `Base_old` | `5/5 (100%)` | `0/5` | `5/5` | `126.71` | `120.15..138.00` | `+4.89` | `65.3` |
| *A2 fail*: `Ref_under` | `under-proto01` | `Ref` (corner 11) | `Base_old` | `0/5 (0%)` | `5/5` | `5/5` | `138.00` | `138.00..138.00` | `-0.38` | `58.5` |
| *A2 fail*: `L_old_under` | `under-proto01` | `L_old` (corner 11) | `Base_old` | `0/5 (0%)` | `0/5` | `0/5` | `0.00` | `0.00..0.00` | `+8.02` | `59.3` |
| **B4 Control: `L_under__Base_old`** | `under-proto01` | `L_under` (corner 11) | `Base_old` | **`0/5 (0%)`** | **`5/5`** | **`5/5`** | `138.00` | `138.00..138.00` | `-0.32` | `59.1` |
| **B4: `Ref__Base_under`** | `under-proto01` | `Ref` (corner 11) | **`Base_under`** | **`5/5 (100%)`** | **`0/5`** | **`5/5`** | **`135.81`** | `133.21..138.00` | `+2.71` | `66.3` |
| **B4: `U0_clean__Base_under`** | `under-proto01` | **`U0_clean` (fixed 10)** | **`Base_under`** | **`5/5 (100%)`** | **`0/5`** | **`5/5`** | **`134.31`** | `131.78..136.99` | `+2.59` | `63.5` |
| **B4: `L_under__Base_under`** | `under-proto01` | **`L_under` / U1 (corner 11)** | **`Base_under`** | **`5/5 (100%)`** | **`0/5`** | **`5/5`** | **`130.31`** | `127.11..134.15` | `+0.38` | `59.8` |

### Side-by-Side Verification Clip (`s92000`, `under-proto01`, R1 OFF)

- Preview (`t=00, 28, 55, 82`): ![B4 s92000 Preview](media/b_s92000_adapted_clip_preview.jpg)
- Full 20 Hz H.264 clip (`172 KB`): [media/b_s92000_adapted_clip.mp4](media/b_s92000_adapted_clip.mp4)

### Key Attribution Findings
1. **Why `L_under` alone is insufficient (`L_under__Base_old` = `0/5` clean, `5/5` collisions)**: Re-fitting `L` immediately recovers handle reach (`0/5` -> `5/5` grip, `0.00` -> `138.00 mm` opening), but frozen `Base_old` still hallucinates a `-16..-19 mm` depth-OOD lateral bias into the glass pane (`5/5` collisions at `t=24..31`).
2. **Both `U0` and `U1` cleanly pass readiness under `Base_under` (`5/5` each, `0/5` collisions)**: With both `L_under` and `Base_under` locked, `U0_clean` (`134.31 mm`, `min clr +2.59 mm`) and `U1 = L_under` (`130.31 mm`, `min clr +0.38 mm`) both reliably engage the handle and open the shield cleanly with zero pre-observation motion (`q_preobs=None`). Note that `L_under` runs closer to the glass pane on `s92004` (`+0.38 mm` min clearance vs `+2.59 mm` for `U0_clean`), providing realistic sensitivity headroom for Batch R's 16-layout zero-retrain transfer test (`r01..r16`).
