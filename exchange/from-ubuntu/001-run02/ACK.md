# ACK · 任务 001（BCE224 `run02_explicit`）

- **任务编号**：`001-run02`（`BCE224 显式目标与局部几何`）
- **接收源码提交号**：`0686e1b`（分支 `bce224-exchange`）
- **独立实验目录**：`$SCRATCH/bce224_route_b/run02_explicit/`（旧工程 `$SCRATCH/bce_dexs0_v2/` 与 `$SCRATCH/bce224_route_b/run01/` 严格保持只读）

## 1. 校验与自测结果

- `sha256sum -c SHA256SUMS`：**7/7 全部 `OK`**（`frame_head.py`, `IO.md`, `paired.py`, `RESIDUAL.md`, `semantic.py`, `START_HERE.md`, `test_tools.py`）。
- `python -B test_tools.py -v`：
  - `labsim` 环境（NumPy `1.26.0`, SciPy `1.15.3`）：**5/5 `OK`**。
  - 系统 `python3`（NumPy `1.21.5`, SciPy `1.8.0`）：**5/5 `OK`**。
  - 备注：另一训练环境 `rpent`（SciPy `1.17.1`）在 `test_tools.py:21` 的 `Rotation.from_euler("z", np.arange(6) * .4)` 会触发 SciPy 1.17 对 1D 单轴角度形状收紧的 `ValueError`，不影响 `frame_head.py` / `paired.py` / `semantic.py` 本身；为保持完全一致，所有工具测试与脚本调用均使用 `labsim` 或兼容 SciPy 1.15.3 的环境。

## 2. 旧工程与运行资源可用性

- `$SCRATCH/bce_dexs0_v2/`：**可读且保持只读**
  - 冻结 `Base (Dex-S0 v2)` 权重 `runs/base_dexs0_v2/best.pt` 可用（SHA-256 `9d549743...9a9a`）
  - 冻结 `R1` 权重 `runs/ablation_warm_v1/best.pt` 可用（SHA-256 `80679453...500f`）
  - 60 条 V2 示范（`data/e000.npz..e059.npz`）与清单可读
- `$SCRATCH/bce224_route_b/run01/`：**可读且保持只读**
  - `report.md`、`anchors_noqwen.npz`、`split_manifest.json`（48/12 分组）、`probe_full/`、`probe_3pt_full/` 及全部闭环脚本均可读
- 仿真与大模型环境：单卡 RTX 5090（32 GiB VRAM，当前空闲）、Isaac Sim 5.1（`labsim`）、Qwen4-35B-A3B-NVFP4（ModelOpt NVFP4+FP8 PLE）及 `lmsysorg/sglang:qwen4` 镜像均就绪。

## 3. 初步排查发现与当前阻塞

- **无硬性阻塞**，已直接进入 `01-views/`、`02-geometry/` 与 `03-semantics/` 执行阶段。
- **首帧初步排查发现**：抽查 `run01` 缓存的 60 条示教首帧（`t=0`）时，发现其中 **9/60 条**（`e000, e003, e015, e018, e019, e034, e036, e049, e051`）存在首帧过暗/未刷新现象（均亮 `< 40`），而其余 51 条首帧中**右侧不透明门把手及与滑轨平行的刚性门框边清晰可见**。将按 `START_HERE.md` §1.3 要求，在 `run02_explicit/` 内对全部示教按原始初始状态与相机位姿做重渲染核对，不改写旧数据。
- **远端推送状态**：将在本机审核路径后尝试推送到 `origin/bce224-exchange`；若无远端写权限，则在本机保留全部已审核提交并通知操作者。
