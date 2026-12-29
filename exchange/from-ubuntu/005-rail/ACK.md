# ACK · 任务 005（`005-rail`）

- **接收任务提交号**：`8a170c0e5996cca76d2f1cb94bd556f1315f95db`（分支 `bce224-exchange`）
- **独立本地工作目录**：`$SCRATCH/bce224_route_b/run05_rail/`（旧工程 `bce_dexs0_v2/`、`run01/`–`run04/` 与 001–004 全部只读未改动；回传严格限于 `exchange/from-ubuntu/005-rail/`，不写根目录 `report/`）。
- **本机作业与 GPU 状态**：无未完成作业；单卡 NVIDIA GeForce RTX 5090 空闲（`22 / 32607 MiB`）。

## 1. 包校验、自测与 004 归档复算

| 核验项 | 执行结果 |
|---|---|
| `SHA256SUMS`（`exchange/to-ubuntu/005-rail/`） | **9/9 OK**（`README.md`, `REVIEW.md`, `PROTOCOL.md`, `IO.md`, `pairs.csv`, `rail05.py`, `score05.py`, `audit004.py`, `test_005.py`） |
| `python -B exchange/to-ubuntu/005-rail/test_005.py -v`（`rpent` Python 3.11） | **8/8 OK**（`0.036s`） |
| `python -B exchange/to-ubuntu/005-rail/audit004.py` | **OK**（复现 `U1/off` 大偏航：正偏航 `1/8` 碰撞 / `5/8` 触把手欠开，负偏航 `7/8` 碰撞 / `0/8` 欠开；`F` 相对 `D` 第 24 步腕部均值差 `6.50 → 3.20 mm`，`16/16` 缩小） |

## 2. 冻结配置、布局去重与复位预检

- **冻结轨道**：`under-proto01__base-3facdb7d__u1-94679413`（`under-proto01` 无预观察、冻结 `L_under` `94679413`、`Base_under` `3facdb7d`、全程关闭残差、11 个拐点刷新、单 worker、`batch=1`、20 Hz / 240 Hz、89 步 `0–88`）。
- **`pairs.csv` 去重与可达性预检**（SHA-256 `1c65c4e43e5f3cdbac5dbedf6ddc00b50ed75db0b9662cb9ee1951f510e0aa77`，共 88 行：Y 8 锚点 × 5 = 40，H 16 锚点 × 3 = 48，种子 `99501..99524`）：
  - 与全部历史种子（60 示教、`92000–92004`、`p01–p12`、`r01–r16`、`85000–85029`、`91000–91299`、`970001–972240`、`98000–98009`、`98401–98432`）**0 重叠**；
  - 已为全部 24 个锚点及 4 个独立 M 开发锚点（`M01..M04`，种子 `99401..99404`）锁定唯一 `q0_id` 与 `noise_id`（最大初姿 IK 误差 `0.0241 mm / 0.0206°`）；
  - 含 `hm/hp` `pivot_shift` 补偿（零角把手中心相对天平原点 `[101.0, -42.0, 149.5] mm`，解析残差 `< 1e-9 mm`，Y 阶段将在仿真稳定后实测 USD 闭门把手中心残差）在内的全部 88 个布局初始指尖距玻璃面板最小净空 **`84.75 mm`**，无初始干涉；
  - Y 与 H 将在每锚点内预先随机化执行顺序（重复第 2 遍换序），并独立记录动作前物理稳定状态差与首步动作后差。
- **视觉几何数据源可用性**：`$SCRATCH/bce224_route_b/run03_under_wrist/b_adapt/data_under_proto01/` 完整存有全部 **60 条**（48 train / 12 dev）下置视角同步重渲染 RGB-D 示教，可用于 M 阶段纯腕部 RGB-D 闭门把手与滑轨轴自动估计器开发及法向曲线拟合（绝不引入真值）。

## 3. 执行计划与阻塞项

1. **并行启动**：GPU 立即执行 **Stage Y（80 局，预计 ~15 min）**，完成后第一时间推送 `Y/`；同时 CPU 离线基于 48 条下置训练示教构建并验证 **Stage M 自动 RGB-D 几何估计器 + 法向位置曲线**。
2. **Stage M**：在 4 个独立开发锚点（`M01..M04`，12 布局 × 4 组 = 48 局）上完成单位、`geometry=None` 往返、额外相机读数与大偏航视觉可用性自检，锁定全部版本并推送 `M/`。
3. **Stage H**：在 `pairs.csv` 的 16 个 H 锚点上完成 **192 局**四组对照，过 `score05.py H` 并推送 `H/` 与最终 `report.md`。
- **当前阻塞项**：无。
