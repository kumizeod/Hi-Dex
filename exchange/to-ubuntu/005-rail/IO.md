# 005 接入与回传格式

[任务](README.md) · [细则](PROTOCOL.md)

## 仿真适配

实验机现有运行器的副本负责生成观测、调用 U1、应用原时序和限幅、运行 Dex-S0 和记录物理事件。`rail05` 只处理毫米坐标。把本任务目录添加到实验脚本的模块搜索路径，下面为接入示意，变量由本机适配。

```python
import rail05
# 在训练示教上离线做一次，world_xyz_mm 形状 [N,89,3]
profile = rail05.fit_normal(world_xyz_mm, closed_handle_mm, signed_axis)
# 只有 reset 代码在 Y 的 hm/hp 条件下执行这一行
extra_translation_mm = rail05.pivot_shift(handle_at_zero_mm - pivot_at_zero_mm, yaw_deg)
# 在 H 中按 arm 分离几何输入，未启用时保持参考原样
geom = None
if arm == "oracle":
    geom = truth_handle_mm, truth_axis
elif arm in ("rgbd", "nominal") and detection_valid:
    geom = detected_handle_mm, detected_axis if arm == "rgbd" else nominal_axis
# 只取有效的未来目标，输入坐标是浮点数组 [K,3]，目标步是整数 [K]
if geom is not None and 24 <= tick <= 77:
    xyz_new = rail05.project(xyz_valid_mm, absolute_ticks, tick, geom, profile)
    # 按原接口编码回相对位姿，仅替换对应位置，保留原有姿态、掩码和安全限幅
```

不得让臂名、测试 ID、真值偏航或复位参数进入 U1 或 Base。时间窗是冻结脚本已知时间。原组和 fallback 完全走旧路径。H 的真值几何组与其他组分目录保存配置。额外相机读取不能让物理多走一步。

## 逐局表

```text
stage,pair_id,anchor,range,nom_x_mm,nom_y_mm,pivot,yaw_deg,seed,arm,rep,q0_id,noise_id,reset_id,track,source,max_mm,final_mm,clean,collision,first_grip,first_bad,first_bad_pair
```

- 前九列来自 [pairs.csv](pairs.csv)。`nom_x_mm/nom_y_mm` 是零角名义平移，补偿后实际位置另列。`q0_id` 表示复位目标手姿，`noise_id` 表示固定随机流。二者在同一 anchor 内锁定。`reset_id` 为每个 pair_id 唯一的复位配方编号，各策略和重跑一致。物理稳定后的实测指纹另存，不能用配方 ID 代替。
- Y 用 arm=off、rep=1/2。H 用 arm=off/nominal/rgbd/oracle、rep=1。source 依次为 none、rgbd、rgbd、oracle。拒识时 nominal 与 rgbd 都写 fallback。track 统一填 `under-proto01__base-3facdb7d__u1-94679413`，校正模块的版本另列。
- max_mm、final_mm 为未舍入最大和末态开度。clean、collision 用 0/1。first_grip、first_bad 为从零起算的真实控制步，无事件用 none。first_bad_pair 写碰撞 link 与对象对，无碰撞写 none。若有未完成行，原始数据单列并说明原因，不能补造。
- events.csv 另含相机与策略版本、执行顺序、物理初始状态差、真实平移与把手位置、估计几何及来源、首动、丢接触、碰撞对象、最小中指净空、峰值侧力和耗时。trace.csv 按 pair_id、arm、rep、tick 对齐。至少含 20、23、24、30、34、44、54、64、74、77、78、88 步及首事件前后各一步。记录参考对应的物理目标时刻、原始和修正后参考、Base 目标、实测掌位、法向间距、门开度、中指到玻璃碰撞体的净空。完整数据在 Ubuntu 本机保存。

## 核验

```bash
P=exchange/to-ubuntu/005-rail
O=exchange/from-ubuntu/005-rail
python -B "$P/test_005.py" -v
python -B "$P/audit004.py"
# 各阶段完成后执行，退出码为 0 才保留 result.json
python -B "$P/score05.py" Y "$O/Y/rollouts.csv" > "$O/Y/result.json"
python -B "$P/score05.py" H "$O/H/rollouts.csv" > "$O/H/result.json"
```

自测只使用数值例子和内存样表。`audit004.py` 应复现 U1 两侧偏航碰撞 1/8 和 7/8，固定参考在 16 局第 24 步的偏差均缩小。Y、H 分别为 80、192 行。若合法替换整组计划，须用 `--plan` 指向已锁定的新表并交代变更。程序检查记录层面的配对与计分。`net_pp` 为百分点，其余变化是局数。`short_contact` 指无碰撞、曾有效触把手、未达开度。`never_gripped` 独立于碰撞。真实仿真、复位一致性和无真值泄漏需要单独取证。
