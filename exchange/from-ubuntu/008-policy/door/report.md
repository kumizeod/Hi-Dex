# Run 008 — Optional Independent Second Policy Check (BCE224 Door Opening)

This standalone check evaluates the same **42-basis cubic B-spline + ridge regression + predicted-proprioception wait-gate** policy class (`DoorPrimitive`) on **BCE224-1CCN door opening** in Isaac Sim 5.1.

- **Strictly separated from weighing-boat transfer**: never chained with the boat task, never scored with `score08.py`, fitted from scratch on fresh fixed-pose door demonstrations, saved as an independent local checkpoint (`door_fit.npz`, `81,321` bytes, SHA-256 `114804b17b7b9657...`, kept local only).
- **Criteria**: `max_door_open_mm >= 120.0` **AND** `unintended_contacts == 0` **AND** no policy error.
- **Observation & features**: existing `under-proto01` wrist camera at the verified fixed closed-door observation pose (`H_PUSH2 + R_PUSH2`); 7D pure visible-RGB features (subpixel NCC centroid of the visible door handle extracted solely from `train_00` + 5D dark glass-frame moments in the lower-right ROI; zero depth, zero instance IDs, zero runtime oracle).

## Results (15 Train → 12 Held-Out Unseen Layouts)

| Split / Mode | Strict Pass (`>=120 mm` & `0` collisions) | Opened `>=120 mm` | Mean Max Door Open (mm) | Episodes with Unintended Collision |
|---|---:|---:|---:|---:|
| `train expert` | 15/15 | 15/15 | 137.0 | 0/15 |
| **`test learned` (visible-RGB `DoorPrimitive`)** | **8/12** | **12/12** | **136.9** | **4/12** *(mild pane graze under yaw)* |
| `test mean` (vision ablated) | 5/12 | 8/12 | 102.0 | 5/12 *(incl. hard `front_glass` crash)* |

## Findings

1. **Visible-RGB conditioning eliminates handle misses and `front_glass` crashes**: `learned` opens `12/12` unseen layouts to `135.8–137.6 mm` (`4/4` strict zero-collision pass on all pure XY shifts `dx/dy` up to `±8 mm`, `door_test_learned_04..07`), whereas `mean` fails completely on 4 edge layouts (`0.0 mm`, `1.2 mm`, `36.6 mm`, `108.0 mm`) and crashes into `front_glass` (`2093` contact ticks on `door_test_mean_08`).
2. **Remaining limitation**: on `4/12` yawed layouts (`±1.0°` to `±2.5°`), the 7D single-frame visible-RGB feature leaves ~`1–2 mm` lateral clearance error, causing `right_middle_distal_link <-> pane` grazes (`13–170` contact ticks) even though the door still opens to `136.7–137.6 mm`. This confirms why single-shot 2D RGB ridge regression suffices for translation adaptation while narrow-clearance glass-door yaw control benefits from higher-precision depth/rail geometry.

## Files in This Folder

- [isaac_door_learned_vs_mean.mp4](isaac_door_learned_vs_mean.mp4) (`147 KiB`, H.264): side-by-side unseen edge layout (`dx=+7 mm, dy=+6 mm, yaw=+2.5°`, `learned` opens `137.6 mm` vs `mean` crashes into `front_glass` at `1.2 mm`)
- [isaac_door_keyframes.png](isaac_door_keyframes.png): 4-phase keyframe contact strip
- [summary.json](summary.json), [door_train.csv](door_train.csv), [door_test.csv](door_test.csv): sanitized logs
