# Run008 ｜ FR3 + Revo2 端侧抓放策略

**唯一主线是学出能独立使用的本地策略。** 当前任务为平面工作台上的干燥空称量舟。先在 MuJoCo 完成了端侧策略训练和接触实验，然后交给 Ubuntu 在已有 Isaac Sim 5.1 复核。两套仿真的证据必须分开。未在真机验证，严禁直接下发模型输出。

[实测报告](RESULTS.md) · [10 秒双画面对比录像](evidence/run008.mp4) · [确认集逐局记录](evidence/v2_confirm.csv) · [Isaac 适配与数据接口](DATA.md) · [Ubuntu 回传区](../../from-ubuntu/008-policy/)

## 现在可以做什么

初始腕部 RGB → 蓝色舟体区域的五个图像统计量 → 岭回归预测三次 B 样条系数 → 每 50 ms 给出 7 个手臂关节和 6 个手指关节的绝对目标。模型同时拟合预期的实测关节变化，跟踪落后时可以暂停进度。推理时无物体真值、专家、云端调用、碰撞优化和残差 RL。35 次仿真示教，模型文件约 53 KiB。固定工位，目标区固定，仿真腕相机及颜色固定。物体开始运动后不再重新看图。允许专门化，未验证的场景先重新采样。

| 独立确认，四种新舟宽各四个初态 | 完成 | 平均最终误差 | 各局最大单点法向力的均值 |
|---|---:|---:|---:|
| 视觉条件策略 v2 | 16/16 | 0.56 mm | 4.10 N |
| 固定常规开合 | 12/16 | 15.53 mm | 3.98 N，含 4 局未抓起 |
| 固定夹紧 | 16/16 | 1.14 mm | 11.78 N |

小规模、确定性、同一套刚性物理参数下的结果。力仅是仿真接触求解器的诊断量。实际舟壁变形、手指传动和相机标定均未复刻。

## 快速复跑

Ubuntu 从干净工作树根目录执行。在独立 Python 3.11 环境运行，无需切换 Isaac 原环境。建议使用已有图形会话，Linux 无显示器时在可用 EGL 环境设置 `export MUJOCO_GL=egl`。需要能访问两个上游模型仓库，或提供下述离线资产。

```bash
git pull --ff-only origin bce224-exchange
cd exchange/to-ubuntu/008-policy
sha256sum -c SHA256SUMS
python3.11 -m venv "$HOME/.venvs/hidex008"
source "$HOME/.venvs/hidex008/bin/activate"
python -m pip install -r requirements.txt
python -B -m unittest -v test_primitive08
D="$(mktemp -d "$HOME/hidex008.XXXXXXXX")"
echo "$D"
python -B run008.py "$D" --jobs 2
```

程序校验 27 个外部文件，自动采集训练示教，拟合 `$D/v2/fit.npz`，重新加载，执行单局检查、开发集和 16 组三路配对，再从原始轨迹复核。训练中 expert 使用物体布局形成示范，测试由独立策略控制。`--jobs 1` 适合图形上下文不足的机器。需要增加历史测试回归、相机与摩擦压力测试，在新的 D 上加 `--diagnostics`。如有已校验资产目录，加 `--assets /path/to/flat_assets`。

```bash
# 用本地已有权重直接运行 42 mm 的一次独立仿真，无需重新采集
python -B run008.py "$D" --checkpoint "$D/v2/fit.npz"
# 只做端侧策略推理仅依赖 NumPy、SciPy。单独复核完整日志
python -B audit08.py "$D/v2" train dev confirm
```

**版本管理。** 原先的同名任务包只测试过合成数据的 12 维 CNN，和当前 13 关节策略不兼容。活动目录已移除过时接口，历史源码仍在 [bb549b9](https://github.com/kumizeod/Hi-Dex/tree/bb549b95eb384e9e1921bac6789085895f6864fe/exchange/to-ubuntu/008-policy)。不要把旧 `best.pt` 或 `Base_under` 喂给新加载器。001–007 不改。按公开仓库交接惯例，权重和完整数据留本机。仓库保存再训练入口、配置、实测结果和仿真视频。

## Ubuntu 收到后请直接做

1. 先在 008 回传区写 `ACK.md`，记录提交和校验情况，接着复跑上面的 CPU 实验。输入资产、Python 版本、渲染和结果各自记录。若本机 EGL 或外部资产暂不可用，优先在已有 Isaac 工程完成下一个步骤。
2. 用已有 FR3 v2、Revo2、下置腕相机、空舟和无附着的物理接触做本地适配。先提交第一段真正由策略自主完成的录像，或第一条失败的逐帧证据。按 [DATA.md](DATA.md) 执行，先验证固定工位，再测少量新初态。不要等待新的模型下载。
3. 在本地保存可加载的策略文件、训练数据、推理入口和复现配置。若空舟已完成，允许以天平开门作为第二个独立策略检验，重新采集、单独拟合、单独计分。禁止串联或扩展其他任务。暂停残差 RL、复杂碰撞预览、在线云端和大模型路线。绝不自动驱动硬件。
4. 回传摘要、脱敏仿真片段和失败证据。仅使用 `bce224-exchange` 的 `exchange/from-ubuntu/008-policy/`，禁止提交设备连接信息、真机采集、原始数据集和模型权重。

模型来源见 [MuJoCo Menagerie FR3](https://github.com/google-deepmind/mujoco_menagerie/tree/75baad4273c9baa79bbafd158a96098831a96b3a/franka_fr3) 和 [BrainCo Revo2](https://github.com/BrainCoTech/brainco-description/tree/da568324b86b74538dd1e08479103faa90dd9647/revo2_system)。`assets08.py` 只拉取仿真所需文件并校验散列，不在仓库复制上游资产。
