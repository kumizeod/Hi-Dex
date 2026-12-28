# Batch R (`R-transfer/`) — Zero-Retrain Upstream Transfer Results

Locked track directory: [`under-proto01__base-3facdb7d__u1-94679413/`](under-proto01__base-3facdb7d__u1-94679413/)

## Contents

- [report.md](under-proto01__base-3facdb7d__u1-94679413/report.md) — Complete 64-rollout paired transfer analysis, block/regime tables, contact-shift mechanism, and separate historical `U0` stress control table
- [plan.csv](under-proto01__base-3facdb7d__u1-94679413/plan.csv) — Pre-locked 16-layout 4-block × 4-regime plan (`r01..r16`)
- [rollouts.csv](under-proto01__base-3facdb7d__u1-94679413/rollouts.csv) — 64-row official paired rollout table (unrounded `max_mm`, exact `residual_check.py` schema)
- [result.json](under-proto01__base-3facdb7d__u1-94679413/result.json) — Official `python -B residual_check.py plan.csv rollouts.csv` audit output (exit code `0`)
- [events.csv](under-proto01__base-3facdb7d__u1-94679413/events.csv) — Detailed 64-row per-episode PhysX contact, clearance, lateral force, and residual magnitude log
- [stress_u0_rollouts.csv](under-proto01__base-3facdb7d__u1-94679413/stress_u0_rollouts.csv) & [stress_u0_summary.json](under-proto01__base-3facdb7d__u1-94679413/stress_u0_summary.json) — Separate 8-seed `hard_sticky_skew` historical `U0` stress control (`+12.5 pp`, `5/8 -> 6/8`)
- [u0_r1_config.json](under-proto01__base-3facdb7d__u1-94679413/u0_r1_config.json) — Sanitized audit of locked `camera_id`, `Base_under`, `U0`, `U1`, `R1`, cadence differences, normalization, and insertion parity
- [media/](under-proto01__base-3facdb7d__u1-94679413/media/) — Diagnostic 4-arm & drift summary figure, same-layout off-vs-R1 comparison figure, and 2 representative H.264 off-vs-R1 clips with preview JPGs (`1.31 MB` total)

## Headline Summary

- **`U0` (`U0_clean_local_fixed10`)**: `6/16 (37.5%) -> 6/16 (37.5%)`, `W=0, D=0`, **net `0.0 pp`**, collisions `7 -> 7`
- **`U1` (`L_under_proto01_alpha1_94679413`)**: `7/16 (43.75%) -> 1/16 (6.25%)`, `W=0, D=6` (`r01, r05, r06, r09, r13, r14`), **net `−37.5 pp`**, collisions `7 -> 13` (`+6`), loss rate `85.7%`
- **Upstream Switch Effect (`U1 − U0`)**: **`−37.5 pp`** (`−100.0 pp` on `normal`, `−50.0 pp` on `shift`, `0.0 pp` on `yaw` & `shift_yaw`)
- **Separate `U0_stress` Control (`hard_sticky_skew`, `n=8`)**: `5/8 (62.5%) -> 6/8 (75.0%)`, `W=1 [85005], D=0`, **net `+12.5 pp`**
