# ACK · 任务 004（`004-residual`）

- **接收任务提交号**：`805636caa3c4e7938180124a554aa89145e21701`（分支 `bce224-exchange`）
- **独立工作目录**：`$SCRATCH/bce224_route_b/run04_residual/`（旧工程 `bce_dexs0_v2/`、`run01/`、`run02_explicit/`、`run03_under_wrist/` 与 001–003 全部只读不覆盖；回传严格限于 `exchange/from-ubuntu/004-residual/`，不写根目录 `report/`）。

## 1. 包校验、自测与 003 归档复算

| 核验项 | 结果 |
|---|---|
| `SHA256SUMS`（`exchange/to-ubuntu/004-residual/`） | **7/7 OK**（`README.md`, `REVIEW.md`, `PROTOCOL.md`, `IO.md`, `holdout.csv`, `paired04.py`, `test_004.py`） |
| `python -B exchange/to-ubuntu/004-residual/test_004.py -v`（`rpent` Python 3.11） | **7/7 OK**（`0.023s`） |
| `paired04.py prior` 复算 003 实表 | **OK**（64 行；`U0`: `6→6`, `W=0, D=0, 0.0 pp`；`U1`: `7→1`, `W=0, D=6, −37.5 pp`，losses=`r01,r05,r06,r09,r13,r14`） |

## 2. 冻结轨道、权重与训练入口核对

全部与 003 冻结配置 `u0_r1_config.json` 一致且可读：
- **`track`**：`under-proto01__base-3facdb7d__u1-94679413`
- **`camera_id`**：`under-proto01`（无预观察 `q_preobs=None`，`config_sha256=5cccc20f...`）
- **`base_id`**：`base_dexs0_v2_under_proto01_ep120_3facdb7d`（SHA-256 `3facdb7df4535e26b2ee5812d6a623a2fcbf7206ec1d819dc0c1d4fb7266d360`）
- **`U0`**：`U0_clean_local_fixed10`（固定 10 步刷新 9 次；接近/撤手世界锚定，推门局部锚定）
- **`U1`**：`L_under_proto01_alpha1_94679413`（SHA-256 `946794138ea4ef6dc4ae0a9ed9995cb85b0e0abddb9395227d13aae95966b379`，拐点 11 步刷新）
- **冻结旧 `R1`**：`R1_ablation_warm_v1_80679453`（SHA-256 `80679453fea41fcb16a7f699682ca76d94d8d3dd5f74b723612c9f8783cd500f`，v1 接口 `16×39`）
- **原 PPO 训练入口**：`$SCRATCH/bce_dexs0_v2/train_ablation_ppo.py` + `resrl_ablation_policy.py`（v1 Actor 293,048 参数，4-Critic LayerNorm `AsymmetricValueEnsemble`，40 局 Critic 预热 + 200 局 PPO 更新，将在独立副本中复用完全一致的 v1 PPO 实现，单 worker、`batch=1`，无手工歪轨/深度破坏）。

## 3. 布局去重与预锁清单

已对 004 `holdout.csv`（SHA-256 `b04ea7f4134949b05f3ad4bbfc1101b6eb96b050ad14728a2df82a020f557c3b`，32 个布局 `h01..h32`，种子 `98401..98432`）与全部历史种子（60 条示教、`92000–92004`、`p01..p12`、`r01..r16`、`85000–85029`、`91000–91299`、`98000–98009`）核验：**0 冲突**。并已完成运动学可达性预检（最大初姿 IK 误差 `≤0.025 mm / ≤0.022°`）：

- **D / F**：严格沿用 003 的 16 个布局（`r01..r16`，`plan.csv` + `events.csv`），D 80 局、F 32 局。
- **T 训练集（独立预锁）**：种子 `401`（240 局，`971001..971240`，60 组 × 4 工况，覆盖 8 个符号象限）与种子 `409`（240 局，`972001..972240`，同结构）；两上游在同种子下共享完全相同的 240 个训练复位与同一起始权重/优化器/随机状态。
- **T/F 开发集（独立预锁）**：8 局（`dev01..dev08`，`970001..970008`，2 块 × 4 工况），用于 F 数值复现容差估计与 T 管线预跑/第 40、140、240 局趋势监控（绝不触碰留出集）。
- **E 留出集**：`holdout.csv` 32 布局 × 13 组 = 416 局，8 块 `k1..k8` 块内共享同一起始手姿。

## 4. 首批预计资源与阻塞项

- **GPU**：单卡 RTX 5090（`32607 MiB`，当前空闲 `22 MiB`）。
- **预计节奏**：先跑 **D（80 局，~14 min）并立刻推送第一批** → 接着跑 **F（32 局 + 开发容差校验，~8 min）并推送** → 并行已备好 T 的独立单-worker PPO 训练器，先做 8 局开发预跑确认零 NaN/KL/显存，再跑完 4 组等预算重训（`401/409 × R0/Rnew`，各 240 局，分段断点保存，预计 ~80–100 min）并推送 → 跑 **E（416 局，~45 min）并推送** → 释放仿真后做 **Q 离线同图复核** → 汇总最终 `report.md`。
- **当前阻塞项**：无。
