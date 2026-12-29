# 006 接入与回传

[任务](README.md) · [步骤与判据](PROTOCOL.md)

## P 同状态离线前向

本机在 005 运行器副本上导出快照。`raw_xyz`、`palm` 都是世界坐标毫米，分别为有效连续的 [T,3] 和 [3]。T 至少覆盖当前执行前缀。先确认控制游标与第一个执行点对应，再调用。示例中的前向与转换函数需要对接本机实现。

```python
import axis06, probe06

# P 复用 005 的估计器和校正方法，只有此处需要 005 的位置曲线
intended = dict(raw=raw_xyz, duplicate=raw_xyz.copy(), rgbd05=projected_xyz_005)
if r in axis06.PUSH:
    intended.update(axis06.probes(raw_xyz, palm, r))
# 保持 x0 的手指噪声逐位一致，每次从同一缓存副本开始
flow = {name: run_frozen_and_decode_all_9_states(snapshot, xyz)
        for name, xyz in intended.items()}
rows = probe06.measure(r, intended, flow)
```

`flow[name]` 为 [9,T,3]，每一步在同一物理坐标中逆变换。首行为真正送入速度场的状态，最后一行为末步生成结果，另存下游裁剪与执行游标。不能用预期输入冒充真实 x0。若编码有时间累加，必须先还原位移序列。若存在内部夹限，保留夹限前后的记录。重复推理禁用新增随机性。

`P/gains.csv` 写每个测量字典，追加 pair_id、anchor、yaw_deg、snapshot_id、condition_hash、noise_hash、已发生接触与误碰标志、当前执行前缀长度、拒识标志。缺失值用 none。`P/report.md` 包括坐标与时间语义、每类有效分母、重复噪声、末端与执行器对账、积分步曲线和异常条目。另附少量脱敏接入代码、环境与冻结版本。完整张量留 Ubuntu。

## C 仿真接入

`axis06.apply` 只替换已解码的世界 XYZ。先从物理第 r 步起取有效点，调用后按原格式写回，不改填充。`post` 在一次生成块完整解码后处理一次。执行各步不能再换原点。

```python
# 每布局闭门时估一次，四组共用，失效时 angle=None
angle = axis06.axis_angle(estimated_axis[:2] if detected else None)
# 每次刷新获取全新的掌位和参考，按原算法解码
ref_in = axis06.apply(arm, "pre", ref_raw, measured_palm, r, angle)
# 未变化的组直接走原生成入口，避免无意义的编解码扰动
base = frozen_original_forward_and_decode(ref_in)
cmd = axis06.apply(arm, "post", base, measured_palm, r, angle)
# 再用原限幅、原手指/腕姿命令和 IK 执行
```

`C/rollouts.csv` 逐局 192 行，字段按 `score06.HEAD`，数值特别是 max_mm 保留原精度。

```text
stage,pair_id,anchor,range,nom_x_mm,nom_y_mm,pivot,yaw_deg,seed,arm,rep,q0_id,noise_id,reset_id,track,source,max_mm,final_mm,clean,collision,first_grip,first_bad,first_bad_pair,axis_deg,applied_deg,non_finite_count
```

- 前 9 列取 [pairs.csv](pairs.csv)。arm 为 off/pre/post/reverse，rep=1，track 同 005。每起点固定 q0_id 和 noise_id。每个 pair_id 的 reset_id 唯一，四组相同，实际稳定后的指纹另记。
- source 是共用测量来源，四组包括 off 均填 rgbd 或 fallback。axis_deg 为闭门估计的角度，拒识填 none。applied_deg 为推进时的有符号注入角，off 与拒识为 0，pre/post 为原估计值，reverse 取反。
- clean、collision 填 0/1。first_grip、first_bad 为零起算的真实控制步，first_bad_pair 为 link 和碰撞体，无事件填 none。非有限数值须报告。
- `C/trace.csv` 含 192×89 行，每组完整 0…88 步。必需列为 `pair_id,anchor,yaw_deg,arm,rep,tick,replan_tick` 及下列六组三维转录值，每组按 `_x_mm,_y_mm,_z_mm` 展开，建议保留 6 位小数。可另附压缩全量记录。

| 前缀 | 位置的物理含义 |
|---|---|
| origin | 本段刷新时的实测掌位，段内保持。计分器依此复核旋转中心 |
| ref_raw | U1 未处理的世界目标 |
| ref_in | 经过 pre 接口的目标，编码前 |
| base | 冻结生成器解码的目标，后置干预前 |
| cmd | 经过 post 接口的目标，原系统限幅前 |
| palm | 按 005 相同取样时刻测得的掌位 |

另存 ref_target_tick、实际限幅后目标、开度、滑轨坐标、侧力、把手接触、中指对侧门板净空及碰撞事件。`C/events.csv` 继承 [005 接口](../005-rail/IO.md) 的复位、执行顺序、真实状态、接触事件、性能与相机信息，添加每刷新干预量及首分叉步。原始输入、真值和分组配置隔离。不得在回传中包含本机私有路径或访问凭据。

```bash
P=exchange/to-ubuntu/006-direction
O=exchange/from-ubuntu/006-direction
python -B "$P/score06.py" "$O/C" > "$O/C/result.json"
```

退出码 0 后核对 `C/result.json`、主文表格与逐局原始行。`score06.py` 检查计划、配对、时序和几何变换，无法仅凭 CSV 证明实际模型加载、真值隔离或复位质量，须另附配置与接入证据。回传 `C/report.md`、总 `report.md`，精选同起点正负角、四组同步轨迹图和短视频可选。若做视频，使用另一次演示并标明重放差异。交接只走指定分支和回传区。
