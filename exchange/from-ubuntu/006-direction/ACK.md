# ACK · 任务 006 v2（`006-direction`）

- **接收任务提交号**：`78488ab54ee6e3c527c1beeb6b7a11fae8be12d5`（006 v2，分支 `bce224-exchange`；此前旧 006 P/C 未在本机启动，直接从 v2 唯一入口完整按 `P(含P+) → C → X → B` 顺序执行）
- **独立本地工作目录**：`$SCRATCH/bce224_route_b/run06_direction/`（旧工程 `bce_dexs0_v2/`、`run01/`–`run05/` 与 001–005 全部只读未动；回传严格限于 `exchange/from-ubuntu/006-direction/`，不写根目录 `report/`）。
- **硬件与作业状态**：单卡 NVIDIA GeForce RTX 5090 空闲（`22 / 32607 MiB`），无未完成后台仿真或推理作业。

## 1. 包校验、自测与 005 两份复算

| 核验项 | 执行结果 |
|---|---|
| `SHA256SUMS`（`exchange/to-ubuntu/006-direction/`） | **18/18 OK** |
| `python -B -m unittest discover -p 'test*.py' -v`（`rpent` Python 3.11） | **16/16 OK**（`0.701s`，含 `test_006.py` 8 项与 `test_cross06.py` 8 项） |
| `python -B exchange/to-ubuntu/006-direction/audit005.py` | **OK**（验证 Y 80 局 + H 192 局；`H off`: `bm 0/16 [13 col]`、`bp 3/16 [6 col, 7 short_contact]`；`follow K`: `rgbd ref_proj=0.999 → base=-0.018 → palm=-0.029`；`32/32` 均更接近原方向） |
| `python -B exchange/to-ubuntu/006-direction/check005.py` | **OK**（复现 005 H `off` 掌心法向模板误差中位数 `bm: -5.44→+5.22 mm`、`b0: -0.69→+0.63 mm`、`bp: +5.60→-1.63 mm`） |

## 2. 冻结模型、相机与估计器版本

- **冻结轨道**：`under-proto01__base-3facdb7d__u1-94679413`（沿用 005，全程关闭残差、11 个拐点刷新、单 worker、`batch=1`、20 Hz / 240 Hz、89 步 `0–88`）
- **下置相机**：`under-proto01`（`q_preobs=None`，`config_sha256=5cccc20f...`）
- **上游 `U1`**：`L_under_proto01_alpha1_94679413`（SHA-256 `946794138ea4ef6dc4ae0a9ed9995cb85b0e0abddb9395227d13aae95966b379`）
- **冻结 `Base_under`**：`base_dexs0_v2_under_proto01_ep120_3facdb7d`（SHA-256 `3facdb7df4535e26b2ee5812d6a623a2fcbf7206ec1d819dc0c1d4fb7266d360`）
- **闭门 RGB-D 几何估计器**：005 M 锁定版 `under_proto01_opaque_rail_handle_v1`（0 玻璃像素；005 累计 120/120 可用，轴误差 `0.020°`，法向误差 `0.004 mm`）；P 阶段复用 005 M 锁定法向曲线 `profile_rgbd.json`（SHA-256 `5e0c39698ddb3ccbe0303b4caace4202ac441daa589694dce28de42867a57bda`）
- **本地 Qwen4（仅用于 B 串行释放显存后）**：`RadixArk/Qwen4-35B-A3B-NVFP4` + `lmsysorg/sglang:qwen4`（关闭思考、温度 0、关 Radix Cache、禁用隐藏态）

## 3. 布局与种子去重及可达性预检

| 阶段表 | 文件 SHA-256 | 行数 / 锚点 | 种子区间 | 与 001–005 历史重叠 | 最大初姿 IK 误差 | 初始指尖距玻璃最小净空 |
|---|---|---|---:|---:|---:|---:|
| C (`pairs.csv`) | `6fe16d0a1ac6...c2b8cce` | 48 / 16 (`C01..C16`) | `99601..99616` | **0** | `0.02337 mm` | `83.09 mm` |
| X (`cross.csv`) | `6dae7080775e...c16e730` | 32 / 8 (`X01..X08`) | `99651..99658` | **0** | `0.02363 mm` | `85.18 mm` |
| B (`bridge.csv`) | `46b55c076b01...f5cdb2` | 4 / 4 (`B01..B04`) | `99681..99684` | **0** | `0.02365 mm` | `85.90 mm` |

C / X / B 三表内部及相对全部历史种子（`001–005`）均 **0 冲突**；P（含 P+）使用 005 `H01..H08` 共 24 局离线快照采集，不与 C/X/B 重叠。

## 4. 执行计划与阻塞项

1. **并行启动**：GPU 先执行 **P 与 P+（24 局快照采集 → 独立进程 912 + 192 次离线前向与接口对账）**并先推 `P/`；同时 CPU 离线构建并单元测试 **C、X、B** 三个运行器。
2. **Stage C（192 局）**：先在 005 M 开发起点完成无干预往返与符号自检，再跑 192 局配对闭环，过 `score06.py C` 并推送 `C/`。
3. **Stage X（96 局）**：跑 8 起点 × 4 格 × 3 策略 = 96 局交叉实验，过 `scoreX06.py X`（含 `sent_audit`）并推送 `X/`。
4. **Stage B（串行语言到仿真演示）**：退出 Isaac Sim 释放显存 → 启动 Qwen4 独立跑 12 条文本并保存原始输出 → 释放 Qwen4 → 启动仿真跑 `bridge.csv` 4 布局演示与视频 → 推送 `B/` 与最终研究判断 `report.md`。
- **当前阻塞项**：无。
