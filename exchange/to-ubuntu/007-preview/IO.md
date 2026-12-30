# 007 运行器对接与审计

[入口](README.md) · [预先约定](PROTOCOL.md) · [G 与 R](TRANSFER.md) · [006 原接口](../006-direction/IO.md)

## D 先锁住坐标与手部模型

- 复制 Ubuntu 本地 006 X 运行器，关闭 `set_command`，只保留自然 U1。`under-proto01__base-3facdb7d__u1-94679413`，`q_preobs=None`，原 8 步流、单 worker、batch=1。复用 005 M 的 `under_proto01_opaque_rail_handle_v1` 注册把手 h 与有符号滑轨方向。记录相机、Base、U1 的完整指纹，核对 [006 ACK](../../from-ubuntu/006-direction/ACK.md)。绝不改原工程。
- 坐标统一为世界系毫米和弧度。`p_replan_m = FK(q_cmd[:7])` 用来还原已解码动作。`origin = FK(q_meas[:7])` 是执行前掌位。绝对腕姿沿用原解码器，查清左乘、掌位参考点及相对帧。确认手部根连杆与该掌位的固定外参。先在 D 验证第 0、6、9 槽实际送给原 IK 的对应时间、姿态和归一化。检查第 24 步前读数等于第 23 步后读数。
- 直接读右手 collision 网格，保留手掌、所有手指，包括 `right_middle_distal_link` 与 `right_middle_touch_link`。默认 [fk07.py](fk07.py) 每连杆最多取 32 个极值和最远点，点半径为 0。允许接近把手的标记只给食指、中指 distal 与 touch 的表面点。若运行器合并固定连杆，记录网格在合并后的固定变换。检查 STL 的单位、缩放、mimic 与装配。不要把主动关节的遍历顺序当成 q6 顺序。显式按原控制器名字配六个关节，测量端若可读独立从动角就传入，否则和计划端一样用 mimic 并报告误差。代码支持带 fixed / revolute / continuous 的 URDF 子树；非 STL 或非标准手型可以接原工程等价 FK，冻结相同代理采样方案。
- 以 h 为原点，列向量为 `[t,n,z]` 的局部坐标。把手、右滑板玻璃、前玻璃和可能扫到的门框均从离线静态 CAD 计算与 h 的相对位置和尺寸，冻结 `cad.json`，禁止在线读取碰撞场景绝对位姿。每个局部盒为 `[cx,cy,cz,hx,hy,hz]`，后三项为正半长，斜面可分解成多个预先固定的盒。禁碰盒至少覆盖右玻璃与前玻璃。目标盒取把手可推面的包围区域，沿 −t 向接近侧外扩 12 mm，沿 n 和 z 不扩大，避免把宽泛的空间都当作可接触。具体尺寸与坐标画在一次开发图上。遮挡与未建模框架保留为风险。控制器在接近窗口用闭门几何，其余时刻沿用 006。**计分始终按真实仿真接触对，不能按代理距离评分。**
- N 的典型位移只从 005-M 的 48 个训练 ID 获得。用原来分段重采样对齐到手图和掌姿，旋转用正确插值，逐帧 FK 取相同点序列，再用每条示教自己的静态 RGB-D 几何转成局部点坐标。`geometry07.template` 输入 `[48,11,K,3]`，沿时间为第 23 步后至第 33 步后，K 为点数。输出 `[10,K,3]`，每个点相对第 23 步的典型位移。N 为实测当前手形加此固定模板，无本次计划信息。若示教只有目标关节，统一使用原训练关节目标 FK 生成模板并标注，禁止混用测试帧。没有可用训练手形时先走文末阻塞分支。
- D 验证至少三种手形、非单位腕姿、零角和正负偏航。量化 FK 对仿真同姿态连杆几何、估计盒对实际表面的配准误差，另量化预览对下一段实测轨迹的跟踪误差，报告中位、p95 与最大值。真实几何只在离线核验进程读取。区分同姿态实现错误、伺服滞后和表面采样误差。对几何覆盖盲点再用开发区全顶点检查。若同姿态腕部转换误差超过 0.05 mm，先查基座和尺度。若代理误差已接近 1 mm，保留原参数并明确辨识限制。A/A 复跑记录漂移量、开度差和标签翻转。先锁定 `D/lock.json`、`D/cad.json`、`D/kinematics.md` 与 `D/report.md`，包括样本顺序、模板、配置及适配器摘要。D 可以修接口，不按成功率调整修正量或门槛。

## 接入位置

下面函数可直接放在本地薄适配层。`xyz` 是原始 Base 完整有效块 `[min(40,89−r),3]`，不含填充。`now_world` 是执行第 24 步前的 K 个点。`plan_world` 为该次 Base 输出中前 10 步的 FK 点，按腕部目标位姿和原映射解码、按原限位处理后的手指角计算。使用 **未施加 007 修正** 的动作，保留原始目标和下游裁剪日志。不要用未来关节实测值。只要能读原版解码后的腕姿，手部点无需再次求机械臂 IK。最终执行仍走原 IK 与限位。

```python
import numpy as np
import geometry07 as g
import preview07 as p

def adapt(arm, r, xyz, measured_palm, geom, now_world, plan_world,
          nominal_delta, pad, forbidden, target):
    tables = None
    if r == p.START and geom is not None:
        h, R = p.axes(geom)
        now = g.local(now_world[None], h, R)[0]
        plan = g.local(plan_world, h, R)
        tables = g.hypotheses(now, nominal_delta, plan, np.zeros(len(now)),
                              pad, forbidden, target)
    return p.at_refresh(arm, r, xyz, measured_palm, geom, tables)

# 一局一次，只有 r=24 的记录需要扩充后写进 snapshots.jsonl
# geom = p.cross06.geometry(closed_handle_mm, signed_axis[:2], detected)
# cmd_xyz, rec = adapt(...)
# 仅把 cmd_xyz 写回有效槽，R 和手指保持原值，再送原系统 IK
```

`geometry07.hypotheses` 并行输出当前模板和计划两张候选表。每张为 25 × 2，行按 `GRID` 升序、列为 `[c,g]`。每个策略只能读自己指定的量决定修正。其余量只作影子对照，特别是 A 不被干预。可将额外表从决策前已经封存的张量离线补算。量耗时请区分必要单路计算、双路影子、传感器、Base、限幅和 IK。记录整个回路的 wall time p50 / p95 与超 50 ms 的比例，仿真暂停等候期间不能声称达到真机实时性。不要在推理中使用 `step`、查询未来状态或绕过限速。

## 回传 M 与 G

每阶段独立目录。CSV 头可从 `audit07.EVENTS` 和 `audit07.TRACE` 导入，允许增加列。保留至少 6 位小数和未舍入峰值，缺失事件用小写 `none`。时间按 0…88 实际执行控制步。

1. `events.csv` 每局一行。计划字段按 `pairs.csv`，job 用 `order.csv` 全局编号，rep=1。`track` 固定为 `preview07.TRACK`，`camera_id=under-proto01`。同起点共享 q0_id、noise_id；同布局共享 reset_id、image_id 和 t=0 视觉几何，跨布局复位 ID 唯一。`source=rgbd` 写轴角度和 h，`fallback` 填这四个字段为 `none`。`first_grip` 为首次有效接触，`first_bad`、`first_bad_pair` 为首次误碰和具体连杆对。`never_gripped` 全程无有效把手接触。`max_mm/final_mm/peak_lat_force_N` 与逐步记录同源，峰值包括所有物理子步。`clean` 依据完整精度判定。另加 006 实测复位指纹、实际顺序、拒识原因、力峰值步、接触持续时间、手指净空与夹限信息。二元字段写 0 / 1。
2. `trace.csv` 每局 89 行。`origin` 为本段刷新前实测掌位，段内不变。`base` 是原始目标，`cmd` 是执行修正后的目标，均为限幅前世界毫米。`palm` 是执行当步后实测掌位。`bad/grip` 为该步真实事件，`open_mm` 为当步开度（沿用 006 取样、与峰值和末步一致），`abs_lat_N` 为该步最大绝对侧力。可追加末端开度、实际发往执行器的目标、各接触对和 q_cmd / q_meas 指纹。日志与控制器隔离。
3. `snapshots.jsonl` 每局一行。用 `at_refresh` 返回的 r=24 字典直接扩充，保留 `delta/errors/tables`。估计拒识时这三者为 0/null/null。正常时两张表都要有，`errors` 对应 `[e_now,e_plan]`。下列附加字段中，`plan_id` 哈希原始 10 槽腕姿和手形，`state_id` 哈希决策前观测，`config_id` 是该阶段冻结算法配置（不含布局与分组），`template_id` 是固定 N 模板的指纹。所有 edit 值由实际比较得出。`control_ms` 记录该组必要决策部分的用时。必须从真实接入处写出这些值，不能按预期填常数。

```text
pair_id, arm, tick=24, slot=6, pre_step=true, preview_source=decoded_r24,
residual=false, state_id, plan_id, config_id, template_id, control_ms,
pose_edit_rad, hand_edit_rad, prior_edit_mm
```

4. `report.md`、`result.json`、脱敏适配代码和至少一个可重放的成功或失败样例。记录预期点、实测点、表面注册与误差。完整块、快照和真实关节序列留本机；回传少量公开数字与腕部局部图。选择发生翻转的最小编号局和一例失败，最好附 A/N/P/O 同步视频或关键帧，在图里明确区分计划与实测。若另录演示，记录它与正式计分局的差异。

```bash
P=exchange/to-ubuntu/007-preview
O=exchange/from-ubuntu/007-preview
python -B "$P/score07.py" M "$O/M" > "$O/M/result.json"
python -B "$P/score07.py" G "$O/G" > "$O/G/result.json"
```

评分器验证计划完整性、时刻、原点、误碰/接触首步、腕部实际干预、候选选择、后段 Band 与配对汇总。它无法凭 CSV 验证真实模型加载、CAD 来源、FK 真实性或因果隔离，必须附实现证据。

## 阻塞处理

D 遇到资产、单位、接口问题时先排查，明确记录哪一步尚未验证。FK 暂缺时先跑同一张表的 A/B/C 共 216 局，保留原快照，`tables=null`，按 `score07.py M 目录 --palm-only` 单独报告，标明尚无 FK 结论。接好后补表与剩余组，原位置和种子不能变，记录执行次序偏差。如手形/配置基础已改变，另立批次，不能拼接。任何阶段有阻塞都先推 `BLOCKERS.md` 与已完成结果，继续独立可做的任务。禁止用仿真真值替代估计器或把合成测试计入成绩。
