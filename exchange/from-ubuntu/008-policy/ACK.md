# Run 008 (`008-policy`) ACK

- **Received commit**: `763148d322f8ee34e8acd15c40b7b099512222e5` on branch `bce224-exchange`
- **Package integrity (`SHA256SUMS`)**: `28/28` files verified `OK` (`sha256sum -c SHA256SUMS`)
- **Isolated Python environment**: Python `3.11.18` (dedicated venv), `numpy==2.2.6`, `scipy==1.16.0`, `mujoco==3.3.7`
- **Unit tests (`python -B -m unittest test_primitive08`)**: `6/6` tests `OK` (`0.26 s`)
- **MuJoCo offscreen rendering (`MUJOCO_GL=egl`)**: verified functional (`(64, 64, 3) uint8` EGL render OK)
- **MuJoCo verified collision assets (`assets08.py`)**: `27/27` upstream FR3 Menagerie + Revo 2 right-hand files downloaded and SHA-256 verified (`OK 27 assets`)
- **Isaac Sim 5.1 asset readiness**:
  - `FR3 v2 + Revo 2 right hand` USD & URDF verified present (read-only)
  - `under-proto01` wrist camera rig verified (`config_sha256`: `5cccc20fe0a81aede1ffcbe371d68459cfa0aa41bbff4fa52803e047e1cbdbcc`)
  - Existing dry weighing-boat asset (`weighing_boat_medium.usda`, free rigid body, `10 g` nominal, blue visual material) and BCE224 balance asset verified present (read-only)
  - RTX 5090 (32 GB) verified idle before simulator launch

## Planned Execution Order

1. **Ubuntu MuJoCo replication & diagnostics (`mujoco/`)**: run `run008.py <local_dir> --assets <local_assets> --jobs 2 --diagnostics` with `MUJOCO_GL=egl OPENBLAS_NUM_THREADS=1`, audit via `audit08.py`, verify standalone checkpoint reload (`--checkpoint`), compare every stage (`train`, `dev`, `confirm`, `test`, `shift`, `diag`) and `fit.npz` SHA-256 against Windows `RESULTS.md`.
2. **Independent Isaac Sim 5.1 dry empty weighing-boat policy (`isaac/`)**: free-contact tabletop rigid weighing-boat transfer with existing `FR3 v2 + Revo 2 right hand + under-proto01` camera (zero attachment/weld/teleport, zero runtime oracle), both nominal single-width and unseen-width variable-width evaluations with paired fixed-finger controls reusing the learned arm trajectory, full `score08.py` / `audit08.py` checks, and autonomous rollout video.
3. **Optional independent second policy check (`door/`)**: only after the weighing-boat evaluation completes cleanly, run a separate standalone policy check on BCE224 door opening (independent camera features, checkpoint, and door-opening metrics; never chained with boat transfer).
4. **Final report (`report.md`)**: separate MuJoCo and Isaac Sim findings, local `Primitive(checkpoint)` loading instructions, cross-engine differences, and failure evidence.
