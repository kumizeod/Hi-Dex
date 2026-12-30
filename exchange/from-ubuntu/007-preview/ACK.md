# Run 007 (`007-preview`) 接收确认（ACK）

- **接收分支**：`bce224-exchange`（干净快进，历史批次 `001–006` 只读保留）
- **任务提交 SHA**：`b30ca433ce02dde475cc01a4e142883558d1a11b`
- **前序基线提交**：`3e015907a68e0a043016e56206fa9ec2287ad03b`（`006-direction` 总报告）
- **独立工作副本**：本机独立 scratch 目录 `run07_preview/`（原工程、权重及 `001–006` 数据只读不改）

---

## 1. 启动校验与 006 复算

| 检查项 | 结果 | 关键输出 |
|---|---|---|
| `sha256sum -c SHA256SUMS` | **PASS (17/17)** | 全部脚本、表与文档校验通过 |
| `python -B plan07.py` | **PASS** | `pairs.csv 88 OK`、`order.csv 496 OK` |
| `unittest discover -p 'test*.py'` | **PASS (13/13)** | `0.375 s`，含 `test_geometry07.py` 与 `test_score07.py` |
| `python -B check006.py` | **PASS** | `006-X Band 32 episodes, 352 refreshes, max prefix err 9.84e-07 mm`；`now 4 TP / 2 FP`，`plan 4 TP / 0 FP` |

---

## 2. 硬件、负载与冻结系统指纹

- **硬件与负载**：单卡 `NVIDIA GeForce RTX 5090`（`22 / 32607 MiB`, `0%` 利用率），无遗留仿真/推理/容器进程；Isaac Sim 5.1，FR3 v2 + Revo2 右手，20 Hz 控制 / 240 Hz 物理，89 步（`0..88`），11 次刷新，单 worker、`batch=1`；残差 RL、`set_command`、触觉、语言模型、放舟与真机全程关闭。
- **冻结测试轨**：`under-proto01__base-3facdb7d__u1-94679413`
  - **相机**：`under-proto01`（`q_preobs=None`，`eye=(+0.054, 0, +0.020)`，`target=(+0.030, 0, +0.165)`，`up=(-1, 0, 0)`，`config_sha256=5cccc20f...`）
  - **Base_under**：`best.pt`（SHA-256 `3facdb7df4535e26b2ee5812d6a623a2fcbf7206ec1d819dc0c1d4fb7266d360`）
  - **L_under (U1)**：`weights.npz`（SHA-256 `946794138ea4ef6dc4ae0a9ed9995cb85b0e0abddb9395227d13aae95966b379`）
  - **闭门视觉估计器**：`under_proto01_opaque_rail_handle_v1`（零真值、纯不透明刚体 RGB-D）

---

## 3. 手部 URDF / 网格、训练示教与 CAD 资产核查

- **Revo2 右手 URDF 与碰撞网格**：`fr3v2_revo2_right.urdf`（SHA-256 `cc3dcc61c64d5b62a3dbce2aac6edb2e98361391eec22d2089126f058a1e829c`），与 USD 关节外参对齐误差 `0.00000 mm / 0.00001°`，17 个含碰撞连杆均具备二进制 `.STL` 网格；`fk07.Subtree(..., "right_hand_base_link")` 已直接加载通过（`17 × 32 = 544` 点，其中食指/中指 `distal + touch` 4 个连杆共 `128` 个可推面采样点）。
- **腕部外参与关节顺序核对**：`kin.wrist_pose(q[:7])` 与 `right_hand_base_link` 外参为精确单位阵 `I_4`。已确认 URDF 遍历主动关节顺序与控制器 `q6` 不同（`right_thumb_proximal_joint` 在控制器为下标 `1`、在树遍历为下标 `5`），适配器将严格按 6 个显式关节名映射；仿真端可直接读取全部 11 个手部关节（含 5 个远节独立实测角），将在 Stage D 量化与 mimic 模型的差异。
- **005-M 48 条训练示教与 R 8 条示教**：`profile_rgbd.json` 中 48 条训练 ID 及其本地重渲染 `.npz` 均完整就绪（含逐条 `q_meas`、`u`、`oracle_skill_names` 及各自闭门 RGB-D 几何估计）；Stage R 指定的 8 条示教（`e000, e007, e014, e021, e029, e036, e046, e053`）全部位于 48 条训练集合内。
- **BCE224 静态 CAD 与 `guard2`**：右滑门玻璃（`3×204×249 mm`）、前玻璃（`184×3×247 mm`）、门框与右把手（`11×10×59 mm`）均为解析刚体盒，将在 Stage D 冻结 `D/cad.json` 并复核 `guard2`（玻璃外表面沿 `-n` 增厚 `+2.0 mm`、背面固定）的全行程干涉与可达性。

---

## 4. 布局、种子去重与复位可达性预检

| 阶段表 | SHA-256（前 12 位） | 布局 / 局数 | 种子区间 | 相对 001–006 及内部重叠 | 最大初姿 IK 误差 | 初始指尖距玻璃最小净空 |
|---|---|---|---:|---:|---:|---:|
| M (`pairs.csv` + `order.csv`) | `dce202137e1f` / `31f59914ef84` | 72 布局 / 432 局（24 锚点） | `99701..99724` | **0** | `0.04668 mm / 0.02592°` | `80.86 mm` |
| G (`pairs.csv` + `order.csv`) | `dce202137e1f` / `31f59914ef84` | 16 布局 / 64 局（8 锚点） | `99751..99758` | **0** | `0.02314 mm / 0.02049°` | `80.11 mm` |
| R (`swing.csv`) | `c921b7d68d04` | 16 布局 / 64 局（8 锚点） | `99771..99778` | **0** | —（独立转轴台架，Stage R 校验） | — |

---

## 5. 执行计划

按 `D → M → G → R → report.md` 顺序分批执行并推送回传：
1. **立即启动 Stage D**：离线锁定 `D/cad.json` 与 48 条训练示教 `N` 模板，在旧 `M01–M04`（12 开发布局）上完成 FK 精度、全顶点盲点、时序/原点、`guard2` 静态装配及 A/A + N/P 开发复跑，提交 `D/lock.json` 后冻结。
2. 依次运行 **M（432 局）** → **G（64 局）** → **R（64 局）**，每阶段独立计分校验通过即推送，最终交付 `report.md`。
