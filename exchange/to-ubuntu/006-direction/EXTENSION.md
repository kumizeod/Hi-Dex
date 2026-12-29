# Run 006 v2 增补实验

[唯一启动入口](README.md) · [原 P 与 C](PROTOCOL.md) · [X 几何函数](cross06.py) · [X 计分](scoreX06.py) · [B 语义接口](intent06.py)

## 设计依据

从 005 H 的 off 组中，用当时独立记录的视觉轴、闭门把手和实际掌位复算。t 为开门轴，n = z × t，h 为闭门把手中心。005 M 的 48 条训练示教在第 34–74 步的法向模板中位数约为 −143.3 mm。记 e = n·(掌位−h) + 143.3 mm。正数表示相对模板更靠玻璃，负数表示更靠外。

| 005 原布局，各 16 局 | 第 34 步 e 中位数 | 第 74 步 e 中位数 | 同期中指净空中位数 |
|---|---:|---:|---:|
| 负角 | −5.44 mm | +5.22 mm | 9.87 → 0.07 mm |
| 零角 | −0.69 mm | +0.63 mm | 6.44 → 5.32 mm |
| 正角 | +5.60 mm | −1.63 mm | 2.83 → 9.30 mm |

[复算](check005.py)包括已碰和未接触的局。这组事后观察提示掌心初始偏差与方向漂移可能同时存在。掌位与指尖净空并不等价。X 分开检查“只对齐方向”和“再反馈掌位偏差”。

## P+ 同状态推进量对照

复用 P 在 34、44、54、64 的 96 个快照。每个增加两次独立前向，不增加仿真步。在同一世界坐标、同一掩码下，绕第一个目标点放大或缩小名义 +Y 推进量，不动水平另一轴、Z、姿态、手指噪声。与原 P 的 turn 正负差在 10 步执行前缀上匹配二维 RMS。只匹配前缀，不声称全块同能量。幅度需超过实现中下限，缩放超出 25% 时不注入并记录缺失。

```python
import cross06 as x
extra = x.progress_probes(raw_xyz, r, intended["turn_plus"], intended["turn_minus"])
if extra is not None:
    # 使用同一快照，按 P 的物理单位解码 x0...x8
    plus = run_frozen_and_decode_all_9_states(snapshot, extra["more"])
    minus = run_frozen_and_decode_all_9_states(snapshot, extra["less"])
    metrics = x.progress_gain(extra, plus[8], minus[8], duplicate_rms_10_at_step8)
```

在 `P/progress.csv` 记录每个快照、有效性、x0 往返误差、重复噪声、gain、signed_last_mm。按 P 相同层级配对 turn 与 progress 的末步增益，报分母、分布及符号。响应都弱时，方向纠错的解释需要谨慎。P+ 仅测对推进参考的局部灵敏度，不能证明理解语言中的距离。

## X 交叉测试

**固定两件可独立操控的变量。** [cross.csv](cross.csv) 中 8 个新起点，4 个取 α=+4.5°，4 个取 α=−4.5°。每起点的物理场景和实验台赋予的输入方向分别选 0、α。按字符串读取 cell，保留前导零。仅复位与评估读 yaw_deg，仅试验台的上游输入生成函数读 command_deg。估计器、Base、后置函数均不得读这两列或 cell。

| cell | 实际滑轨 | 上游方向 | 希望观察到的行为 |
|---|---|---|---|
| 00 | 0 | 0 | 保留原有推进能力 |
| 01 | 0 | α | 抑制错误偏航 |
| 10 | α | 0 | 跟上设备变化 |
| 11 | α | α | 保留正确方向，避免重复旋转 |

**执行三组，每格每组 8 局。** 每个 scene 的 2 条指令 × 3 组共享同一闭门实测 RGB-D 快照和估计值。每个 anchor 共用 q0 及按刷新索引预先生成的噪声。保留全部实际复位差。先随机化执行顺序并保存。P 与 C 的原始结论不因 X 的结果而改变。

- `plain` 只用受控粗轨迹与原始 Base。它与 C 的 off 输入不同。
- `axis` 把 Base 生成后的水平位移正交投影到视觉估计的滑轨上，保留沿轨分量。已对齐的位移不会再转一次。
- `band` 在 axis 上加入掌位反馈。每次刷新重测本体关节并经 FK 得到当前掌位。沿 n 把偏差拉回示教模板附近，±1 mm 内不修，每次刷新最多修 2 mm，在 5 步内线性加入。该组用掌心相对位置代理接触区域。它没有直接观测真实接触或指尖净空，也不保证防碰。

```python
import cross06 as x
# 每 scene 缓存同一份闭门估计，不将仿真真值交给控制器
geom = x.geometry(hat_handle_mm, hat_axis_xy, detected)
# 每次刷新，从当前物理步起传入连续、有效的世界系 XYZ 毫米数组
ref_in = x.set_command(ref_raw, r, command_deg)
base = frozen_original_forward_and_decode(ref_in)
cmd = x.constrain(base, measured_palm_mm, r, arm, geom)
# 保留 Base 的 Z、手腕姿态、手指与原有限幅、IK、伺服
```

仅在 34、44、54、64、74 刷新改动。受控参考以本段第一个 U1 目标为锚点，将相对首点的 +Y 有符号进度沿指定轴重排，覆盖方向而非叠加角度。预生成块第 77 步之后保持最后一个平移修正，78 重新规划后不干预。若视觉拒识，X 的三组都保留同一受控输入，后置修正关闭。记录 fallback，不删局。相同方向不意味着相同的绝对轨迹，状态与进度仍由各自闭环决定。

### X 回传与计分

`X/rollouts.csv` 的列为 `scoreX06.HEAD`。先逐字保留 cross.csv 各列，再加以下字段。

```text
arm,rep,q0_id,noise_id,reset_id,track,source,axis_deg,handle_x_mm,handle_y_mm,handle_z_mm,image_id,max_mm,final_mm,clean,collision,first_grip,first_bad,first_bad_pair,min_pane_clr_mm,peak_lat_force_N,non_finite_count
```

rep=1，track 与 P/C 一致。source 为 rgbd 或 fallback。axis_deg 与 handle 是本次共享估计，失效时四项均写 none。image_id 为该 scene 闭门观测哈希，reset_id 为每 scene 唯一配方。其余沿用 [C 定义](IO.md)。`X/trace.csv` 逐局 89 步，包含 arm、pair_id、tick、replan_tick、origin/ref_raw/ref_in/base/cmd/palm 各自的 _x_mm、_y_mm、_z_mm，建议 6 位小数。另存接触、开度、限幅后目标、误碰对象、实际复位和净空供复核。首个动作前核验 C/X 的估计来源和时间对齐。

```bash
P=exchange/to-ubuntu/006-direction
O=exchange/from-ubuntu/006-direction
python -B "$P/scoreX06.py" "$O/X" > "$O/X/result.json"
```

1. 先检查 sent_audit。逐段首尾距离至少 5 mm 的参考，其实际方向应在指定角 1° 内。列缺失、反向与低进度段。若操控未生效，保留数据并回查接口，不作方向因果结论。
2. 主看冲突格 01、10 共 16 局，报告 axis 相对 plain、band 相对 axis 的挽回与损失。核对 00、11 各自的损失。按起点列全表。并列干净成功、有效接触、开度、误碰、早碰、峰值侧力、中指净空、掌位偏差。沿用 C 的全程计分，不删除早碰及拒识。只改善方向或少动造成少碰，都不足以说明任务改善。
3. 对 34→64 步各层水平位移方向 φ，在同一起点计算环境响应 [(φ10−φ00)+(φ11−φ01)]/(2α) 和指令方向响应 [(φ01−φ00)+(φ11−φ10)]/(2α)。前者接近 1 且后者接近 0 表示随环境改变、对错误方向不敏感。四格中任一位移不足 20 mm 则该层角度指标缺失，任务分母不变。band 主动横移可能改变方向指标，应配合位移与接触结果解释。
4. 相同 scene 若第 34 步前已有分叉要逐局标明。配对统计以 8 个起点为单位，报告两种偏航符号。只做探索性判断，禁止按成绩改参数或补挑起点。

## B 自然语言到仿真动作

单卡串行。结束 Isaac 进程释放资源后，复用 004 已有本地 Qwen 与推理环境。按 [intent06.py](intent06.py) 的 PROMPT 与 CASES 运行 12 条独立单轮文本。仅给模型 PROMPT 和原句，不提供标签、ID、其他例题、图片、真值或修复提示。关闭思考，温度 0，固定版本与模板，不重试挑答案。保存原始输出、延迟、显存。用 `evaluate({id:raw_text})` 解析，记录正确、无效、错误放行。此处只测语言意图选择。几何由下置腕部观测获得。

保存每次原始回答后释放模型，再启动仿真。按 [bridge.csv](bridge.csv) 的 4 个闭门布局，每个绑定一条开门和一条不应执行的指令。对后者仅在不连接执行器的模式下记录放行与拒绝。对前者用 `intent06.dispatch(raw, geom is not None)`，无有效指令或无几何就不动，按失败计入 4 次分母，不能人工补 JSON。每次有效放行在同一复位与噪声下跑两遍，使用自然 U1 参考，**不调用 set_command**，分别接 `plain` 和 `band`。由结构化结果选择右把手与 open_shield，禁用其他技能。120 mm 是固定任务的达标下限，记录开度和全程误碰，不能表述为任意开度的在线停止控制。

回传 `B/raw.jsonl`、`B/decisions.json`、`B/bridge.csv`、接口调用证据和一段成功或失败演示。区分语义失败、几何拒识、未接触、误碰、欠开和成功。给出 4 次请求的总体结果及放行后条件结果。若已有 Qwen 服务不可用，记录具体阻塞，用固定意图单独验证几何与执行接口，标成 scripted 并单列，绝不能计入语言闭环。严禁真机。

## 如何决策

| 观察 | 研究判断和下一步 |
|---|---|
| P 的方向和推进都弱 | 优先查条件是否被忽略。只靠正确方向不能证明选择性保留意图 |
| C 的 post 有效，X 的 axis 维持 11 并改善冲突格 | 先保留简单几何投影作为强基线，复测另一类机构 |
| X 的 band 比 axis 多救回且没有靠漏抓降碰 | 再研究相对接触位置与指尖净空反馈，用独立布局检验 |
| 方向已纠正但开门无改善 | 按早碰、接触断开和撤手碰撞分别定位。优先检查方向改变之前的初始对准 |
| B 经常错误放行或拒识 | 单独改语义接口。B 的失败不改变 X 的低层实验结论 |

这些结果可决定下一项方法研究。当前实现是冻结网络配合外置几何规则，未训练出能理解约束的神经网络。没有跨设备、触觉、真实机器人或开放指令泛化结论。
