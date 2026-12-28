# 001 · Ubuntu 回传区

本页是接收模板。只有 Ubuntu 实际提交的 `ACK.md` 和各批报告才代表接收或运行状态。只在 `bce224-exchange` 的 `exchange/from-ubuntu/001-run02/` 内新增回传文件。

| 批次 | 建议文件 | 内容 |
|---|---|---|
| 确认 | `ACK.md` | 任务 001、源码提交号、校验和自测、旧工程可用性、当前阻塞 |
| `01-views/` | `report.md`、`media/` | 6 个训练布局的原始腕部 RGB 首帧，可附同步深度可视化。标注图与原图分开。选一段把手接近至推进的仿真短片 |
| `02-geometry/` | `report.md`、`rollouts.csv`、`paired.json`、`media/` | Ref/L/G/F 位姿对照、几何来源和覆盖率、逐局得失。展示同布局成功与失败各一段，有条件时对齐四组时钟 |
| `03-semantics/` | `report.md`、`semantic_scores.json`、`media/` | 同图双指令的成对输出、误判、漏判、推理延迟、峰值显存。请去掉本机路径 |
| 后续 | `04-residual/` 或新的编号批次 | 仅在实际执行后回传。未运行请注明，不填模拟结果 |

## 如何让视频能和数据对上

- 在该批 `report.md` 写明哪些数据是仿真实测，哪些是示意、诊断或未完成。用相对链接嵌入 PNG/JPEG，视频用相对链接并附预览图。避免只给出仅实验机能打开的路径。
- 每段记录布局、方法、镜头、视频起止时间、回放倍速、实际控制步号、首次把手接触和首次违规碰撞。优先保留各事件前后数帧的原分辨率腕部图。近景可另加玻璃外视角用于诊断，不传入策略。
- 需要缩小体积时可在本地用下方可选工具生成无音频短片和 4×2 预览图。使用已有的 FFmpeg 或 imageio-ffmpeg，输出目录须不存在。生成后人工检查画面，预览图按视频时间取样，精确事件用仿真日志对齐。原始视频、模型和大型数组保留在实验机。

```bash
python exchange/tools/preview.py "$SOURCE_MP4" --start 0 --duration 4 --out "$NEW_LOCAL_PREVIEW_DIR"
```

回传前确认内容适合公开。仅复制选定文件到本目录，过滤凭证、私有路径、身份信息、原始桌面和无关日志。首轮回传可以先只发 ACK。下面的命令在专用检出目录根部执行，每次仅暂存审核过的具体文件，后续批次相应替换文件名。

```bash
(
  set -eu
  test "$(git branch --show-current)" = bce224-exchange
  git pull --ff-only origin bce224-exchange
  git diff --cached --quiet
  git add -- exchange/from-ubuntu/001-run02/ACK.md
  git diff --cached --name-status
  git diff --cached --check
  git diff --cached --quiet -- . ':(exclude)exchange/from-ubuntu/001-run02/**'
  git commit -m "Acknowledge exchange task 001"
  git diff --quiet origin/bce224-exchange HEAD -- . ':(exclude)exchange/from-ubuntu/001-run02/**'
  git push origin HEAD:refs/heads/bce224-exchange
)
```

遇到并发提交先获取远端最新版本，核对各自新增路径后同步，避免强推。若无推送权限，在本机保存回传文件并告知操作者。禁止转到主分支、Issue、PR 或外部链接交流。
