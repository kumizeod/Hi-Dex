# 004 记录与核验

从分支根目录运行。只需 Python 3.10+ 标准库。请在本机独立目录保留完整的仿真器脚本、运行日志、模型和逐帧数据。回传压缩后的关键表、可公开的改动片段和复现命令，隐藏主机绝对路径。

## 接入现有脚本

```python
# 将 004 任务目录加入实验脚本的模块搜索路径后
from paired04 import HEAD, enabled
# 仅说明接入位置。照旧维护本体历史，在拼接目标位姿和 IK 之前调用
u_used = u_raw if enabled(residual, tick) else u_raw * 0
# active_ticks 累计 enabled 为真的步数，包括允许修正而输出恰为零的步
```

检测非有限动作并记录异常。off 直接给等形零向量，无需加载网络。所有组使用真实执行命令更新下一帧的 PD 代理。诊断模式中未应用的旧 R1 可以旁路计算供日志使用。

## 每个批次单独一张 rollouts.csv

```text
pair_id,block,regime,upstream,residual,camera_id,base_id,track,planner_id,residual_id,reset_id,noise_id,env_id,max_mm,collision,clean,first_grip,first_bad,train_seed,seed,bal_off_x_mm,bal_off_y_mm,bal_yaw_deg,final_mm,first_bad_pair,active_ticks
```

- 前 18 列与 003 相同，ID 逐字沿用 `u0_r1_config.json`。每个 pair_id 唯一对应一份 reset_id 和 noise_id，各策略完全相同。不同布局不能复用这两项。seed 为场景种子，位姿列为设计时的布局值。另存实际复位校验和及随机流索引。
- D 用 `U1 × {off,R1,early,late,slide}`，F 用 `U1 × {off,R1}`。F 保留来源 planner_id，用独立文件夹和 `reference_source=off_world_replay` 元数据区分。D、F 必须使用 003 原 plan.csv 和同目录 events.csv 中的布局和种子。
- E 两上游均含 off、R1、R0、Rnew，仅 U1 加 slide。R0 和 Rnew 各有 train_seed 401、409 两个版本，residual_id 填相应权重文件的完整小写 SHA-256。其余组的 train_seed 一律写 `-`，off 的 residual_id 为 `off`，全开和所有分时旧 R1 组都填原 R1 标识。
- collision、clean 为 0 或 1，开度用未舍入 mm。first_grip 和 first_bad 为真实零起步号，无事件用 `none`。first_bad_pair 无违规填 `none`，有违规填 link 与碰撞体对。active_ticks 是实际允许施加残差的控制步数。异常中止保留原始记录，单列未完成原因，不能补造缺失步数或把未完成样本当成功。
- D/F/E 另存 events.csv 或在 rollouts 中追加 003 同义字段。至少含 first_motion、grip_lost_tick、碰撞体、最小净空、侧向力、残差幅度、末态开度、耗时。D/F 另回传 trace.csv，按 pair_id、residual、tick 对齐，覆盖全 16 个布局。保留第 0、10、12、19–25、34、44、54、64、74、78、82、88 步和各首事件前后各 1 步。至少含实测掌位置、刷新标记、同一目标时刻的世界系粗参考、Base 目标、实际施加的平移旋转和手指修正、IK 后跟踪误差、把手与玻璃事件。非刷新步保留对应参考来源步。

## 命令

```bash
P=exchange/to-ubuntu/004-residual
A=exchange/from-ubuntu/003-under-wrist/R-transfer/under-proto01__base-3facdb7d__u1-94679413
O=exchange/from-ubuntu/004-residual
python -B "$P/test_004.py" -v
python -B "$P/paired04.py" prior "$A/plan.csv" "$A/rollouts.csv"
# 各阶段完成后分别执行对应行。仅在退出码为 0 时保留结果文件
python -B "$P/paired04.py" diag "$A/plan.csv" "$O/D/rollouts.csv" > "$O/D/result.json"
python -B "$P/paired04.py" replay "$A/plan.csv" "$O/F/rollouts.csv" > "$O/F/result.json"
python -B "$P/paired04.py" main "$P/holdout.csv" "$O/E/rollouts.csv" > "$O/E/result.json"
```

prior 应返回 U1 旧残差 W=0、D=6、净变化 −37.5 个百分点。diag、replay、main 分别要求 80、32、416 行。`contrasts` 中 B minus A 表示由 A 切到 B。`event_pairs` 记录事件类型转移。`rescue_rate` 和 `loss_rate` 用 0–1，分母为零时为 null。`net_pp` 用百分点，`net_count_by_block` 用局数。

核验器检查版本标签、配对、权重标识、布局、步数和指标口径。它无法证明模型实际加载正确、掩码时刻正确、仿真状态可复现、F 参考等价或两组 PPO 公平。这些请在报告中用日志与单独检查说明。
