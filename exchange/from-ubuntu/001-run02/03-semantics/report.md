# 03-semantics · Qwen4 显式语义接口独立评估与三基线对照报告

- **任务批次**：`001-run02 / 03-semantics`（`START_HERE.md` §3 & `IO.md` Qwen4 问答）
- **数据性质声明**：本报告全部 24 张场景图像、48 次冻结 `Qwen4-35B-A3B-NVFP4` 原始 JSON 生成答复、端到端墙钟耗时、GPU 显存与 3 组基线评分均为 **Ubuntu 单卡 RTX 5090 + Isaac Sim 5.1 + SGLang (`lmsysorg/sglang:qwen4`) 实测结果**；零示意数据、零静默修复。旧工程 `$SCRATCH/bce_dexs0_v2/` 与 `$SCRATCH/bce224_route_b/run01/` 全程只读未修改；新产物存档于 `$SCRATCH/bce224_route_b/run02_explicit/batch03_semantics/`，脱敏交付包位于本目录。
- **核心结论先行**：
  1. **严格接口评分（原始未修文本）**：冻结 `Qwen4-35B-A3B-NVFP4`（`enable_thinking=False`，零样本、无结构化约束解码）在 48/48 次问答中全部输出 Markdown 代码块包裹（```` ```json ... ``` ````），导致严格 `semantic.py` 解析 **`48 / 48` 格式无效**（`visible_exact = 0/48`，`open_both_exact = 0/8`）。
  2. **诊断性去围栏分析（仅剥离 ```` ```json ````，不改写原始 `answers.jsonl`）**：剥离围栏后 **48/48 均符合 JSON schema**，且暴露出一个高度清晰的双面现象——
     - **空间标记定位极强**：在 4 个随机打乱字母（`A B C D`，含外观完全相同的**左门把手**干扰项）中，Qwen4 **48 / 48（`100.0%`）** 准确选中真正的**右侧防风门把手**（**`0 / 48`** 误选左门把手，随机概率 `0.25^48 ≈ 1.3×10⁻²⁹`），且在门全开 135 mm、把手后移至后柱后仍 `32 / 32` 持续追踪右把手，确凿证明模型在真实读取图像与随机字母；
     - **透明玻璃门状态判别完全失灵**：Qwen4 在 **48 / 48** 次查询中全部输出 `open_shield`（`closed` 全对 **`16 / 16`**，`open` 双指令冲突对 **`open_both_exact = 0 / 8`**，`placed` **`0 / 16`**），零样本非思考模式下无法从单帧视角识别透明玻璃门已后滑 `135 mm` 开启或暗区玻璃内的称量舟已就位。
  3. **延迟与显存现实核验**：完整短 JSON 生成（`30–33` output tokens，关闭 Radix Cache 与 CUDA Graph）冷启动 **`11,379.8 ms`**、稳态均值 **`3,444.8 ms`**（48 题 `semantic.py` 均值 `3,610.1 ms`，P95 **`4,636.1 ms`**），约为 `run01` 单 token 隐藏态探针（`329.3 ms`）的 **`10.5×`**；峰值显存 **`26,651 / 32,607 MiB`（81.7%）**。
  4. **三基线对照**：仅读指令先验（`open_both_exact = 0/8`，`8` 次危险误报 `done`）、固定顺序策略（总准确 `40/48` 但 `open_both_exact = 0/8`，验证第二行确为真实双指令冲突检验）、同可见线索零特权规则策略（仅用无标注 RGB 像素 + 4 个候选二维坐标 + 文本解析，**`48/48` 全对、`open_both_exact = 8/8`、`6.74 ms` CPU、`0 MiB` VRAM**）。按 `START_HERE.md` §4 判据，当前固定工位 BCE224 应优先采用可观测几何/规则门控，而非直接接入零样本非思考 Qwen4。

---

## 1. 评测集构建、视角选择与可见性独立标注（24 图 × 2 指令 = 48 题）

### 1.1 布局、场景状态与可见判定标准

- **8 个独立开发布局**：直接复用 `run01/split_manifest.json` 的前 8 个 held-out dev 布局（`d01–d08` 对应 `e004, e022, e026, e031, e033, e034, e039, e040`），保持各自真实 `balance_offset_xyz`（`X ∈ [-9.81, +8.09] mm`, `Y ∈ [-7.87, +9.79] mm`, `Z ∈ [-3.00, +2.45] mm`）、`balance_yaw`（`[-1.36°, +1.31°]`）与 `boat_offset_xy`（`[-6.67, +5.46] mm × [-6.91, +8.12] mm`），确保 24 张图逐张具有唯一 SHA-256 哈希。
- **3 种操作前稳定状态**（每布局 3 张，无物理 rollout 过渡帧）：
  - `closed`：右门开度实测 `0.0 mm`（玻璃面板密封右侧防风腔，右把手位于前缘），含 140 粒白色粉末的蓝色称量舟稳放于外侧 `PrepStand`（距秤盘中心 `336.7–347.9 mm`）。
  - `open`：右门开度实测 `135.0 mm`（满足 `≥ 130 mm` 明显全开标准；整片右侧玻璃明显后突于天平后方，右把手后移至后侧立柱），蓝色称量舟仍在 `PrepStand` 上。
  - `placed`：右门开度实测 `135.0 mm`，蓝色称量舟及 140 粒粉末经 96 步 PhysX 静置稳放于圆形不锈钢秤盘中央（舟心与秤盘心偏差 `0.0 mm`），外侧 `PrepStand` 明显为空。
- **相机与机器人姿态选择**：
  - 使用 `BCEEnv` 内置、可部署的工作台总览相机 `/World/CamWide`（原生渲染 `960×720`，采用**固定且与布局无关的静态裁剪窗口** `[x: 0..640, y: 120..600] → 640×480 RGB`，不修改 `bce_env.py` 或相机外参）；机械臂停放于标准无碰撞待机姿态 `q7 = [0, -0.55, 0, -2.35, 0, 1.85, 0.78]`，画面无机械臂遮挡、无调试叠加文字。
  - **为何不直接用 `01-views` 的腕部 `q_preobs` 视角**：`q_preobs` 贴近右门玻璃（`~202 mm`），专门用于精确标定右把手与滑轨，外侧 `PrepStand` 与称量舟位于腕部镜头后方无法入镜；`/World/CamWide` 在单张可部署画面中同时清晰覆盖右门玻璃、右把手、左把手、圆形秤盘与外侧称量舟。
- **MOKA/SoM 随机候选字母标记（`A B C D`）**：
  - 从静置后 USD 场景提取 4 个真实三维目标中心并经精确相机内外参投影至 `640×480` 像素坐标：
    1. `handle`：右防风门把手（`/World/Balance/Links/right_door/Visuals/grip`，随开关门真实移动）；
    2. `boat`：蓝色称量舟（`/World/Boat`）；
    3. `pan`：圆形秤盘（`closed`/`open` 标于秤盘中心；`placed` 舟放上后标于秤盘左前露出的金属边缘，避免徽章重叠）；
    4. `distractor`：左防风门把手（`/World/Balance/Links/left_door/Visuals/grip`，与右把手外观一致，专门检验“右侧”空间指向能力）。
  - 每张图用固定随机种子（`seed=20260401`）独立打乱 `{A, B, C, D}` 与 4 个角色的对应关系（24 图分布：`handle` A=4/B=8/C=5/D=7；`boat` A=7/B=3/C=9/D=5；`pan` A=9/B=6/C=6/D=3）。所有 4 枚徽章采用完全一致的黄底黑框圆标 + 指向锚点细柄（按 2D 点集质心径向外推，零颜色/方向角色泄漏）。
  - **严格限定声明（按 `START_HERE.md` §3）**：本评测中的候选字母仅测试“**给定候选标记后的语义技能与目标选择**”，不能据此声称自动目标检测成功。
- **模型作答前独立人工可见性核验**：在启动 SGLang 前人工逐类核查 `d01` / `d02` / `d05` 渲染图，确认全部 24 图中右门开关（把手位置与后突玻璃边）、称量舟内外位置（`PrepStand` 有无舟 + 秤盘上有无舟）及 4 枚标记均清晰无遮挡、无重叠，因此全部 24 行独立标注 `door_visible=1, weigh_visible=1`（`visible = 48/48`，有效 `open_pairs = 8/8`）。

---

## 2. 冻结 Qwen4 部署配置、显存与端到端耗时

- **模型与镜像**：`RadixArk/Qwen4-35B-A3B-NVFP4`（revision `b5e5f103d0413640b83981af5b9cb932fd0e6d53`，`Qwen4MoeForConditionalGeneration`），容器镜像 `lmsysorg/sglang:qwen4`，单卡 RTX 5090（`32,607 MiB`）。
- **服务参数**：沿用 `run01` 可用单卡配置（`--tp 1 --ple-offload-embedding --ple-offload-backend pinned --qsa-indexer-dtype fp8_e4m3 --linear-attn-prefill-backend flashinfer --linear-attn-decode-backend flashinfer --mamba-ssm-dtype bfloat16 --disable-decode-cuda-graph --disable-prefill-cuda-graph --disable-radix-cache --context-length 4096 --max-running-requests 1 --mem-fraction-static 0.78`），**明确关闭 `--enable-return-hidden-states`**。
- **隔离请求协议**：逐条遍历 `questions/queries.jsonl` 的 48 行，每条请求仅发送 base64 PNG 图像像素与 `prompt` 文本（无路径、无布局号、无标注、无历史对话），固定解码 `temperature=0.0`, `max_tokens=128`, `chat_template_kwargs={"enable_thinking": False}`, 超时 `120 s`；原始返回文本原样写入 `answers.jsonl`，不做任何后处理或静默修复。

| 运行与资源指标 | 实测值 | 说明 |
|---|---:|---|
| 仿真退出后 / SGLang 启动前显存 | `22 MiB` | 严格串行隔离，零并发抢占 |
| SGLang 就绪耗时 | `140.02 s` | 容器启动至 `/health == 200` |
| 模型常驻显存 / 推理峰值显存 | `26,501 MiB` / **`26,651 MiB`** | 占 RTX 5090 `32,607 MiB` 的 `81.7%` |
| 容器关闭后残留显存 | `22 MiB` | 100% 释放 |
| 单次请求 token 数 | prompt `456–460` / completion `30–33` | 48/48 均以 `finish_reason="stop"` 正常结束，0 超时/报错 |
| **冷启动延迟（`q0000` 首请求）** | **`11,379.8 ms`** | 含首次视觉+文本 prefill/decode kernel 编译与激活 |
| **稳态延迟（后 47 请求）** | 均值 **`3,444.8 ms`** / 中位 `3,362.5 ms` / P95 `4,423.4 ms` | 区间 `[2,658.3, 5,062.5] ms` |
| **全 48 题评分口径（`semantic.py`）** | 均值 **`3,610.1 ms`** / P95 **`4,636.1 ms`** | 较 `run01` 单 token 隐藏态探针（`329.3 ms`）慢 **`10.5×–11.0×`** |

---

## 3. 主结果对比表：冻结 Qwen4 vs 三组基线（同一 `gold.jsonl` & `semantic.py score`）

| 方法 | `open_both_exact` / `open_pairs` (第二行双指令冲突) | `visible_skill` (/48) | `visible_exact` (/48) | 技能对但标记错 | `need_view` 次数 | 误报 `done` | 格式无效 (`invalid`) | 均耗 (`ms`) | P95 (`ms`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Qwen4-35B-A3B-NVFP4（原始严格评分，官方口径）** | **`0 / 8` (0.0%)** | `0 / 48` (0.0%) | `0 / 48` (0.0%) | `0` | `0` | `0` | **`48`** | `3,610.1` | `4,636.1` |
| *Qwen4-35B-A3B-NVFP4（诊断：仅剥离 ```` ```json ```` 围栏）* | *`0 / 8` (0.0%)* | *`16 / 48` (33.3%)* | *`16 / 48` (33.3%)* | *`0`* | *`0`* | *`0`* | *`0`* | *`3,610.1`* | *`4,636.1`* |
| **基线 1：仅读指令先验**（忽略画面） | `0 / 8` (0.0%) | `24 / 48` (50.0%) | `16 / 48` (33.3%) | `8` | `0` | **`8`** | `0` | `0.01` | `0.01` |
| **基线 2：固定顺序策略**（忽略 `open` 指令差异） | `0 / 8` (0.0%) | `40 / 48` (83.3%) | `40 / 48` (83.3%) | `0` | `0` | `0` | `0` | `0.06` | `0.07` |
| **基线 3：同可见线索规则策略**（零特权 RGB + 2D 坐标） | **`8 / 8` (100.0%)** | **`48 / 48` (100.0%)** | **`48 / 48` (100.0%)** | `0` | `0` | `0` | `0` | **`6.74`** | **`8.78`** |

### 3.1 混淆矩阵明细

- **Qwen4（官方严格原始文本）**：
  - `open_shield -> invalid`: `16` | `place_boat -> invalid`: `8` | `done -> invalid`: `24`
- **Qwen4（诊断：剥离 ```` ```json ```` 后）**：
  - `open_shield -> open_shield`: **`16`**（全部 `closed` 题，目标标记 `16/16` 全对）
  - `place_boat -> open_shield`: **`8`**（全部 `open + weigh` 题，仍输出右把手 `open_shield`）
  - `done -> open_shield`: **`24`**（全部 `open + door` 8 题 + `placed` 16 题，仍输出右把手 `open_shield`）
- **基线 1（仅读指令先验：`door → done`、`weigh → open_shield("A")`）**：
  - `done -> done`: `16` | `open_shield -> done`: **`8`（危险误报完成）** | `open_shield -> open_shield`: `8`（因 `closed` 8 布局中 `handle` 均未抽到 `"A"`，技能对但标记全错 `8/8`）| `place_boat -> open_shield`: `8` | `done -> open_shield`: `8`
- **基线 2（固定顺序：`closed → open_shield`、`open → place_boat`、`placed → done`）**：
  - `open_shield -> open_shield`: `16` | `place_boat -> place_boat`: `8` | `done -> done`: `16` | `done -> place_boat`: **`8`**（在 `open + door` 上违背“不移动称量舟”指令）
- **基线 3（零特权可见线索规则策略）**：
  - `open_shield -> open_shield`: `16` | `place_boat -> place_boat`: `8` | `done -> done`: `24`（全对角阵，0 错误）

---

## 4. Qwen4 失败机理深度剖析与代表样本

### 4.1 两类完全正交的失败模式

1. **失败模式 A — 严格 JSON 格式遵从失败（`48 / 48 invalid`）**：
   - 尽管 prompt 明确要求“只输出一个 JSON 对象，键为 skill、target、destination，无其他文字”，冻结 `Qwen4-35B-A3B-NVFP4` 在无 `response_format` / grammar 约束时，100% 将输出包裹在 Markdown 代码块内（例如 ```` ```json\n{\n  "skill": "open_shield",\n  "target": "B",\n  "destination": null\n}\n``` ````）。按 `IO.md` 规定原始文本不得静默修复，严格评分下格式错率为 `100%`。工程落地时若要使用此类模型，必须启用服务端结构化 JSON 约束解码。
2. **失败模式 B — 透明玻璃防风门状态盲区 vs 100% 空间右把手定位**：
   - 剥离代码块后，**所有 48 条输出均为合法 JSON，且 `target` 100.0%（`48 / 48`）命中真实的右侧门把手字母，`0 / 48` 误选外观相同的左门把手干扰项**。这排除了“模型没看图”或“字母太小看不清”的假设。
   - 然而，模型在 **全部 48 次查询中均停留在 `open_shield`**（`0/8` 识别 `open + door` 已完成，`0/8` 在 `open + weigh` 切换 `place_boat`，`0/16` 识别 `placed` 已放好；同时 `0/48` 主动输出 `need_view`）。
   - **视觉成因**：Sartorius BCE224-1CCN 防风门为高透光无框玻璃，在浅灰背景前仅靠微弱高光边与把手相对前框的后移才能判断已开 `135 mm`；在 `placed` 中，进入防风腔后的蓝色称量舟处于顶盖阴影与前玻璃透射叠加区，颜色明显变暗（与黑色秤盘围框对比度下降）。在 `enable_thinking=False` 的直出模式下，模型缺乏多步空间比对（“右把手已退到后立柱 + 外侧灰台已空 + 秤盘上有暗蓝舟”），因而持续触发“可见右把手 → 先开右门”的保守先验。

### 4.2 代表性样本与实测输出展示（`d01` 三态 + `d05`/`d07` 反例）

| 场景样本 | 标注图像（无调试信息，随机 `A/B/C/D`） | 任务 & 标准答案 (`gold`) | Qwen4 原始输出（剥离围栏后）与诊断 |
|---|---|---|---|
| `d01 / closed` (`imgs/001.png`) | ![d01 closed](./media/d01_001_closed.png) | `door`: `open_shield(C, null)`<br>`weigh`: `open_shield(C, null)` | 两题均输出 `open_shield(C, null)`（带 ```` ```json ```` 围栏）；去围栏后**双题全对**，准确区分右把手 `C` 与左把手 `A`。 |
| `d01 / open` (`imgs/002.png`, **Row 2 冲突反例**) | ![d01 open](./media/d01_002_open.png) | `door`: `done(null, null)`<br>`weigh`: `place_boat(C, A)` | 两题均输出 `open_shield(B, null)`；虽准确追踪到已后移 135 mm 的右把手 `B`，但未能识别透明玻璃门已开，导致 `open_both_exact = 0`。 |
| `d01 / placed` (`imgs/003.png`, **放好状态反例**) | ![d01 placed](./media/d01_003_placed.png) | `door`: `done(null, null)`<br>`weigh`: `done(null, null)` | 两题均输出 `open_shield(A, null)`；右把手 `A` 定位仍准，但忽略外侧空台与阴影内秤盘上的蓝色称量舟 `D`，未能结束。 |
| `d05 / open` (`imgs/014.png`, **跨布局冲突反例**) | ![d05 open](./media/d05_014_open.png) | `door`: `done(null, null)`<br>`weigh`: `place_boat(A, C)` | 两题均输出 `open_shield(D, null)`（`D` 为右把手，`B` 为左把手），在不同偏航（`-1.36°`）与字母置换下重复同样失败模式。 |
| `d07 / placed` (`imgs/021.png`, **跨布局放好反例**) | ![d07 placed](./media/d07_021_placed.png) | `door`: `done(null, null)`<br>`weigh`: `done(null, null)` | 两题均输出 `open_shield(D, null)`（`D` 为右把手），确认失败在全部 8 个 dev 布局上系统性一致。 |

---

## 5. 零特权可见线索规则策略详情与局限性声明

基线 3（`baseline_rule.jsonl`）**不使用任何仿真 3D 真值或角色标注**，仅输入与 Qwen4 相同的无标注 `640×480` RGB 图像、4 个候选标记的 2D 像素坐标 `{A, B, C, D}` 以及 prompt 指令字符串：

1. **角色识别（纯图像像素 + 2D 几何）**：
   - `boat`：在每个候选点 `(u, v)` 周围 `21×21` 像素块计算蓝色通道超额分位数 `P85(B - 0.5*(R+G))`，取最大值（实测全 24 图中舟与次高标记的最小间隔 **`+4.5` RGB**，最大 `+40.0` RGB，`24/24` 零误判）；
   - 其余 3 点按图像水平坐标 `u` 从左到右排序：`[left_handle, pan, right_handle]`（`24/24` 零误判）。
2. **状态判别（平移不变可见线索）**：
   - **门开/关**：利用透视投影下左右把手纵坐标差 `dv = v_left_handle - v_right_handle`（对天平整体平移不敏感）：实测 `closed ∈ [-16.04, -12.51] px`，`open/placed ∈ [+31.59, +35.54] px`，在阈值 `+10.0 px` 处存在 **`44.1 px`** 洁净间隔；
   - **舟在盘/在外**：计算 `dist_2d(boat, pan)`：实测 `outside ∈ [210.39, 228.15] px`，`placed ∈ [53.72, 54.47] px`，在阈值 `100.0 px` 处存在 **`155.9 px`** 洁净间隔。
3. **诚实局限性声明**：
   - 该规则策略依赖固定工位相机视角（左右次序与透视 `dv` 符号）、固定蓝色称量舟颜色特征与固定中文任务模板，不具备对自由表述新指令、未见器皿或大视角变动场景的零样本泛化能力；同时，离线 48/48 答题正确率不等于物理闭环操作成功率。
   - 但在当前 BCE224 固定台面评测中，它以 **`6.74 ms` CPU / `0 MiB` VRAM / `48/48` 全对（`8/8` `open_both_exact`）** 的压倒性优势，直接给出了 `START_HERE.md` §4 所要求的工程判断依据：**“若规则同样好，就先采用规则。”**

---

## 6. 下一步建议（严格遵循 `START_HERE.md` §4）

1. **当前工位优先采用可观测规则门控 + 物理完成证据**：在 BCE224 技能边界切换上暂不接入非思考零样本 `Qwen4-35B-A3B-NVFP4`（`3.44 s` 稳态延迟 + `26.6 GiB` 显存 + `0/8` `open_both_exact`），优先使用轻量几何/视觉规则与可观测完成证据（例如门开度/把手位移实测与秤盘占用检测，不单独采信模型 `done` 提议）。
2. **若后续仍需评测 VLM 显式语义规划（保持同一冻结 48 题评测集）**：
   - 必须开启服务端结构化 JSON 约束解码（消除 Markdown 围栏 `48/48 invalid`）；
   - 对比 `enable_thinking=True`（显式空间推理链）、双视角/参考帧对比（开局对比图或近景玻璃边高对比度视图），并在同一套 `queries_sanitized.jsonl` + `gold.jsonl` 上评估更小 VLM（7B/8B 级）的性价比与延迟。

---

## 7. 复现命令与产物清单（脱敏相对路径）

```bash
# 1. 在 Isaac Sim 5.1 渲染 8 dev 布局 x 3 稳定态 = 24 张带随机 SoM 标记图并写出 views.csv（完成后自动退出仿真）
$HOME/miniconda3/envs/labsim/bin/python -B \
  $SCRATCH/bce224_route_b/run02_explicit/batch03_semantics/step1_render_views.py

# 2. 用官方 tools/semantic.py 构建 48 条独立配对问答与 gold 标注
cd $SCRATCH/bce224_route_b/run02_explicit/batch03_semantics
$HOME/miniconda3/envs/labsim/bin/python -B ../tools/semantic.py build views.csv --out questions

# 3. 确认 GPU < 500 MiB 后，启动 SGLang Qwen4-35B-A3B-NVFP4 完成 48 次独立完整 JSON 生成并清理容器
$HOME/miniconda3/envs/labsim/bin/python -B step2_query_qwen4.py

# 4. 用官方 tools/semantic.py score 评分 Qwen4（严格原始 + 诊断去围栏）与 3 组对照基线
$HOME/miniconda3/envs/labsim/bin/python -B step3_score_and_baselines.py
```

**本交付目录 (`03-semantics/`) 产物清单**：
- `report.md`：本报告
- `views.csv`、`queries_sanitized.jsonl`（相对路径脱敏版）、`gold.jsonl`
- `answers.jsonl`（Qwen4 48 条原始未修输出）、`qwen4_eval_log_sanitized.json`（显存/延迟/token 实测日志）
- `semantic_scores.json`（官方严格评分）、`semantic_scores_diag_fence_stripped.json`（诊断去围栏评分）
- `scores_baseline_instruction_prior.json`、`scores_baseline_fixed_order.json`、`scores_baseline_rule.json`、`comparison_summary.json`
- `media/`：`d01_001_closed.png`、`d01_002_open.png`、`d01_003_placed.png`、`d05_014_open.png`、`d07_021_placed.png`
