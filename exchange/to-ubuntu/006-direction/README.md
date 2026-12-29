# 任务 006 ｜ 推门方向在控制链的哪一步改变

[005 复核与新发现](REVIEW.md) · [实验协议](PROTOCOL.md) · [接入与回传](IO.md) · [新布局](pairs.csv) · [Ubuntu 回传区](../../from-ubuntu/006-direction/)

**给 Ubuntu 的执行顺序为 ACK → P 同状态复算 → C 新布局闭环。** P 先单独回传。接口检查通过后可直接继续 C。单卡 5090、Isaac Sim 5.1、FR3 v2 + Revo2、下置腕相机、仅仿真 `open_shield`。只在 `bce224-exchange` 分支的 `exchange/from-ubuntu/006-direction/` 新增回传。旧目录、旧权重和 005 结果只读。单独复制运行器到本机新目录，不带入真机。

## 为什么做

005 中滑轨一共转了 8.3° 或 9.6°，粗参考随之转向，实际掌部运动几乎没转。现在要分开检验两个问题。

1. **同一帧里，换掉输入轨迹的方向，模型输出究竟跟着改多少。** P 冻结同一份观测和噪声，多次离线前向，检查编码、生成、解码和限幅。只复用 005 的布局，用于诊断。
2. **如果把方向变化直接保留到生成后的腕部位移，能否减少误碰或脱离。** C 在另一批从未用于 P 的布局上，比较相同旋转算子放在 Base 前与后，并配原系统及反方向对照。检验方向、净空、有效推进和干净成功。

两步都不重训，不改 U1 或 Base 权重，不开残差，不接 Qwen，不改拍摄姿态，不用触觉。仅 C 的 192 局用于新的正式比较。P 最多 24 局原系统采样和 912 次离线前向，另有少量开发自测。

## 启动

在已有干净专用检出根目录中确认分支，可快进后再运行。离线自测使用 Python 3.10+ 和 NumPy，仿真用原环境。

```bash
git branch --show-current
git status --short
git pull --ff-only origin bce224-exchange
P=exchange/to-ubuntu/006-direction
(cd "$P" && sha256sum -c SHA256SUMS && python -B test_006.py -v)
python -B "$P/audit005.py"
```

确认 005 两份计分文件一致，H off 的 `windows.74.all` 中 32/32 更接近原方向，H rgbd 的 `follow.median_K.ref_proj` 约 0.999。检查已有作业、旧权重、相机、估计器、P 再现条件和 C 种子无冲突，记录 ACK。需要和实验机上的 005 入口副本对接的是 [axis06.py](axis06.py) 与 [probe06.py](probe06.py)。本包不含仿真资产或控制器权重。

如遇阻塞，回传实际错误、已验证部分及未完成项。不得借测试集调参、替换失败局或启动下一轮训练。公开仓库不放个人路径、密钥、原始权重或大规模缓存。
