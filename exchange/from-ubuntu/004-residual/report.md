# 任务 004 总报告 ｜ 上游换了，残差还能纠错吗（`004-residual`）

- **对应任务单**：[`exchange/to-ubuntu/004-residual/README.md`](../../to-ubuntu/004-residual/README.md)（接收提交 `805636c`；只做 Isaac Sim `open_shield`，单卡 RTX 5090 分时运行，单 worker、`batch=1`）
- **冻结系统轨道**：`under-proto01__base-3facdb7d__u1-94679413`（无预观察，冻结 `Base_under` `3facdb7d`、`L_under` `94679413`、`U0_clean_local_fixed10`、旧 `R1` `80679453`；旧工程与 001–003 全部只读未改动）
- **独立本地工作目录**：`$SCRATCH/bce224_route_b/run04_residual/`；所有回传严格位于 `exchange/from-ubuntu/004-residual/`
- **分阶段回传链接**：
  - 接收确认：[`ACK.md`](./ACK.md)
  - Stage D（80 局分时掩码）：[`D/report.md`](./D/report.md) · [`D/result.json`](./D/result.json) · [`D/rollouts.csv`](./D/rollouts.csv) · [`D/trace.csv`](./D/trace.csv)
  - Stage F（32 局固定世界系参考回放）：[`F/report.md`](./F/report.md) · [`F/result.json`](./F/result.json) · [`F/equivalence_audit.json`](./F/equivalence_audit.json) · [`F/drift_16layouts.csv`](./F/drift_16layouts.csv)
  - Stage T（4 组 240 局等预算重训）：[`T/report.md`](./T/report.md) · [`T/t_summary.json`](./T/t_summary.json) · [`T/train_curves.csv`](./T/train_curves.csv)
  - Stage E（416 局全新留出交叉复测）：[`E/report.md`](./E/report.md) · [`E/result.json`](./E/result.json) · [`E/rollouts.csv`](./E/rollouts.csv) · [`E/events.csv`](./E/events.csv)
  - Stage Q（离线同图复核）：[`Q/report.md`](./Q/report.md) · [`Q/q_offline_summary.json`](./Q/q_offline_summary.json)

---

## 1. 对本轮两个核心问题的直接回答

### 问题 1：在 U1 上，关掉接近段残差能否保住原成功？固定上游世界系参考后，早期分离和碰撞是否减轻？

**答案：能保住绝大多数原成功（但仍无救回），且固定上游世界系参考大幅削弱了早期分离并清除了全部撞前玻璃。**

1. **Stage D（003 的 16 布局 × 5 组 = 80 局，`paired04.py diag` 退出码 `0`）**：
   - `U1/off`（7/16）与 `U1/R1`（1/16，`-37.50 pp`，损失 `r01, r05, r06, r09, r13, r14`）在 16/16 局上完全复现 003。
   - **仅开接近段 `U1/early`（`t=0..23`）**就跌至 **2/16（`-31.25 pp`，碰撞 `7→11`）**，独自复现了 `r01/r06` 撞前玻璃与 `r05/r13` 擦侧门板。
   - **关掉接近段（`U1/late` 24–88 / `U1/slide` 24–77）**将严格成功从 `1/16` 拉回 **`6/16`（`+31.25 pp`，一次性消除全部 6 次新增碰撞，峰值侧力均值从 `32.81 N` 降至 `1.89 / 2.01 N`）**，且 `slide` 与 `late` 无差异（`0.00 pp`，`r09` 的 `t=82` 撤手擦碰已随去除 `0..23` 消失）。
   - 但相对 `U1/off`，任意时间窗旧 R1 均 **0 救回（`W=0`）**，`late/slide` 仅让 `r10` 略欠开至 `115.7/117.0 mm`（`-6.25 pp`，0 碰撞）。
2. **Stage F（同 16 布局 × 2 组 = 32 局固定 `U1/off` 世界系参考回放，`paired04.py replay` 退出码 `0`）**：
   - SE(3) 往返误差 `1.47e-15`；`F/off` 与实时 `D/off` 做到 **16/16 严格成功与碰撞完全等价**（15/16 局轨迹差 `≤0.90 mm`）。
   - 仅固定上游 `U1` 的世界系粗参考（`Base_under`、深度、本体、手指与 IK 全部实时）后：**全部 6/6 次撞前玻璃彻底消失（`6→0`）**，`U1/R1` 从 `1/16 (-37.5 pp)` 恢复至 **`5/16 (-12.5 pp)`**（救回 `r01, r09, r13, r14`），`R1 − off` 腕部漂移在 `t=24` 下降 **−50.8%**（`6.50→3.20 mm`）、在违规前下降 **−72.3%**（`13.09→3.63 mm`）。
   - 剩余 2 局损失（`r05, r06`，`off` 净空仅 `~2 mm`）经轨迹拆解确认来自 `Base_under` 自身在 `t=20→24` 对微移深度与手指的次级闭环放大。**结论：上游 `L_under` 重规划是主导放大器，下游 `Base_under`/手指耦合是次级放大器。**

---

### 问题 2：用 U1 真实闭环分布等预算训练的 `Rnew`，能否胜过 `R0`、`off` 和 `slide`？换回 `U0` 代价多大？

**答案：匹配训练大幅缓解了旧 R1 的剧烈负迁移，但两粒训练种子结果分裂，均未超过 `U1/off`；按协议判据，继续以 `U1/off` 为运行基线。**

- **Stage T（4 组等预算重训，`401/409 × R0/Rnew`，各 240 局 = 21,360 步，40 局 Critic 预热 + 200 局 PPO，同种子共享初始权重/优化器/随机状态与 240 个训练复位）**：
  - 4 组全部平稳完训（0 NaN/Inf，均 KL `0.0125–0.0130`，每组 1,440 次 Critic 更新、368–398 次 Actor 更新），锁定第 240 局末权重：
    - `R0/401`: `22ef3851568f45da0f78c856f48d5dab0f90d653d2165d2023eae5044354bccb`
    - `Rnew/401`: `9b0dc1b4322bec69f1525c1a5588732686b7d77f81dff41cbd5973b04143780e`
    - `R0/409`: `43198ed72d6cf884192ec08203eb0cc3d8e865027623996b835c24ddeac14066`
    - `Rnew/409`: `a4574fb3c75ff355dea13d63e948c8a962420e8f24e456989c8dec702fe96d6e`
- **Stage E（32 个留出布局 `holdout.csv` SHA-256 `b04ea7f4...` × 13 组 = 416 局，`paired04.py main` 退出码 `0`）**：

| 固定组（每布局只跑一次，不重复计分） | 严格成功 (`/32`) | 碰撞 | `≥120 mm` | 分工况 `N/S/Y/SY` (`/8`) | 相对 `off` 净变化 |
|---|---:|---:|---:|---|---:|
| **`U1/off`** | **18 (56.25%)** | 9 | 26 | `8 / 7 / 2 / 1` | 基线 |
| `U1/R1`（旧残差） | 6 (18.75%) | 20 | 22 | `2 / 4 / 0 / 0` | **−37.50 pp** (`W=0, D=12`, col `+11`) |
| `U1/slide`（24–77 步旧残差） | 14 (43.75%) | 11 | 22 | `8 / 4 / 1 / 1` | **−12.50 pp** (`W=0, D=4`, col `+2`) |
| **`U0/off`** | **18 (56.25%)** | 6 | 24 | `8 / 4 / 5 / 1` | 基线 |
| `U0/R1`（旧残差） | 14 (43.75%) | 8 | 20 | `7 / 2 / 4 / 1` | **−12.50 pp** (`W=1, D=5`, col `+2`) |

| 训练种子 | `U1/R0` | `U1/Rnew` | **`U1: Rnew − R0`** | `U1: Rnew − off` | `U1: Rnew − slide` | `U0/R0` | `U0/Rnew` | `U0: Rnew − R0` | `U0: Rnew − off` | 跨上游交互 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **401** | `10/32` (3 col) | `17/32` (4 col) | **`+21.875 pp`** (`8/1`) | `−3.125 pp` (`3/4`, col `−5`) | **`+9.375 pp`** (`5/2`, col `−7`) | `17/32` (10 col) | `15/32` (13 col) | `−6.250 pp` (`2/4`, col `+3`) | `−9.375 pp` (`3/6`, col `+7`) | **`+28.125 pp`** |
| **409** | `16/32` (9 col) | `14/32` (11 col) | **`−6.250 pp`** (`1/3`) | `−12.500 pp` (`0/4`, col `+2`) | `0.000 pp` (`1/1`, col `0`) | `12/32` (8 col) | `14/32` (8 col) | `+6.250 pp` (`5/3`, col `0`) | `−12.500 pp` (`0/4`, col `+2`) | **`−12.500 pp`** |

- **逐项判据核对（`PROTOCOL.md` §E）**：
  1. **是否超过旧 `R1`**：**是**，两粒种子均将 `U1` 严格成功从 `6/32` 提到 `17/32` 和 `14/32`（常规布局均从 `2/8` 恢复到 `8/8`），明确减轻了负迁移。
  2. **是否超过等预算 `R0`**：**种子间不一致**——`401` 显著胜出（`+21.875 pp`），但 `409` 落败（`−6.250 pp`），且跨上游交互由 `+28.125 pp` 翻号至 `−12.500 pp`（因 240 局纯本体 `v1` PPO 的两粒种子在干净名义物理上收敛到相反的全局手腕平移偏置）。
  3. **是否超过 `U1/off`**：**否**，两粒种子均低于 `U1/off`（`−3.125 pp` 与 `−12.500 pp`），尽管 `Rnew/401` 将 `U1` 碰撞次数从 `9` 压低到了 `4`（`−5`）。
  4. **是否胜过 `U1/slide`**：`401` 胜出（`+9.375 pp`，碰撞 `−7`），`409` 打平（`0.000 pp`）。
  5. **换回 `U0` 的迁移代价**：相对 `U0/off`，`Rnew/401` 损失 `−9.375 pp`（碰撞 `+7`），`Rnew/409` 损失 `−12.500 pp`（碰撞 `+2`）。
  6. **部署结论**：不满足“双种子均胜 `R0` 与 `off` 且不增碰撞”的门槛，**当前继续以 `U1/off` 作为运行基线**。

---

## 2. Stage Q 离线同图复核结论（独立于 E，归档回归）

在 E 结束、显存释放后单独运行 `Qwen4-35B-A3B-NVFP4`（固定总览相机 `CamWide` + 仿真投影候选标记 `A B C D`，无推理文本保存）：
- **Q-a（`u04-closed` 同图 5×2 交错复测）**：`door` 5/5 判 `closed`；`weigh` 4/5 判 `closed`、**1/5 判 `open` 并误出 `place_boat`**（P50 `5.45 s`）。说明不是指令决定性翻转，而是该图位于透明门判别边界、`weigh` 措辞收窄边界后受底层低精度/核调度抖动偶发翻转。
- **Q-b（18 张归档未见图单次任务无关状态+角色判断 → 规则推导 36 动作）**：`door_state` **18/18**、`boat_state` **18/18**、`handle/boat/pan` 角色 **18/18**，推导动作 **`36/36`（`open_both 6/6`，0 误放舟，0 弃答，单图 P50 `4.09 s`）**。注：同图共享状态使一致性天然为 100%，不作性能提升声明；线上不得跨帧缓存门状态，也不得仅靠语言模型授权 `place_boat`（必须保留物理/运动学门开度互锁）。

---

## 3. 已完成项、阻塞项与复现命令

- **已完成**：`ACK`、`D`（80 局）、`F`（32 局 + 开发 24 局）、`T`（8 局预跑 + 4×240 局重训）、`E`（416 局留出交叉）、`Q`（10 局重复 + 18 图任务无关回归），全部官方核验脚本退出码均为 `0`，无阻塞项。
- **本轮按任务单明确未做**：未改相机/`L_under`/`Base_under`/奖励追分、未训练事件预测器或加触觉、未做放舟串联或真机操作。

```bash
# 官方核验命令（仓库根目录）
P=exchange/to-ubuntu/004-residual
A=exchange/from-ubuntu/003-under-wrist/R-transfer/under-proto01__base-3facdb7d__u1-94679413
O=exchange/from-ubuntu/004-residual
(cd "$P" && sha256sum -c SHA256SUMS)
$HOME/miniconda3/envs/rpent/bin/python -B "$P/test_004.py" -v
$HOME/miniconda3/envs/rpent/bin/python -B "$P/paired04.py" prior "$A/plan.csv" "$A/rollouts.csv"
$HOME/miniconda3/envs/rpent/bin/python -B "$P/paired04.py" diag "$A/plan.csv" "$O/D/rollouts.csv"
$HOME/miniconda3/envs/rpent/bin/python -B "$P/paired04.py" replay "$A/plan.csv" "$O/F/rollouts.csv"
$HOME/miniconda3/envs/rpent/bin/python -B "$P/paired04.py" main "$P/holdout.csv" "$O/E/rollouts.csv"

# 实验机各阶段脚本入口（均只读旧工程）
$HOME/miniconda3/envs/labsim/bin/python -u $SCRATCH/bce224_route_b/run04_residual/stage_d/run_stage_d.py
$HOME/miniconda3/envs/labsim/bin/python -u $SCRATCH/bce224_route_b/run04_residual/stage_f/run_stage_f.py
$HOME/miniconda3/envs/rpent/bin/python -u $SCRATCH/bce224_route_b/run04_residual/stage_t/train_r04_ppo.py --upstream U0|U1 --seed 401|409
$HOME/miniconda3/envs/labsim/bin/python -u $SCRATCH/bce224_route_b/run04_residual/stage_e/run_stage_e.py
$HOME/miniconda3/envs/rpent/bin/python -u $SCRATCH/bce224_route_b/run04_residual/stage_q/run_stage_q_offline.py
```

---

## 4. 下一步建议

1. **当前运行基线**：保持 `U1/off`（`L_under + Base_under`，`18/32 = 56.25%`），不启用任何现有残差权重。
2. **若继续攻克 `U1` 残差**：004 已证实两个核心瓶颈——（a）自由空间/接近段（`t=0..23`）任何非零静态残差都会被 `L_under` 与 `Base_under` 闭环放大；（b）仅吃 `16×39` 本体的 `v1` 在 240 局干净名义物理上易学出种子相关的全局偏置，且对大偏航（`yaw/shift_yaw` 仅 `3/16`）缺少方向观测。下一轮应先将上游 `L_under` 做成**平移/偏航等变**（压低 `yaw` 接触前碰撞），再测试**带接近段零门控 + `a_base` / 视觉特征（v2/v3）或更高预算/多随机种子**的接触期残差。
3. **语义调度解耦**：Stage Q 证明“任务无关单次视觉状态+角色提取 → 确定性规则派生动作”比任务条件直出更稳且更快，后续接入闭环时应保持该解耦结构并强制叠加门开度物理互锁。
