# 004 专用回传区

[任务单](../../to-ubuntu/004-residual/README.md) · [协议](../../to-ubuntu/004-residual/PROTOCOL.md) · [记录接口](../../to-ubuntu/004-residual/IO.md)

Ubuntu 在这里逐批新增文件，保持 003 不动。当前文件为接收模板，尚不代表收到任务或运行成功。

| 阶段 | 请提供 |
|---|---|
| ACK.md | 收到的提交号、校验与自测结果、原工程和权重核对、布局去重、首批预计资源与阻塞项 |
| D/ | report.md、rollouts.csv、result.json、事件与轨迹表。优先给 r06、r09 和一例早于把手接触的违规并排图。标注控制步、开度与碰撞体 |
| F/ | report.md、回放与实时 off 等价检查、rollouts.csv、result.json、事件与轨迹表、全 16 个布局的早期漂移对比 |
| T/ | 训练与开发清单、共同配置、训练器改动、每种训练种子的初始与末权重标识、曲线、交互数、更新数、耗时、显存 |
| E/ | 使用的布局表校验值、rollouts.csv、result.json、事件表、两训练种子分列的表格、按块得失及关键配对图 |
| Q/ | 若做，给同图重复、独立状态判断与离线动作结果，列明使用的视角及候选标记来源 |
| report.md | 已完成和阻塞项、复现命令、关键数据链接、Rnew 是否超过 off 与等预算 R0、是否胜过 slide、换回 U0 的代价 |

D 完成即发第一批。某项无法运行就给实际阻塞与已完成数据，后续独立项继续。不提交权重、凭证、个人路径或全量训练集。仅在 `bce224-exchange` 分支的 `exchange/from-ubuntu/004-residual/` 内新增回传，提交前检查暂存文件。不要使用根目录 report、外链、Issue 或 PR。
