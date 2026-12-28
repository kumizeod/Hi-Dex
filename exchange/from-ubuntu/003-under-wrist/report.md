# 任务 003 总报告 ｜ 下置腕部相机、Qwen4 诊断与残差迁移（`003-under-wrist`）

- **对应任务单**：[`exchange/to-ubuntu/003-under-wrist/README.md`](../../to-ubuntu/003-under-wrist/README.md)（接收提交 `24993c4`，替代未启动的 `002-run02-review`）
- **硬件与隔离**：单卡 RTX 5090 严格分时运行（Isaac Sim 5.1 ↔ SGLang Qwen4 互不驻留）；仅仿真；旧工程（`bce_dexs0_v2/`、`run01/`、`run02_explicit/`、旧权重与旧相机）全程只读未修改；新产物独立存于 `$SCRATCH/bce224_route_b/run03_under_wrist/`；回传严格限于 `exchange/from-ubuntu/003-under-wrist/`。
- **阶段回传目录**：
  - 接收确认：[`ACK.md`](./ACK.md)（校验 6/6、自测 4/4、归档核对通过）
  - 批次 A：[`A-camera/report.md`](./A-camera/report.md)（`under-proto01` 标定/60 局首帧/净空 + `92000–92004` 30 局小测）
  - 批次 Q：[`Q-camwide/report.md`](./Q-camwide/report.md)（24 图角色映射 + Qwen4 分项诊断 + `thinking` 匹配对照 + 6 个未见布局配对验证）
  - 批次 B：[`B-adapt/report.md`](./B-adapt/report.md)（60 局同步重渲染 + `L_under` 重拟合 + `Base_under` 监督适配 + 校准验证）
  - 批次 R：[`R-transfer/under-proto01__base-3facdb7d__u1-94679413/report.md`](./R-transfer/under-proto01__base-3facdb7d__u1-94679413/report.md)（64 局零重训迁移主试验 + 16 局历史压力对照）

---

## 1. 核心结论总览

| 模块 | 锁定版本 / 范围 | 关键实测结果 | 核心结论 |
|---|---|---|---|
| **A1 · 下置机位** | `under-proto01`（仿真假设版，非真机标定；`config_sha256=5cccc20f...`） | 60/60 局原始 `t=0` 把手无遮挡（均 `59.2/75`、0/60 暗帧、`q_preobs=None`）；`open_shield` 全期外壳净空 `≥122.9 mm`（玻璃）/`≥69.2 mm`（备料台）/`≥7.2 mm`（拇指） | 相对 `old-run02`（47/60 把手 0 可见），下置掌心法兰位**从根上消除 `t=0` 遮挡**，`open_shield` 无碰撞隐患；`place_boat` 退手期仍有 `-1.3 mm` 擦门边（已单列）。 |
| **A2 · 旧模型小测** | `92000–92004`（30 局含跨通道拆分） | `Ref_old 5/5` → `Ref_under 0/5`（5/5 撞玻璃）；`L_old 5/5` → `L_under 0/5`（0/5 触把手）；`L_under+Base_old 0/5`；`L_old+Base_under 0/5` | **旧 `L` 和旧 `Base` 均对下置视角强敏感**，更换机位后不能直接复用旧视觉模型，必须同步适配两者。 |
| **Q · Qwen4 诊断** | `RadixArk/Qwen4-35B-A3B-NVFP4` + `CamWide`（不含推理过程文本） | 归档 `0/48` 原样 / `16/48` 去围栏（48/48 右把手正确、48/48 `open_shield`）。探针：`door_state 6/6`、`boat_state 6/6`、`given_state 10/12 (open_both 2/2)`、`direct/reversed 4/12 (0/2)`、`thinking=True` 仍 `direct open_both 0/2`（慢 27×）。**改进版 Locked V2** 在 6 个全新未见布局（36 问，同义指令）：**`35/36 (97.2%)` 原样精确命中、`open_both 6/6 (100%)`、误结束 `0`**（原版 `0/36` / 去围栏 `13/36` / `open_both 0/6`）。 | 根因不是看不见门或舟，而是**先出动作再想状态的自回归捷径 + 透明门状态在任务提示下的脆弱性**；“显式门/舟几何线索 + 状态前置结构化 JSON + `json_schema`（关思考）”可将双指令分化拉到 6/6。但仍有 1/36 关门误判风险，闭环必须保留门开度物理互锁。 |
| **B · 下置视觉适配** | `track = under-proto01__base-3facdb7d__u1-94679413` | 60/60 示教精确同步重渲染（`5,923` 帧，0 丢弃/0 补采，门末态误差 `0.024 mm`）。`L_under` 开发集 `6.12/7.60/10.48 mm`（优于旧机位 `L_old` 28%）；`Base_under`（ep 120，`3facdb7d`）开发集 `val_mix` 降 15.7× 至 `0.1034`。`92000–92004` 校准：`Ref 5/5`、`U0_clean 5/5`、`L_under 5/5`（均 0 碰撞）。 | 下置机位不仅恢复了 5/5 校准基准，而且**离线精度与 `Base` 拟合质量均明显优于旧手背机位**，达到进入 R 的前置门限。 |
| **R · 64 局残差迁移** | 16 预锁新布局（4 块×4 工况）× 4 组，冻结旧 `R1`（`80679453`），`residual_check.py` 退出码 `0` | **主试验**：`U0` `6/16 → 6/16`（`W=0, D=0, 0.0 pp`，碰撞 `7→7`）；**`U1 (L_under)` `7/16 → 1/16`（`W=0, D=6, −37.5 pp`，原成功损失率 `85.7%`，碰撞 `7→13`，4/4 块全受损，`normal` `4/4→0/4`）**；`U1 − U0 = −37.5 pp`。<br>**历史压力另表**（8 局 `hard_sticky_skew`，同锁定 `under-proto01 + Base_under`）：`U0_stress` `5/8 → 6/8`（`W=1, D=0, +12.5 pp`，均开度 `117.2 → 132.5 mm`）。 | **明确证伪“旧残差可直接跨上游无损迁移”**：旧 `R1` 在 `under-proto01 + Base_under` 上对自身 `U0_stress` 仍有效（`+12.5 pp`），对干净 `U0` 无害（`0.0 pp`），但切到闭环反应式上游 `U1 (L_under)` 后触发了**闭环正反馈失稳**（微小的 `-0.60 mm/step` `-Y` 静态残差偏置回灌到 `L_under` 的 61D 本体 + 384D 视觉重规划循环，在 `t=20→24` 诱发撞前玻璃或推进期净空耗尽），导致严重负迁移。 |

---

## 2. 关键局限与边界声明

1. **相机外参为仿真假设版（`under-proto01`）**：目前缺少真机相机型号标定表与支架 CAD 尺寸，因此外壳/支架几何与碰撞审计均为假设版结果，不可等同于真机硬件复刻；另在下游 `place_boat` 的 `release_exit` 阶段外壳距已开右门玻璃有 `-1.3 mm` 轻微擦边，后续若拓展到放舟闭环需收紧支架或微调退手路径。
2. **R 试验结论的精确适用边界**：因为 A2 证实旧 `Base` 在下置视角下 0/5 崩盘，B 将 `Base` 监督适配到了 `Base_under`（`3facdb7d`）；因此 R 衡量的是**在 `(under-proto01, Base_under)` 条件下，冻结历史 `R1` 对上游从 `U0` 切换到 `U1` 的迁移敏感性**。同时 `U0` 保持了训练时的固定 10 步刷新（9 次），`U1` 沿用 `run02` 的拐点 11 步刷新，报告的是整套上游切换的净效应。
3. **Qwen4 结果仅限 `CamWide` 总览视角与仿真投影候选**：未验证纯下置腕部输入下的语义决策；单次未见布局仍有 `1/36` 关门误判为开门的碰撞风险（`u04-closed-weigh`），在接入动作前必须加硬件/仿真门开度校验。
4. **样本量与分组相关性**：R 主试验为 4 个起始条件块 × 4 工况 = 16 个预锁布局（块内同初始手姿），应按块解读方向与机制证据，不作 64 独立布局的显著性外推。

---

## 3. 未完成项（按任务单本轮明确暂不启动）

- 未启动新残差训练（`Rnew` / 等预算 `R0` / 接触门控残差）；
- 未启动 Qwen4 LoRA 微调或让 Qwen4 接管闭环控制；
- 未启动 `place_boat` 闭环或多技能不重置串联；
- 未接入实测真机标定外参（`under-cal01`）或真机操作。

---

## 4. 复现命令索引（实验机，保持只读旧工程）

```bash
# 0. 包校验与自测（仓库根目录）
(cd exchange/to-ubuntu/003-under-wrist && sha256sum -c SHA256SUMS)
$HOME/miniconda3/envs/rpent/bin/python -B exchange/to-ubuntu/003-under-wrist/test_003.py -v
$HOME/miniconda3/envs/rpent/bin/python -B exchange/to-ubuntu/003-under-wrist/qwen_probe.py exchange/from-ubuntu/001-run02/03-semantics

# 1. A-camera（单次 Isaac Sim 会话完成 A1 + A2 + Q 未见图预渲染）
$HOME/miniconda3/envs/labsim/bin/python -u $SCRATCH/bce224_route_b/run03_under_wrist/a_camera/run_batch_a.py

# 2. Q-camwide（退出仿真后单卡启动 SGLang Qwen4 + --reasoning-parser qwen4）
$HOME/miniconda3/envs/rpent/bin/python -u $SCRATCH/bce224_route_b/run03_under_wrist/q_camwide/run_batch_q.py

# 3. B-adapt（同步重渲染 60 局 → 重拟合 L_under → 训练 Base_under → 92000-92004 校准）
$HOME/miniconda3/envs/labsim/bin/python -u $SCRATCH/bce224_route_b/run03_under_wrist/b_adapt/step_b1_rerender_60demos.py
$HOME/miniconda3/envs/rpent/bin/python -u $SCRATCH/bce224_route_b/run03_under_wrist/b_adapt/step_b2_fit_L_under.py
$HOME/miniconda3/envs/rpent/bin/python -u $SCRATCH/bce224_route_b/run03_under_wrist/b_adapt/train_base_under.py
$HOME/miniconda3/envs/labsim/bin/python -u $SCRATCH/bce224_route_b/run03_under_wrist/b_adapt/step_b4_cal_verify.py

# 4. R-transfer（64 局主试验 + 16 局历史压力另表 + 官方 checker 核验）
$HOME/miniconda3/envs/labsim/bin/python -u $SCRATCH/bce224_route_b/run03_under_wrist/r_transfer/run_batch_r.py
$HOME/miniconda3/envs/rpent/bin/python -B exchange/to-ubuntu/003-under-wrist/residual_check.py \
  exchange/from-ubuntu/003-under-wrist/R-transfer/under-proto01__base-3facdb7d__u1-94679413/plan.csv \
  exchange/from-ubuntu/003-under-wrist/R-transfer/under-proto01__base-3facdb7d__u1-94679413/rollouts.csv
```

---

## 5. 下一步建议

1. **针对 `R-transfer` 发现的闭环正反馈失稳（最直接的高价值下一步）**：
   - **架构先堵住自由空间偏置回灌**：给残差加**接触/近距门控**（例如在 `open_approach` 自由空间或无力矩信号前强制 `a_res = 0`，或加零偏置惩罚 + 给 `U1` 注入带残差状态的在线 rollout），再按 `RESIDUAL.md` 开展等预算的 **`Rnew`（在 `U1` 真实闭环分布上训练）vs `R0`（在 `U0` 上训练）** 并测回 `U0` 遗忘。
   - **同步提升 `U1` 偏航鲁棒性**：本轮 `U1 + off` 在 `shift` 做到 `3/4 (75%)`，但在 `yaw` / `shift_yaw` 仍为 `0/8`；建议去掉线性头中的绝对掌位置输入（做平移/偏航等变）或结合 `under-proto01` 上门轨（`z≈0.332 m`）几何特征，把 `yaw` 失败先压进残差可接手范围。
2. **真机标定落地**：一旦拿到实测下置相机型号与 3D 打印法兰支架尺寸，建立 `under-cal01` 替换 `under-proto01`，并在放舟 `release_exit` 复核无碰后再开启多技能串联。
3. **Qwen4 接入闭环前提**：保留 `Locked V2` 提示与 `json_schema`，并在技能调度层增加基于实测门开度的安全互锁，防止 `1/36` 类关门误判直接触发 `place_boat`。
