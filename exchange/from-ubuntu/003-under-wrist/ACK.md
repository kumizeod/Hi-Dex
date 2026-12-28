# ACK · 任务 003（`003-under-wrist`）

- **接收任务提交号**：`24993c4d0a2e0df3dc2286307239710e6bf32ffd`（分支 `bce224-exchange`）
- **旧任务 `002-run02-review` 状态**：**未在本机启动**。按任务单约定，本轮由 `003-under-wrist` 直接替代尚未执行的 `002` 调度；所有 `001`、`run01`、`run02`、旧权重及旧相机配置均保持只读不覆盖。
- **独立实验目录**：`$SCRATCH/bce224_route_b/run03_under_wrist/`（全新独立目录，不回写旧批次，不写仓库根目录 `report/`）。

## 1. 文件校验与自测结果

| 核验项 | 执行结果 |
|---|---|
| `SHA256SUMS`（`exchange/to-ubuntu/003-under-wrist/`） | **6/6 OK**（`README.md`, `CAMERA_RL.md`, `QWEN.md`, `qwen_probe.py`, `residual_check.py`, `test_003.py`） |
| `python -B exchange/to-ubuntu/003-under-wrist/test_003.py -v`（`rpent` Python 3.11） | **4/4 OK**（`0.005s`） |
| `python -B exchange/to-ubuntu/003-under-wrist/test_003.py -v`（`labsim` Python 3.11） | **4/4 OK**（`0.005s`） |
| `python -B exchange/to-ubuntu/003-under-wrist/qwen_probe.py exchange/from-ubuntu/001-run02/03-semantics` | **OK**（`questions=48`, `raw_exact=0`, `stripped_exact=16`, `skills={"open_shield": 48}`, `identical_answers_on_same_image=24`, `open_both_exact=0/8`, `planned=48`） |

## 2. 本机资源与依赖可用性核实

- **GPU**：单卡 NVIDIA GeForce RTX 5090（`32607 MiB`，当前空闲 `22 MiB`），将严格按单卡分时运行（先 Isaac Sim 完成 A，退出仿真后再启动 SGLang 跑 Q，退出 SGLang 后再回 Isaac Sim 跑 B 与 R）。
- **旧工程与权重（只读可用）**：
  - `Base (Dex-S0 v2)`：`9d549743211bd5a03e1e5f2edc6ec6af953057b3e1a81b255dd5c1a8cdaf9a9a`
  - `R1 (ablation_warm_v1)`：`80679453fea41fcb16a7f699682ca76d94d8d3dd5f74b723612c9f8783cd500f`
  - 60 条 V2 示范（`e000..e059`，48 train / 12 dev）与 `run01/run02` 只读产物完整可读。
- **24 张 CamWide 原始诊断图与角色表**：本地 `$SCRATCH/bce224_route_b/run02_explicit/batch03_semantics/imgs/001.png..024.png` 共 **24 张 PNG** 与原始 25 行 `views.csv` 均完整存在；将在 `Q-camwide/` 中补齐完整的 24 图角色映射、图像 SHA-256、相机与投影来源说明。
- **本地 Qwen4 服务**：`RadixArk/Qwen4-35B-A3B-NVFP4` 本地权重目录与 `lmsysorg/sglang:qwen4`（`a574b8c4d271`）镜像就绪，沿用 `127.0.0.1:30011`、单并发、关闭 Radix Cache、禁用隐藏态接口。

## 3. 缺失输入说明与本轮假设标记

- **实测真机下置支架外参/CAD 尺寸缺失**：目前仅有 Dex-S0 论文相对安装位置意向图，无真机相机型号标定表或支架 CAD 尺寸。按 `CAMERA_RL.md` §A1 约定，本轮将构建并明确标记为仿真假设版 **`under-proto01`**（保留原内参/深度定义/分辨率，仅改外参，并单独记录假设相机外壳与支架的几何尺寸及全程碰撞审计；绝不声称已复刻真机）。

## 4. 执行顺序

1. **`A-camera/`**：定义并核验 `under-proto01` 相机与外壳碰撞审计 + `92000–92004` 旧控制器 20 局小测（含单模块视觉通道拆分归因），同时预渲染一组用于 Q 最终验证的新未见 CamWide 测试布局图，然后退出仿真。
2. **`Q-camwide/`**：单独启动 Qwen4 服务，补齐原 24 图角色映射，完成 `d01/d02` 复测、`qwen_probe.py` 五项诊断、`thinking` 匹配对照（严禁保存/上传推理过程文本）及改进提示在新布局上的成对验证，随后关闭 SGLang。
3. **`B-adapt/`**：同步重渲染 60 条示范的下置 RGB-D，重拟合下置 `L` 并依据 A2 证据决定是否训练下置 `Base`，锁定统一的下置 `Base` 与 `U1`。
4. **`R-transfer/`**：审计还原旧 `R1` 的真实上游 `U0`，在全新预锁 4 块 × 4 工况 = 16 布局上完成 64 局零重训配对迁移测试并通过 `residual_check.py` 校验，汇总 `report.md` 回传。
