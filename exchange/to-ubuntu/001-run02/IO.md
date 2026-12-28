# 适配与复现

需要已有的 Python 3.10+、NumPy、SciPy。自测不读真机数据。仿真场景、机器人坐标标定、run01 的三点解码器、把手与门框定位器和 SGLang 调用需接实验机现有工程。

## 动作头

从 run01 的 `anchors_noqwen.npz` 及对应首帧构建 `frames.npz`，先核实真实键名、时刻和语义。不能改写原文件。禁止 object dtype 和 pickle。以下位姿为基座坐标系下的齐次变换，列向量，平移单位为米。

| 键 | 形状 | 要求 |
|---|---|---|
| episode、group、split、tick | 各 [N] | 示教 ID、布局组、train 或 dev、控制步。保留旧分组，tick 仅作索引 |
| pose | [N,41,4,4] | 第 0 项当前实测掌位姿，其余为未来 40 个参考，仅作标签。同一时间基准，不能跨到放舟 |
| state、local | [N,Ds]、[N,Dv] | run01 的可部署本体与轻量 RGB-D 特征。去掉未来、脚本真值和环境真值，记录修改 |
| fixture | [N,4,4] | 同一局所有行复制同一初始固定参照。无效时允许单位矩阵占位 |
| valid | [N] | 0 或 1，全局按回合一致。无效回合保留 |
| source | 标量字符串 | np.array("rgbd")。仿真真值诊断用 np.array("oracle") 并单独存档 |

**几何提取。** 使用不透明把手的稳定特征和与滑轨平行的刚性边。可先用训练区模板定位候选，再在对齐深度上剔除无效值和玻璃背景，拟合直线并取两个相隔足够远的点。用已校准内外参反投影后变换至基座。核实深度是光轴深度还是欧氏距离。手眼变换按图像时刻取值。确认机器人基座 +Z 竖直，轨道水平，开门方向有符号。若把手中心被遮挡，必须改用固定可观测参考点并在所有样本统一，记录偏差。人工标点、仿真分割或场景真值不能标作自动 RGB-D 结果。

`make_fixture(handle, rail_start, rail_end, min_span_m)` 接受上述三个基座系三维点和在开发集锁定的最小有效跨度。X 轴从 start 指向 end，沿开门方向，Z 轴向上，Y 轴为 Z 叉乘 X。Y 的正负和玻璃外法向关系需核实。检测器负责检查方向歧义、定位置信度和深度有效性，错误时整局传 None。记录初始参照的可见率、中心误差、轴向角误差及翻转次数。仅在事后用真值打分。

```bash
python -B test_tools.py -v
python -B frame_head.py frames.npz --out fit01
# 可选的独立诊断
python -B frame_head.py oracle_frames.npz --oracle-diagnostic --out diagnostic01
```

`metrics.json` 按示教先求平均，再跨示教统计第 10、20、40 步的均值及 P90。报告包含所有 dev 局和有效样本覆盖率。默认 alpha=1.0，固定比较 L/G/F。Full 是用所有训练行的 Light。F 与 G 的输入、样本、正则化与相对旋转监督相同。F 的未来位置标签为 `R_F.T @ (p_future - p_F)`。几何输入为 `inv(T_palm_now) @ T_F` 的平移和旋转。在线每次刷新重新计算当前手掌相对固定参照的位置。

```python
import numpy as np
from frame_head import predict

with np.load("fit01/weights.npz", allow_pickle=False) as z:
    weights = {k: z[k] for k in z.files}
assert weights["source"].item() == "rgbd"
# state、local、T_now 来自当前观测，T_F 只在开局估计一次，失败时传 None
waypoints = predict(weights, "F", state, local, T_now, T_F)
```

输出形状 [3,6]，顺序为 0.5、1、2 s。每行是当前掌心系的相对位置 xyz（毫米）与相对旋转向量 xyz（弧度）。须适配旧三点解码器、限幅、技能输入与执行器。不能作为关节命令。测试只检查形式，不自动验证观测来源。

## 开门逐局表

```csv
pair_id,regime,method,reset_id,noise_id,ticks,last_tick,valid,max_mm,collision,clean,first_link
```

每个独立布局一个 pair_id，方法名为 Ref、L、G、F。regime 可用 normal、shift、shift_yaw。reset_id 为策略执行前的场景标识，noise_id 标记实际外生噪声表。ticks 为从 0 开始的实际刷新步号，空格分隔。last_tick 为最后执行步。valid 是初始几何有效标记，同一布局四组都填入。max_mm 不四舍五入。collision 与 clean 取 0 或 1。first_link 为首次违规碰撞的连杆和对象，无碰撞可留空。按原工程明确把手合法接触白名单。

```bash
python -B paired.py rollouts.csv > paired.json
```

工具核对配对元数据、四组齐全、学习头共同执行区间的刷新步和严格成功规则。另存计划清单核对是否全跑齐，不能省略整套失败布局。截断原因、实际时延与接触日志单独报告。

## Qwen4 问答

为每个布局制作 closed、open、placed 三张图。保存同一图中可供选择的候选标记，使用随机大写字母，至少在可见的目标间打乱角色与字母的对应。不要把答案或仿真标签印在图上。CSV 为 UTF-8，以下仅为格式示例。

```csv
layout,scene,image,marks,handle,boat,pan,door_visible,weigh_visible
d01,closed,imgs/001.png,A B C D,C,A,B,1,1
d01,open,imgs/002.png,A B C D,A,D,C,1,1
d01,placed,imgs/003.png,A B C D,B,C,D,1,1
```

marks 用空格分隔。不可见角色可留空。两个 visible 列表示该图是否足以回答对应问题，必须在模型作答前独立标注，0 表示正确响应为 need_view。先说明何种证据算门已开或舟已放好。若图像存在歧义则归为不可判定。

```bash
python -B semantic.py build views.csv --out questions
# 复用 run01 的本地请求代码，按 queries.jsonl 每行单独发送图像像素和 prompt
python -B semantic.py score questions/gold.jsonl answers.jsonl > semantic_scores.json
```

`queries.jsonl` 含 id、image、prompt。只把图片像素和 prompt 送入模型，不传路径、布局、标注或其他问题的回答。不提供历史对话。`gold.jsonl` 仅供评分。图像处理沿用本地已验证实现。使用固定解码设置和超时，记录请求发出至收到完整答复的墙钟耗时及显存，先分别测冷启动和稳态。

`answers.jsonl` 每条请求一行，id 原样返回，ms 为耗时。raw 保存模型原始文本，不能静默修复。超时或请求失败写空字符串，并在独立日志记录原因。以下为单行格式示例。

```json
{"id":"q0000","raw":"{\"skill\":\"place_boat\",\"target\":\"D\",\"destination\":\"C\"}","ms":410.0}
```

`open_both_exact / open_pairs` 是门已开、舟在外而且两题均可回答时，同图双指令同时全对的比例。`visible_skill` 只认可符合格式的技能，`visible_exact` 要求目标和目的地也正确。结合混淆表和 cases 逐项查误报完成、错误目标及无效响应。规则基线复用相同评分脚本。离线答题正确率不能代替实际操作成功率。
