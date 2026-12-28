# Stage T Report: Matched-Budget On-Policy Residual PPO Retraining (`R0` vs `Rnew`)

**Task**: `004-residual` / Stage `T` (`T/`)
**Locked Track**: `under-proto01__base-3facdb7d__u1-94679413`
**Frozen Base (`Base_under`)**: `base_dexs0_v2_under_proto01_ep120_3facdb7d` (file SHA-256 `3facdb7df4535e26b2ee5812d6a623a2fcbf7206ec1d819dc0c1d4fb7266d360`, state SHA-256 `2da1f733b02323768edfa3e676bf33dffa5ff5cde126f5379d65974673266d67d` — verified bit-for-bit unchanged before and after all 4 runs)
**Frozen Upstream `U1` (`L_under`)**: `L_under_proto01_alpha1_94679413` (file SHA-256 `946794138ea4ef6dc4ae0a9ed9995cb85b0e0abddb9395227d13aae95966b379`)
**Locked Camera**: `under-proto01` (config SHA-256 `5cccc20fe0a81aede1ffcbe371d68459cfa0aa41bbff4fa52803e047e1cbdbcc`)
**Holdout Isolation**: `holdout.csv` / `holdout_layouts_32.json` (`98401..98432`) **NEVER read or touched** during Stage `T`.
**Checkpoint Selection Policy (`PROTOCOL.md` §T.5)**: Strictly locked to each run's fixed **`ep 240` (`ckpt_ep240.pt`)** final checkpoint for Stage `E` (zero dev- or test-based cherry-picking).

---

## 1. Executive Summary & Locked Checkpoints for Stage E

Stage `T` executes matched-budget, strictly from-scratch on-policy asymmetric residual PPO retraining across two seeds (`401`, `409`) and both live closed-loop upstreams (`U0 -> R0`, `U1 -> Rnew`) under `under-proto01` + frozen `Base_under`. Within each seed, `R0` and `Rnew` start from the **exact same initial checkpoint** (`init_seed{401,409}.pt` capturing actor weights, 4-critic ensemble weights, Adam optimizer states, and PyTorch CPU/CUDA + NumPy RNG states) and train over the **exact same 240 pre-locked balanced layouts** with zero artificial skew, bias, depth corruption, or extra friction. Legacy `R1` (`80679453`) was **never** used as an initialization.

All 4 sequential single-GPU runs (`RTX 5090`, single `labsim` worker `batch=1`) completed cleanly with **zero NaN/Inf**, **zero history reset leakage** (`max_hist_reset_diff = 0.0`), **zero action clipping saturation** (`0.0000`), healthy KL trust-region behavior (`mean approx_kl = 0.0125–0.0130 < 0.025`), and verified `weights_only=True` + `v1`-invariant checkpoints.

### Four Locked `ep 240` Checkpoints Ready for Stage E

| Model Key | Train Upstream | Train Seed | Local Artifact (Relative) | Full Lowercase 64-Hex SHA-256 (`ckpt_ep240.pt`) | Actor State SHA-256 (16-hex) |
|---|---|---:|---|---|---|
| **`R0/401`** | `U0` | `401` | `stage_t/R0_seed401/ckpt_ep240.pt` | `22ef3851568f45da0f78c856f48d5dab0f90d653d2165d2023eae5044354bccb` | `e48f5e860afdba5c` |
| **`Rnew/401`** | `U1` | `401` | `stage_t/Rnew_seed401/ckpt_ep240.pt` | `9b0dc1b4322bec69f1525c1a5588732686b7d77f81dff41cbd5973b04143780e` | `6c29981fe8cc614d` |
| **`R0/409`** | `U0` | `409` | `stage_t/R0_seed409/ckpt_ep240.pt` | `43198ed72d6cf884192ec08203eb0cc3d8e865027623996b835c24ddeac14066` | `b12e7f6ee7e4ef60` |
| **`Rnew/409`** | `U1` | `409` | `stage_t/Rnew_seed409/ckpt_ep240.pt` | `a4574fb3c75ff355dea13d63e948c8a962420e8f24e456989c8dec702fe96d6e` | `8831ef50ab5687da` |

![Stage T Matched-Budget Residual PPO Training Curves & Dev-8 Trend](media/t_training_curves.png)

---

## 2. Shared Configuration & Exact Diffs vs `bce_dexs0_v2/train_ablation_ppo.py`

### 2.1 Shared `ablation_warm_v1` Architecture, Reward & PPO Hyperparameters
All 4 runs share the identical `ResidualAblationActor(version="v1")` (293,048 trainable parameters; 16×39 proprioceptive + unclamped PD torque proxy history; strictly invariant to `a_base` and `f_vision`), 4-critic LayerNorm `AsymmetricValueEnsemble` over `(hist, a_base, priv_9)`, and exact `ablation_warm_v1` PPO + GAE + SIL hyperparameters:

| Category | Setting | Exact Value |
|---|---|---|
| **Policy Interface** | Version / Actor Params / Action Bounds | `v1` / `293,048` / `±18 mm` pos, `±0.10 rad` world rotvec, `±0.75 rad` fingers (URDF clamped) |
| **Actor Architecture** | Temporal CNN + MLP / Init | `c1=64, c2=112, hidden_dim=256`, strict zero-init `mean_head`, `log_std=(init=-2.8, min=-5.0, max=-1.6)` |
| **Critic Architecture** | Asymmetric Value Ensemble | `num_critics=4`, `priv_dim=9` (with `skew_deg = 0.0`), `c1=64, c2=112, hidden_dim=256` |
| **Episode & Budget** | Episodes / Steps / Warmup / Rollout | `240` eps (`40` critic-only warmup + `200` active PPO), `89` steps/ep (`0..88`), `rollout_eps=8`, `batch_size=128` |
| **PPO & GAE** | Discount / GAE / Clip / KL Guard | `gamma=0.99`, `gae_lambda=0.95`, `clip_eps=0.10`, `target_kl=0.025`, `max_grad_norm=1.0` |
| **Optimizers & Epochs** | Adam LRs / Update Epochs | `actor_lr=5e-5` (`ppo_epochs=3`), `critic_lr=3e-4` (`critic_epochs=8`), `vf_coef=0.5` |
| **Regularization & SIL** | Entropy / Actor L2 / SIL | `ent_coef=0.0005`, `actor_l2_coef=0.02`, `sil_coef=0.15`, `sil_return_threshold=85.0` |
| **Reward (`resrl_open_env_v2`)** | Exact Minimalist Terms | `W_PROG`, `W_GOAL_CLEAN`, `W_GOAL_COLLIDED`, `W_GOAL_FINAL_CLEAN`, `W_LAT`, `W_COL`, `W_REG` (unchanged) |

### 2.2 Necessary Diffs vs `bce_dexs0_v2/train_ablation_ppo.py`
Per `PROTOCOL.md` §T.1, we retained the exact `resrl_ablation_policy.py` policy/critic/agent classes and `ablation_warm_v1` hyperparameters and made only the following protocol-required changes in `stage_t/train_r04_ppo.py` and `stage_t/worker_r04.py`:

1. **Single Worker (`batch=1`) & Locked `under-proto01` Environment**: Replaced the 2-worker `OpenShieldResRLEnvV2` pool (overhead/legacy wrist camera with synthetic skew & depth degradation) with `SingleWorkerR04Client` (`workers=1, batch=1`) running `worker_r04.py` on locked `under-proto01` (`camera_config.json` SHA verified) and frozen `Base_under` (`3facdb7d`).
2. **Real Live Upstreams (`U0` vs `U1`), Zero Synthetic Perturbations**: Removed all artificial coarse skew/bias, depth corruption (`degrade_depth=False`), and extra friction overrides (`priv[8] = 0.0`); added live `U0` (`U0_clean_local_fixed10`, 9 replans `[0,10,...,80]`) and live `U1` (`L_under_proto01_alpha1_94679413`, 11 corner replans `[0,10,12,20,24,34,44,54,64,74,78]`).
3. **Matched Per-Seed Initialization (`init_seed{401,409}.pt`)**: Added `--make-init-only` and `load_init_checkpoint_into_agent` so `R0` and `Rnew` within each seed load bit-for-bit identical initial actor, 4-critic ensemble, Adam optimizer states, and PyTorch CPU/CUDA + NumPy RNG states via `weights_only=True`.
4. **Pre-Locked Balanced 240-Layout Schedules & Dev-8 Evaluation**: Replaced online seed ranges (`91000+`, `98000..98009`) with pre-locked `train_layouts_{401,409}.json` (240 layouts each, 60 per regime, zero overlap with `holdout_layouts_32.json` or `dev_layouts_8.json`) and deterministic `dev_layouts_8.json` evaluation at `ep 0, 40, 140, 240`.
5. **Fixed Checkpoint Schedule (`ep 40, 140, 240`) & Exact Accounting**: Replaced `best.pt` dev-score selection with fixed `ckpt_ep040.pt`, `ckpt_ep140.pt`, `ckpt_ep240.pt` saves, resumable `latest_resume.pt` snapshots every 40 episodes, explicit `paired04.enabled(policy, tick)` masking (all 89 ticks active for `R0` and `Rnew`), and explicit tracking of `env_steps`, `warmup_rollouts`, `active_rollouts`, `actor_grad_updates`, `critic_grad_updates`, `kl_early_stops`, and `max_hist_reset_diff`.

---

## 3. Matched Initialization & Layout Isolation Audit

- **Shared Initial Checkpoints (`weights_only=True` verified)**:
  - **Seed `401`** (`stage_t/init_seed401.pt`):
    - File SHA-256: `e5798d7d2f2efedab423d30e7e9d884caa4c34aa7057c3edffd4d81636c8456d`
    - Actor state SHA-256: `1ae8f87441357d334a37d0b6d7ab7cf67359ad4559a49d54d1eae9887aecb80f`
    - Critic state SHA-256: `9b9eb1f5e96c413ad8e6abf491d617f6f2252c8244bb202886a6b1e3d75906b2`
  - **Seed `409`** (`stage_t/init_seed409.pt`):
    - File SHA-256: `6f2097f7409d664b9b3269bca5a520bbfed38cb0ba6bac634247a9a2e25ba7da`
    - Actor state SHA-256: `f9971ef4f0cc47b0027017111f00ed386dddb61020408a796268e2d331c10a1c`
    - Critic state SHA-256: `e786ff06f118f9994cf800b1ee7552ebe529b88771882e1ca491a5fe7ce6da6b`
- **Layout Isolation**:
  - `train_manifest_401.csv`: 240 unique seeds (`60 normal`, `60 shift`, `60 yaw`, `60 shift_yaw`), `0` overlap with `dev_manifest_8.csv` or `holdout.csv` (`98401..98432`).
  - `train_manifest_409.csv`: 240 unique seeds (`60 normal`, `60 shift`, `60 yaw`, `60 shift_yaw`), `0` overlap with `dev_manifest_8.csv` or `holdout.csv`.
  - `dev_manifest_8.csv`: 8 unique seeds (`2` per regime, 2 blocks `d1, d2`), `0` overlap with `holdout.csv`.

---

## 4. Mandatory 8-Episode Dry-Run Audit (`PROTOCOL.md` §T.4)

Before launching any formal run, we executed an 8-episode active-PPO dry-run on `U1` (`Rnew`, seed `401`) using `dev_layouts_8.json` (`warmup=0`, `rollout_eps=8`):

| Dry-Run Metric | Observed Value | Gate Status |
|---|---:|---|
| Episodes / Env Steps | `8` eps / `712` steps (`8 × 89`) | PASS |
| NaN / Inf Check (obs, rewards, GAE, params, grads) | `0` | PASS |
| Max History Reset Frame Diff (`max_hist_reset_diff`) | `0.0` (all 16 frames identical at reset) | PASS |
| Active PPO Rollout KL (`approx_kl`, `target_kl=0.025`) | `0.02556` (`1` actor step, KL guard triggered cleanly on uncalibrated critic) | PASS (`< 0.05`) |
| PPO `clip_frac` / Action Saturation (`|u| >= 0.99`) | `0.0000` / `0.0000` | PASS |
| Critic Updates / `vf_loss` | `48` (`8 epochs × 6 minibatches`) / `87.97` | PASS |
| Wall Speed / Total Time | `12.46 s/ep` / `101.3 s` (+ `15.9 s` sim startup) | PASS |
| GPU Peak VRAM / Post-Exit Idle VRAM | `4,968 / 32,607 MiB` (15.2%) -> `22 MiB` idle | PASS |
| `Base_under` File SHA-256 Verification | `3facdb7d...66d360` unchanged | PASS |

No bugs were found in `worker_r04.py` or `train_r04_ppo.py`; the exact same unmodified codebase was then used for all 4 formal runs starting from their matched `init_seed{401,409}.pt` checkpoints.

---

## 5. Exact Interaction Budget, Gradient Updates, Wall Time & VRAM

Per `PROTOCOL.md` §T.4, we explicitly distinguish **200 active episodes** (`17,800` active env steps across `25` rollouts of 8 episodes = `712` steps/rollout, `ceil(712 / 128) = 6` minibatches/epoch) from **exact gradient updates**:
- **Critic gradient updates**: `30 rollouts × 8 critic_epochs × 6 minibatches = 1,440` (identical across all 4 runs: `240` during the 5 warmup rollouts + `1,200` during the 25 active rollouts).
- **Actor gradient updates**: `0` during warmup (`ep 1..40`), and up to `25 active rollouts × 3 ppo_epochs × 6 minibatches = 450` during `ep 41..240`, bounded dynamically by the shared KL early-stop trust-region guard (`target_kl = 0.025`).

| Run | Up. | Seed | Total Eps (Warm / Act) | Env Steps | Rollouts (Warm / Act) | Actor Grad Updates (of 450 max) | Critic Grad Updates | KL Early Stops | Mean / Max Active KL | Mean Clip Frac | SIL Promoted | Train Clean (240 / Act 200) | Sec / Ep | Total Wall Time | Peak VRAM (MiB) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`R0/401`** | `U0` | `401` | 240 (40/200) | 21,360 | 30 (5/25) | **368** | **1,440** | 14 | 0.0127 / 0.0216 | 0.397 | 29 | 29 / 27 | 12.05 | 55m 12s (`3312.2 s`) | 4,983 |
| **`Rnew/401`** | `U1` | `401` | 240 (40/200) | 21,360 | 30 (5/25) | **384** | **1,440** | 11 | 0.0125 / 0.0182 | 0.402 | 36 | 36 / 29 | 12.19 | 55m 58s (`3358.1 s`) | 5,230 |
| **`R0/409`** | `U0` | `409` | 240 (40/200) | 21,360 | 30 (5/25) | **369** | **1,440** | 15 | 0.0129 / 0.0217 | 0.415 | 34 | 34 / 31 | 12.00 | 54m 58s (`3297.5 s`) | 5,070 |
| **`Rnew/409`** | `U1` | `409` | 240 (40/200) | 21,360 | 30 (5/25) | **398** | **1,440** | 10 | 0.0130 / 0.0247 | 0.423 | 29 | 29 / 24 | 12.20 | 55m 57s (`3357.2 s`) | 4,983 |

*Notes*:
- Total Stage `T` formal GPU training wall time (including 4×8 deterministic dev evals per run = 272 episodes/run, 1,088 total episodes): **3h 42m 05s** (`13,325 s` compute + ~`64 s` sim init across 4 runs).
- Across all 4 runs, `max_hist_reset_diff = 0.0`, `mean_action_clip_sat_frac = 0.0000`, `replan_count = 9` on every `U0` episode and `11` on every `U1` episode, `active_ticks = 89` on every episode, and GPU VRAM returned cleanly to `22 MiB` between every run and after Run 4.

---

## 6. Checkpoint SHA-256 Registry & Integrity Audit

Every saved checkpoint (`ep040`, `ep140`, `ep240` across all 4 runs = 12 files) was reloaded via `torch.load(..., weights_only=True)` and `load_ablation_checkpoint(..., load_critic=True)` and verified for:
1. Exact file SHA-256 match against training logs and distinctness across all 4 `ckpt_ep240.pt` weights.
2. Exact zero-init actor preservation through critic warmup (`ep 40` actor state SHA-256 matches `init_seed{s}.pt` bit-for-bit, deterministic `max |u| == 0.0`).
3. Non-zero learned residual policy at `ep 140` and `ep 240` (`max |u| > 1e-4`), strict `v1` invariance to `(a_base, f_vision)` (`max diff == 0.0`), and exact `Base_under` invariance (`3facdb7d...` / `2da1f733...`).

| Run | Checkpoint | Env Steps | Actor / Critic Upd | Full 64-Hex File SHA-256 | Actor State SHA-256 (16-hex) |
|---|---|---:|---:|---|---|
| **`R0/401`** | `ckpt_ep040.pt` | 3,560 | 0 / 240 | `61abe815a1ac592c62c0cfa7e0742bb5af7e99e5a3b87742f834deec681c0781` | `1ae8f87441357d33` (= init 401) |
| **`R0/401`** | `ckpt_ep140.pt` | 12,460 | 160 / 816 | `77acfbc69a0ec4495374d420d8fc4f2ca13d6e8ffc929c9e97e8467c94c5acf7` | `6c07ea60862edd3b` |
| **`R0/401`** | **`ckpt_ep240.pt`** | **21,360** | **368 / 1,440** | **`22ef3851568f45da0f78c856f48d5dab0f90d653d2165d2023eae5044354bccb`** | **`e48f5e860afdba5c`** |
| **`Rnew/401`** | `ckpt_ep040.pt` | 3,560 | 0 / 240 | `0a1688e985848c62454becd54a5ad638f5b5678a606ebb6ff8bfe082ccd2d5ba` | `1ae8f87441357d33` (= init 401) |
| **`Rnew/401`** | `ckpt_ep140.pt` | 12,460 | 170 / 816 | `3f6fdc806e41227d9ef8816e4568daad1a09a7b4c6eea6617ea523ef930d6da5` | `7ad5afa5cdf28f8e` |
| **`Rnew/401`** | **`ckpt_ep240.pt`** | **21,360** | **384 / 1,440** | **`9b0dc1b4322bec69f1525c1a5588732686b7d77f81dff41cbd5973b04143780e`** | **`6c29981fe8cc614d`** |
| **`R0/409`** | `ckpt_ep040.pt` | 3,560 | 0 / 240 | `b309b24ab5a1d1a14b794ff9a2610e8c8ed175f9f421732bef38da1d00c1b468` | `f9971ef4f0cc47b0` (= init 409) |
| **`R0/409`** | `ckpt_ep140.pt` | 12,460 | 152 / 816 | `d52df8b1c0ea442cf15c2fb9e3554afe392df1580d7b1a22583952e5f37927be` | `d5fc73cc87351490` |
| **`R0/409`** | **`ckpt_ep240.pt`** | **21,360** | **369 / 1,440** | **`43198ed72d6cf884192ec08203eb0cc3d8e865027623996b835c24ddeac14066`** | **`b12e7f6ee7e4ef60`** |
| **`Rnew/409`** | `ckpt_ep040.pt` | 3,560 | 0 / 240 | `660fd76186c47fc658b425ad3f6479229373e8c9cea49cc582d80e8f8cccb95f` | `f9971ef4f0cc47b0` (= init 409) |
| **`Rnew/409`** | `ckpt_ep140.pt` | 12,460 | 171 / 816 | `3a0845c5202b3d1ae68948bdcf4f9d32622db14736078a83ba614c96473a93bd` | `36b489d2850e3e70` |
| **`Rnew/409`** | **`ckpt_ep240.pt`** | **21,360** | **398 / 1,440** | **`a4574fb3c75ff355dea13d63e948c8a962420e8f24e456989c8dec702fe96d6e`** | **`8831ef50ab5687da`** |

---

## 7. Deterministic Dev-8 Trend (`ep 0, 40, 140, 240`)

Each run was evaluated deterministically (`tanh(mean)`) on `dev_manifest_8.csv` (`N = 8`: 2 each of `normal`, `shift`, `yaw`, `shift_yaw`) under its own training upstream at `ep 0, 40, 140, 240`. These dev numbers are strictly diagnostic; Stage `E` uses the fixed `ep 240` weights without dev-based selection.

| Run (Eval Up.) | Ep | Clean SR | `>=120mm` | Collision | Mean Door (mm) | Mean Ret | Mean Lat F (N) | Mean `||u||` | Clean by Regime (`N/S/Y/SY`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **`R0/401`** (`U0`) | 0 | 37.5% (3/8) | 75.0% | 50.0% | 99.51 | 59.13 | 2.855 | 0.0000 | `2 / 1 / 0 / 0` |
| **`R0/401`** (`U0`) | 40 | 37.5% (3/8) | 75.0% | 50.0% | 99.49 | 59.61 | 2.843 | 0.0000 | `2 / 1 / 0 / 0` |
| **`R0/401`** (`U0`) | 140 | 37.5% (3/8) | 100.0% | 62.5% | 131.36 | 75.20 | 3.598 | 0.0655 | `1 / 1 / 0 / 1` |
| **`R0/401`** (`U0`) | **240** | **25.0% (2/8)** | **100.0%** | **75.0%** | **131.88** | **88.10** | **1.067** | **0.0957** | **`2 / 0 / 0 / 0`** |
| **`Rnew/401`** (`U1`) | 0 | 37.5% (3/8) | 62.5% | 50.0% | 128.02 | 67.31 | 1.494 | 0.0000 | `2 / 1 / 0 / 0` |
| **`Rnew/401`** (`U1`) | 40 | 37.5% (3/8) | 62.5% | 50.0% | 128.38 | 67.72 | 1.488 | 0.0000 | `2 / 1 / 0 / 0` |
| **`Rnew/401`** (`U1`) | 140 | 50.0% (4/8) | 87.5% | 37.5% | 130.55 | 93.90 | 0.685 | 0.0497 | `2 / 2 / 0 / 0` |
| **`Rnew/401`** (`U1`) | **240** | **50.0% (4/8)** | **87.5%** | **50.0%** | **130.44** | **87.74** | **1.246** | **0.0646** | **`2 / 1 / 1 / 0`** |
| **`R0/409`** (`U0`) | 0 | 37.5% (3/8) | 75.0% | 50.0% | 99.31 | 59.04 | 2.853 | 0.0000 | `2 / 1 / 0 / 0` |
| **`R0/409`** (`U0`) | 40 | 37.5% (3/8) | 75.0% | 50.0% | 99.49 | 61.81 | 1.266 | 0.0000 | `2 / 1 / 0 / 0` |
| **`R0/409`** (`U0`) | 140 | 50.0% (4/8) | 100.0% | 50.0% | 133.33 | 97.71 | 1.671 | 0.0630 | `2 / 1 / 0 / 1` |
| **`R0/409`** (`U0`) | **240** | **62.5% (5/8)** | **75.0%** | **12.5%** | **114.30** | **92.89** | **0.565** | **0.0658** | **`2 / 2 / 1 / 0`** |
| **`Rnew/409`** (`U1`) | 0 | 37.5% (3/8) | 62.5% | 50.0% | 127.84 | 67.08 | 1.484 | 0.0000 | `2 / 1 / 0 / 0` |
| **`Rnew/409`** (`U1`) | 40 | 37.5% (3/8) | 62.5% | 50.0% | 127.83 | 68.00 | 1.455 | 0.0000 | `2 / 1 / 0 / 0` |
| **`Rnew/409`** (`U1`) | 140 | 37.5% (3/8) | 75.0% | 50.0% | 128.83 | 68.24 | 3.148 | 0.0444 | `2 / 1 / 0 / 0` |
| **`Rnew/409`** (`U1`) | **240** | **25.0% (2/8)** | **62.5%** | **62.5%** | **124.23** | **54.69** | **2.092** | **0.0539** | **`1 / 1 / 0 / 0`** |

### Observations (Pre-Holdout Diagnostic Only)
- **Zero-init baseline parity (`ep 0` & `ep 40`)**: Both `U0` and `U1` start at identical `37.5%` (3/8) clean SR on `dev_manifest_8.csv`, with identical `ep 0 -> ep 40` deterministic outcomes confirming actor weights remained untouched during critic warmup.
- **Seed-dependent dev variance**: With `N = 8` dev layouts, `Rnew/401` improves dev clean SR (`37.5% -> 50.0%`, `+1` yaw rescue, `>=120mm` `62.5% -> 87.5%`) and `R0/409` improves (`37.5% -> 62.5%`, collisions `50.0% -> 12.5%`), whereas `R0/401` (`37.5% -> 25.0%`, despite `100% >=120mm` and `ret 59.1 -> 88.1`) and `Rnew/409` (`37.5% -> 25.0%`) trade higher/altered door push for extra collisions on `dev`. Notably, `Rnew` learned smaller deterministic residual norms (`||u|| = 0.0539–0.0646`) than `R0` (`0.0658–0.0957`), consistent with `U1`'s tighter closed-loop sensitivity discovered in Stages `D` and `F`.
- **Stage `E` readiness**: All four frozen `ckpt_ep240.pt` weights are ready for the 32-layout factorial holdout crossover evaluation (`416` scored episodes) in Stage `E`.

---

## 8. Delivered Artifacts in `T/`

- `report.md` — this Stage `T` audit and summary report.
- `t_summary.json` — machine-readable summary (dry-run audit, shared hparams, `Base_under` & init SHA-256s, all 4 runs' `ep040/140/240` SHA-256s, exact step/update counts, dev-8 scores, wall times, peak VRAM).
- `train_manifest_401.csv` — 240 pre-locked training layouts for seed `401`.
- `train_manifest_409.csv` — 240 pre-locked training layouts for seed `409`.
- `dev_manifest_8.csv` — 8 pre-locked diagnostic dev layouts.
- `train_curves.csv` — per-rollout (`ep 8, 16, ..., 240`, 120 rows across 4 runs) training metrics (`ma_sr`, `ma_door_mm`, `ma_ret`, `approx_kl`, `vf_loss`, `mean_u_norm`, `sil_promoted`, update counts).
- `dev_eval_log.csv` — all 16 deterministic dev-8 evaluations (`ep 0, 40, 140, 240` × 4 runs).
- `media/t_training_curves.png` — 4-panel training & dev-8 summary figure (`361.1 KB`).
