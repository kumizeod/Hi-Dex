# 任务 005 总报告 ｜ 把手位置与滑轨方向分离及法向校正验证（`005-rail`）

- **对应任务单**：[`exchange/to-ubuntu/005-rail/README.md`](../../to-ubuntu/005-rail/README.md)（接收提交 `8a170c0`；单卡 RTX 5090、Isaac Sim 5.1、FR3 v2 + Revo2、`open_shield`，单 worker、`batch=1`）
- **冻结系统轨道**：`under-proto01__base-3facdb7d__u1-94679413`（`under-proto01` 无预观察、冻结 `L_under` `94679413`、`Base_under` `3facdb7d`、全程关闭残差；旧工程与 001–004 全部只读未动；新产物独立存于 `$SCRATCH/bce224_route_b/run05_rail/`）
- **阶段回传链接**：
  - 接收确认：[`ACK.md`](./ACK.md)
  - Stage Y（80 局旋转中心分离）：[`Y/report.md`](./Y/report.md) · [`Y/result.json`](./Y/result.json) · [`Y/rollouts.csv`](./Y/rollouts.csv) · [`Y/events.csv`](./Y/events.csv) · [`Y/trace.csv`](./Y/trace.csv)
  - Stage M（48 训拟合与开发自检）：[`M/report.md`](./M/report.md) · [`M/profile_rgbd.json`](./M/profile_rgbd.json) · [`M/m_dev_audit.json`](./M/m_dev_audit.json) · [`M/adapter_snippet.py`](./M/adapter_snippet.py)
  - Stage H（192 局四组验证）：[`H/report.md`](./H/report.md) · [`H/result.json`](./H/result.json) · [`H/rollouts.csv`](./H/rollouts.csv) · [`H/events.csv`](./H/events.csv) · [`H/trace.csv`](./H/trace.csv)

---

## 1. 对本轮四个核心问题的直接回答

### 问题 1：004 观察到的正负偏航方向规律能否独立复现？

**答案：强力复现（Y 与 H 两套完全独立的新锚点均显著复现）。**

- **Stage Y（8 个新锚点 `Y01..Y08`，`±4.50°`，两遍同噪声复现率 `38/40 = 95.0%`，`score05.py Y` 退出码 `0`）**：
  - 绕机身（`bm` vs `bp`，分母 8）：两遍均测得负偏航碰撞差 **`+1`**（`4/8` vs `3/8`）、正偏航触把手欠开差 **`+4`**（`4/8` vs `0/8`）；
  - 固定闭门把手中心（`hm` vs `hp`，分母 8）：负偏航碰撞差 **`+3`（rep1）/ `+4`（rep2，`6/8` vs `2/8`）**，正偏航触把手欠开差 **`+3`（rep1）/ `+4`（rep2，`4/8` vs `0/8`）**。
- **Stage H 原生 `off` 组（16 个全新锚点 `H01..H16`，`±4.15° / ±4.80°`，`score05.py H` 退出码 `0`）**：
  - 零角 `b0` 严格成功 **`13/16` (81.2%)**；
  - 负偏航 `bm` **`0/16`** 成功（**`13/16` 碰撞**，100% 侧门板 `pane`，`0/16` 触把手欠开）；
  - 正偏航 `bp` **`3/16`** 成功（`6/16` 碰撞，**`7/16` 触把手欠开**）；
  - 预先规定的两个方向差均为 **`+7 / 16`**（负角多 7 局碰撞，正角多 7 局触把手欠开）。

### 问题 2：固定闭门把手中心后，方向差异是否还在？

**答案：不仅仍在，而且负偏航侧门板碰撞不对称性进一步放大。**

- Stage Y 中 `hm/hp` 经 `rail05.pivot_shift` 补偿后，物理稳定时 USD 闭门把手中心残差均值仅 **`0.00015 mm`（最大 `0.00083 mm`）**（对比 `bm/bp` 的 `8.59 mm` 轨道位移）。
- 固定把手中心后，负偏航碰撞从 `4/8` 升至 **`6/8`**（且 100% 为侧门板 `pane` 碰撞，0 次前玻璃），`hm vs hp` 两个方向差分别为 `+3/+3`（rep1）与 `+4/+4`（rep2）。
- 滑轨坐标系轨迹显示，推门段（`24→77`）上游 `L_under` 自身即产生显著法向偏离（`hm` 向玻璃侧偏 `+15.2 mm`，`hp` 远离玻璃偏 `-12.6 mm`）。注：按协议限定，固定把手中心仍伴随外壳、把手朝向与腕部视角变化，不能宣称已隔离纯滑轨单因果。

### 问题 3：视觉估计滑轨轴（`rgbd`）相对原系统（`off`）与固定名义轴（`nominal`）是否有额外收益？

**答案：没有——这是一份明确且完整的阴性结果（且连 `oracle` 真值也无增益）。**

- **视觉感知完全不是瓶颈**：锁定的纯不透明刚性表面 RGB-D 估计器（`under_proto01_opaque_rail_handle_v1`，0 玻璃像素）在 **48 训 / 12 示教开发 / 12 M 开发 / 48 H 留出**累计 **120/120（100%）可用、0 反向、0 回退**；在 48 个未见 H 布局上，滑轨轴均误差仅 **`0.0201°`（最大 `0.0608°`）**，把手法向均误差仅 **`0.0043 mm`（最大 `0.0148 mm`）**，且 **`oracle` 与 `rgbd` 在全部 48 个布局上逐局完全一致（`W=0, D=0, 0.0 pp`）**。
- **Stage H 192 局四组汇总（`score05.py H` 退出码 `0`）**：

| 组别 | 全部 (`/48`) | 大偏航 `large` (`/32`) | 零角 `b0` (`/16`) | 正偏航 `bp` (`/16`) | 负偏航 `bm` (`/16`) | 碰撞 `fg/pane/oth` (`/48`) | 未触把手 (`/48`) |
|---|---:|---:|---:|---:|---:|---|---:|
| **`off`** | **16** | 3 | **13** | 3 | 0 | `21` (`2/19/0`) | 7 |
| **`nominal`** | **17** | **5** | 12 | 3 | **2** | `18` (`1/17/0`) | 5 |
| **`rgbd`** | 15 | 2 | **13** | 2 | 0 | `21` (`1/20/0`) | 7 |
| **`oracle`** | 15 | 2 | **13** | 2 | 0 | `21` (`2/19/0`) | 7 |

- **主要配对差（`large`，`N=32`，附 `b0`，`N=16`）**：
  - **`rgbd minus off`（主比较）**：`large`: **`W=0, D=1 (H07bp), net = −3.125 pp`**，`col_Δ = 0`, `ng_Δ = 0`（`bm: 0.0 pp`，`bp: −6.25 pp`，`b0: 0.0 pp`）；
  - **`rgbd minus nominal`**：`large`: **`W=0, D=3 (H01bp, H08bm, H09bm), net = −9.375 pp`**，`col_Δ = +4`, `ng_Δ = +1`（`b0: +6.25 pp`）；
  - **`oracle minus off`**：`large`: **`W=0, D=1 (H07bp), net = −3.125 pp`**，`col_Δ = 0`, `ng_Δ = 0`；
  - **`oracle minus rgbd`**：全部 5 个子集均为 **`W=0, D=0, 0.0 pp`**；
  - **`nominal minus off`**：`large`: `W=3, D=1, net = +6.25 pp`（`bm: +12.5 pp`，`bp: 0.0 pp` 但 `short_contact 7→9`，且在 `b0` 损失 `H05b0` 1 局碰撞 `−6.25 pp`），属于未旋转模板偏置叠加边界微扰，并非有效滑轨对齐收益。

### 问题 4：为什么连完美真值 `oracle` 都没起作用？是否值得继续扩大当前“仅投影粗参考”机制？

**答案：逐层轨迹证明 85%–97% 的粗参考法向校正被冻结的 `Base_under` 自身吸收抵消；按协议停止扩大“仅改粗参考法向”的主张，暂不开启新一轮残差训练。**

沿着 `PROTOCOL.md` §H 要求的四层链路逐层追踪（详见 [`H/report.md`](./H/report.md) 与 `H/media/h_trace_layer_chain.png`）：
1. **层 0 → 层 1（粗参考投影）**：`rail05.project` 准确把粗参考拉回示教中位法向曲线 `d[k] ≈ −143.3 mm`（`bm` 后段均值修正 `−3.70 / −3.81 mm`，峰值 `−5.60 mm`；`bp` 均值 `−3.73 / −3.45 mm`，峰值 `−6.60 mm`）。
2. **层 1 → 层 2（`Base_under` 内部吸收，核心瓶颈！）**：Dex-S0 的 Rectified Flow 中，`prior` 只是 8 步流匹配 ODE 的 $t=0$ 初值，而每步速度场强烈条件于 `(wrist_depth, fingers, skill)`。在 `003 B` 阶段测得 `Base_under` 对 `open_shield` 先验偏置有 **93.7% 抗扰抑制**——这一特性在零偏航下抑制上游噪声，但在大偏航（`±4.15°~±4.80°`，超出其 `|yaw| ≤ 1.91°` 训练包络 2.5 倍）下同样把我们的 `rail05.project` 校正吃掉了 **85%–97%**：`bm` 后段 `−3.70 / −3.81 mm` 的先验校正传出 `Base_under` 后仅剩 **`−0.14 mm (3.8%)` / `−0.12 mm (3.1%)`**，`bp` 也仅剩 **`−0.54 mm (14.5%)` / `−0.46 mm (13.3%)`**！
3. **层 2 → 层 3（`Base_under` → 实测掌位 → 中指净空）**：IK 与底层跟踪误差 `< 0.07 mm`，导致实测掌位仅移动 `0.1–0.5 mm`（淹没在原生重复噪声中位数 `0.46 mm` 内），因此 `rgbd / oracle` 与 `off` 在 `47/48` 局上结果完全相同。

---

## 2. 阶段完成度、过程修正与复现命令

- **全部完成，无阻塞项**：`ACK`、`Y`（80 局）、`M`（48 训拟合 + 12 示教开发 + 48 局独立开发自检）、`H`（192 局留出验证）全部完成，`test_005.py`（8/8）、`audit004.py`、`score05.py Y`、`score05.py H` 退出码均为 `0`。
- **执行前捕获的本地脚本缺陷（未改协议）**：在 M 开发自检中捕获 `UsdGeom.BBoxCache.ComputeLocalBound` 对 `/World/Balance/Links/right_door/Visuals/grip` 双重变换的 USD 读取 bug，已于正式 H 启动前在本地副本改用 `ComputeWorldBound` + `GetInverse` 并加 `< 0.05 mm` 断言（实测误差 `0.00021 mm`）。

```bash
# 官方校验与计分命令（仓库根目录）
P=exchange/to-ubuntu/005-rail
O=exchange/from-ubuntu/005-rail
(cd "$P" && sha256sum -c SHA256SUMS)
$HOME/miniconda3/envs/rpent/bin/python -B "$P/test_005.py" -v
$HOME/miniconda3/envs/rpent/bin/python -B "$P/audit004.py"
$HOME/miniconda3/envs/rpent/bin/python -B "$P/score05.py" Y "$O/Y/rollouts.csv"
$HOME/miniconda3/envs/rpent/bin/python -B "$P/score05.py" H "$O/H/rollouts.csv"

# 实验机各阶段脚本入口（均只读旧工程）
$HOME/miniconda3/envs/labsim/bin/python -u $SCRATCH/bce224_route_b/run05_rail/stage_y/run_stage_y.py
$HOME/miniconda3/envs/rpent/bin/python -u $SCRATCH/bce224_route_b/run05_rail/stage_m/fit_profile_m.py
$HOME/miniconda3/envs/labsim/bin/python -u $SCRATCH/bce224_route_b/run05_rail/stage_m/run_stage_m_dev.py
$HOME/miniconda3/envs/labsim/bin/python -u $SCRATCH/bce224_route_b/run05_rail/stage_h/run_stage_h.py
```

---

## 3. 下一步建议

1. **当前运行基线**：保持 `U1/off`（`L_under + Base_under`，无残差、无仅粗参考法向投影）。
2. **真正治本的方向（基于 005 逐层证据）**：既然下置腕部 RGB-D 已能以 **`0.02°` / `0.004 mm`** 零真值恢复滑轨坐标系，而瓶颈在于冻结 `Base_under` 吸收了 85%–97% 的先验校正且未见过 `±4.5°` 偏航，后续若要攻克大偏航开门，应从两条真正绕过 `Base_under` 偏置抑制的路径中择一验证：
   - **路径 1（底层数据覆盖）**：在 `Base_under` 的下置示范训练集中扩充 `±5°` 偏航覆盖（或对下置视觉+动作做绕滑轨系训练），让局部执行器本身具备 `±5°` 顺轨能力；
   - **路径 2（后置/等变几何表达）**：将 `Base_under` 的输出或世界系动作块直接表达/旋转对齐到 RGB-D 估计的滑轨坐标系（而非只改会被 ODE 冲掉的 `t=0` 先验输入），再在独立新布局上配对验证。
