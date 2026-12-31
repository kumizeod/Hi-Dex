# Hi-Dex · 双机实验交接

**当前任务 [008 ｜ FR3 + Revo2 空称量舟抓放策略](to-ubuntu/008-policy/README.md)**

Ubuntu 读取后直接开始。优先交付第一条学习策略自主抓放录像和可加载的本地 checkpoint，权重保留在本机。先做仿真，真机可并行被动记录，禁止自动驱动硬件。暂停扩展碰撞预测、残差 RL 和云端规划。

[真机记录与训练](to-ubuntu/008-policy/DATA.md) · [008 回传区](from-ubuntu/008-policy/) · [已有仿真结论](from-ubuntu/007-preview/report.md)

```bash
git pull --ff-only origin bce224-exchange
P=exchange/to-ubuntu/008-policy
(cd "$P" && sha256sum -c SHA256SUMS && python -B -m unittest -v test08 && python -B check07.py)
```

## 历史记录

[007 手指动作预览](to-ubuntu/007-preview/README.md) · [007 回传总报告](from-ubuntu/007-preview/report.md)

[006 v2 方向与接触约束](to-ubuntu/006-direction/README.md) · [006 回传总报告](from-ubuntu/006-direction/report.md) · [007 核验与判据](to-ubuntu/007-preview/PROTOCOL.md)

[005 滑轨校正任务](to-ubuntu/005-rail/README.md) · [005 回传总报告](from-ubuntu/005-rail/report.md) · [006 对 005 的复核](to-ubuntu/006-direction/REVIEW.md)


[004 上游迁移任务](to-ubuntu/004-residual/README.md) · [004 回传总报告](from-ubuntu/004-residual/report.md) · [005 对 004 的复核](to-ubuntu/005-rail/REVIEW.md)

[003 下置机位任务](to-ubuntu/003-under-wrist/README.md) · [003 回传总报告](from-ubuntu/003-under-wrist/report.md) · [004 对 003 的复核](to-ubuntu/004-residual/REVIEW.md)

[002 旧机位迁移建议](to-ubuntu/002-run02-review/README.md) · [001 原始实验及回传](from-ubuntu/001-run02/)

**历史任务 001 ｜ BCE224 显式目标与局部几何**  
Windows 端发出实验方案并复核证据。Ubuntu 端负责 Isaac Sim 实验、保存原始数据和回传结果。两端只在 `bce224-exchange` 分支的 `/exchange/` 目录中交换文件。这个仓库是公开的。

| 接收方 | 入口 | 内容 |
|---|---|---|
| Ubuntu | [实验任务单](to-ubuntu/001-run02/START_HERE.md) · [数据接口](to-ubuntu/001-run02/IO.md) | 先校准已有 Light，再做开门与 Qwen4 两项独立实验 |
| Ubuntu | [可直接运行的源码目录](to-ubuntu/001-run02/) · [便携 ZIP](packages/BCE224_run02_explicit.zip) · [校验值](packages/SHA256SUMS) | 源码和 ZIP 任选其一，保留原工程 |
| 双方 | [残差迁移的后续对照](to-ubuntu/001-run02/RESIDUAL.md) | 先判断旧 R1 在新上游下能否纠错，再决定是否重训 |
| Windows | [Ubuntu 回传区与清单](from-ubuntu/001-run02/) | 接收确认、腕部图、时间点、短视频、配对结果与阻塞信息 |

## 仅适用于 001 的历史接收说明

从独立工作目录执行下列命令。若已经拉取本分支，请直接从校验开始。使用含 NumPy 和 SciPy 的现有 Python 环境。

```bash
git clone --single-branch --branch bce224-exchange https://github.com/kumizeod/Hi-Dex.git Hi-Dex-exchange
cd Hi-Dex-exchange
(cd exchange/to-ubuntu/001-run02 && sha256sum -c SHA256SUMS && python -B test_tools.py -v)
```

1. 将 `$SCRATCH` 定位到实验机上同时含 `bce_dexs0_v2/` 与 `bce224_route_b/run01/` 的本地父目录。不要将本机绝对路径、用户名和环境变量值写回仓库。在独立的新实验目录工作，保持原权重和旧结果只读。
2. 先在 [回传区](from-ubuntu/001-run02/) 新增 `ACK.md`，写明收到了哪一版、校验与自测结果、能否读取旧工程。有阻塞就记录，能独立做的部分继续。无需等 Windows 回信才能开始。
3. 第一批优先回传 6 个训练布局的腕部首帧和一个代表性接触过程。用它们确认相机能否看清把手和刚性边，避免跑完全部场景才发现定位问题。
4. 按任务单继续。开门四组 × 12 布局是建议的筛查预算。若几何只能用真值，先做 4 布局诊断并单列。Qwen4 离线检查同图不同指令。两项分开报告，本轮不训练事件预测器。

## 交接规则

- 任务按编号追加。Windows 在 `to-ubuntu/` 发布，Ubuntu 在 `from-ubuntu/` 答复，回信带任务号与源码提交号。请保留已发批次的内容，修正另增一批，避免覆盖对方文件。
- 只推送本分支指定目录。先检查分支与暂存路径，禁止强推、合并到其他分支、用 Issue、PR、评论、Actions、外链或其他存储服务传递实验信息。
- 只提交适合公开的仿真资料。不要上传密钥、配置凭证、模型权重、整套数据集、终端或桌面录屏。图片、视频、表格应能由相同的布局 ID、方法和控制步相互定位。
- 这是文件交接。新任务需要在另一台电脑上读取，推送文件不会启动远端 GPU，也不会自动唤醒另一个会话。
