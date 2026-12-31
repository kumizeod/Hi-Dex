# Run 008 — Ubuntu MuJoCo Replication & Diagnostics

This report covers **MuJoCo 3.3.7 on Ubuntu Linux (`MUJOCO_GL=egl`) only**. Isaac Sim 5.1 results are kept strictly separate in `../isaac/`.

## Environment & Reproducibility

- **Source commit**: `763148d322f8ee34e8acd15c40b7b099512222e5` (`SHA256SUMS`: 28/28 OK)
- **Python / packages**: Python `3.11.18`, `numpy==2.2.6`, `scipy==1.16.0`, `mujoco==3.3.7`
- **Renderer / BLAS**: `MUJOCO_GL=egl`, `OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`
- **External collision assets (`assets08.py`)**: 27/27 files verified by SHA-256
- **Unit tests (`python -B -m unittest test_primitive08`)**: 6/6 OK
- **Command run**: `python -B run008.py <local_dir> --assets <local_assets> --jobs 2 --diagnostics` (wall time `1m 59s`)
- **Audit (`audit08.py <local_dir>/v2 train dev confirm test shift diag`)**: `verified traces 239`, `0` forbidden ticks, `0` policy waits across all 239 episodes
- **Local checkpoint (`fit.npz`, kept local only)**: `53,750` bytes
  - Ubuntu EGL SHA-256: `89ce48baeb770f013b8ab10c2836078c271872aa2df85bdca1e673540fdff445`
  - Windows reference SHA-256: `739d6bb35c64f34538a2df96c39680985bba4b74dd67d07118b5928636aa30d0`
  - Note: byte-level zip/EGL/OpenBLAS archive hash differs across OS/GL backends while physical rollout outcomes match Windows to `<= 0.002 mm` (max `0.010 mm` on tight-pinch release jitter).

## Standalone Checkpoint Reload Verification

Running `python -B run008.py <fresh_dir> --assets <local_assets> --checkpoint <local_dir>/v2/fit.npz` (42 mm unseen width, offset `[-1, 1, 0]`):

- `lift`: `true`, `carry`: `true`, `release`: `true`, `clean`: `true`, `success`: `true`, `dual_seen_in_air`: `true`
- `final_error_mm`: `0.538 mm`, `max_bottom_mm`: `49.80 mm`, `peak_point_normal_N`: `4.07 N`, `peak_tilt_deg`: `0.78 deg`
- `forbidden_ticks`: `0`, `waits`: `0`, `dual_frames`: `84`, `reset_ms`: `1.06 ms`, `step_p95_ms`: `0.018 ms`

## Ubuntu vs Windows Summary (All 6 Stages, 239 Traces)

| Stage | Mode | Ubuntu Success | Ubuntu Mean Err (mm) | Ubuntu Mean Peak Force (N) | Windows Mean Err (mm) | Windows Mean Peak Force (N) | Max Row Err Diff (mm) | Max Row Force Diff (N) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `train` | `expert` | 35/35 | 0.487 | 3.99 | 0.487 | 3.99 | 0.00119 | 0.00224 |
| `dev` | `learned` | 4/4 | 0.637 | 4.18 | 0.637 | 4.17 | 0.00011 | 0.06362 |
| `dev` | `nominal` | 2/4 | 29.489 | 3.08 | 29.489 | 3.08 | 0.00000 | 0.00001 |
| `dev` | `tight` | 4/4 | 0.924 | 10.81 | 0.924 | 10.81 | 0.00158 | 0.02546 |
| `confirm` | `learned` | 16/16 | 0.564 | 4.10 | 0.564 | 4.10 | 0.00033 | 0.00003 |
| `confirm` | `nominal` | 12/16 | 15.527 | 3.98 | 15.527 | 3.98 | 0.00036 | 0.00112 |
| `confirm` | `tight` | 16/16 | 1.139 | 11.78 | 1.138 | 11.78 | 0.01019 | 0.00878 |
| `test` | `learned` | 16/16 | 0.669 | 4.07 | 0.669 | 4.07 | 0.00002 | 0.00000 |
| `test` | `nominal` | 11/16 | 15.905 | 4.37 | 15.905 | 4.37 | 0.00025 | 0.00584 |
| `test` | `tight` | 16/16 | 1.280 | 12.23 | 1.280 | 12.23 | 0.00542 | 0.00845 |
| `shift` | `learned` | 16/16 | 6.166 | 4.41 | 6.166 | 4.41 | 0.00000 | 0.00000 |
| `shift` | `nominal` | 12/16 | 19.510 | 3.99 | 19.510 | 3.99 | 0.00000 | 0.00000 |
| `shift` | `tight` | 16/16 | 6.118 | 11.76 | 6.118 | 11.76 | 0.00012 | 0.00000 |
| `diag` | `camera` (+5 mm Y) | 16/16 | 6.100 | 4.43 | 6.100 | 4.43 | 0.00000 | 0.00000 |
| `diag` | `friction` (`0.5`) | 16/16 | 0.586 | 4.10 | 0.586 | 4.10 | 0.00043 | 0.00000 |
| `diag` | `fixed48` | 16/16 | 1.002 | 7.97 | 1.002 | 7.97 | 0.00196 | 0.00250 |

## Key Confirmation Findings

1. **Full quantitative replication**: Every pass/fail count (`16/16` learned, `12/16` nominal, `16/16` tight on `confirm`; `16/16`, `11/16`, `16/16` on `test`), mean placement error, and mean peak contact normal force replicates the Windows reference to three decimal places (`<= 0.010 mm` worst-case single-row difference across 239 traces).
2. **Shift attribution confirmed**: The `+5 mm` camera mount shift (`diag camera`: `6.100 mm`) accounts for nearly the entire `shift` error (`6.166 mm`), while reducing contact friction alone (`diag friction`: `0.586 mm`) barely affects placement accuracy (`+0.022 mm` vs `confirm learned` `0.564 mm`).
3. **Adaptive closure advantage confirmed**: On `confirm`, `learned` achieves `16/16` with `4.10 N` mean peak normal force (`max 4.62 N`) vs `nominal` failing `4/16` narrow (`42 mm`) trays and `tight` applying `11.78 N` (`max 19.13 N`, `2.87×` learned) and `fixed48` applying `7.97 N` (`max 15.88 N`).

## Files in This Folder

- [summary.json](summary.json): machine-readable Ubuntu vs Windows comparison across all 6 stages
- [v2_train.csv](v2_train.csv), [v2_dev.csv](v2_dev.csv), [v2_confirm.csv](v2_confirm.csv), [v2_test.csv](v2_test.csv), [v2_shift.csv](v2_shift.csv), [v2_diag.csv](v2_diag.csv): sanitized per-episode logs (no `.npz` weights or raw traces committed)
