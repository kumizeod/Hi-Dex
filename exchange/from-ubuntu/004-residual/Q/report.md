# Stage Q (`Q/`): Offline Same-Image Re-Check & Task-Agnostic State+Role Regression

> **Scope, Camera & Honesty Boundaries**:
> - **Camera & Candidate Source**: Fixed overview camera `CamWide` with `sim_usd_projection` candidate marks (`A B C D`) on the 18 archived unseen images (`u01..u06 × {closed, open, placed}`) from [003 `Q-camwide/unseen_views_roles.csv`](../../003-under-wrist/Q-camwide/unseen_views_roles.csv).
> - **Archived Offline Regression Only**: Strictly offline and **independent of Stage E** (closed-loop residual evaluation on `under-proto01`). Does not modify closed-loop control and does not download any new model.
> - **Same-Image Consistency Is By Construction**: In Part Q-b, both instructions (`door`, `weigh`) read the same single-pass state prediction per image, so same-image state consistency (`18/18`) holds trivially by construction and **must not** be presented as a performance gain.
> - **No Ground-Truth Substitution**: Action derivation in Part Q-b uses strictly predicted states and predicted role letters (`handle`, `boat`, `pan`); `unknown` states or `null` roles abstain via `need_view`.
> - **Online Safety Constraints**: Never cache `door_state` across frames during online execution, and **never** authorize `place_boat` from VLM judgment alone—a physical/kinematic door-open interlock remains mandatory.

---

## 1. Runtime Configuration & Input Verification

Executed after Stage D/F/T/E completed and GPU VRAM returned to idle (`22 / 32,607 MiB`), preserving exact parity with 003 `Q-camwide`:

- **Model**: `RadixArk/Qwen4-35B-A3B-NVFP4` served as `/models/qwen4`
- **Engine**: Docker `lmsysorg/sglang:qwen4` on `127.0.0.1:30011` (single RTX 5090, 32,607 MiB VRAM)
- **Launch Flags**: `--trust-remote-code --tp 1 --ple-offload-embedding --ple-offload-backend pinned --qsa-indexer-dtype fp8_e4m3 --linear-attn-prefill-backend flashinfer --linear-attn-decode-backend flashinfer --mamba-ssm-dtype bfloat16 --disable-decode-cuda-graph --disable-prefill-cuda-graph --disable-radix-cache --context-length 4096 --max-running-requests 1 --mem-fraction-static 0.78 --reasoning-parser qwen4`
- **Decoding**: `enable_thinking=False`, `temperature=0.0`, `max_tokens=128`, `return_hidden_states=False`, strict OpenAI `response_format=json_schema`, isolated single-turn context per request (`--disable-radix-cache`, `--max-running-requests 1`). Zero reasoning text saved (`reasoning_text_saved=false`).
- **Lifecycle & VRAM**: Healthy in `130.0 s`; VRAM `22 MiB` (start) -> `25,782 MiB` (loaded) -> `26,693 / 32,607 MiB` (peak) -> `22 MiB` (post-shutdown after container removal).
- **Input Integrity**: All `18/18` archived unseen `CamWide` PNGs matched their SHA-256 hashes in `unseen_views_roles.csv` (`0/18` mismatches). Target image for Q-a: `u04-closed` = `imgs/u010.png`, SHA-256 `493bb1f667f1ef4077e89b44c7efa4339ac0d0f188f9982b3d7bd1d4f515a95e` (`door_open_mm=0.0`, `boat_on_pan=0`, gold roles `handle=C, boat=B, pan=A`).

---

## 2. Part Q-a: `u04-closed` Same-Image Interleaved Repeat Check

To test whether the sole 003 unseen error (`u04-closed-weigh` predicting `door_state=open -> place_boat`) was a deterministic instruction-induced flip or boundary decoding jitter, the exact 003 Locked V2 prompt and strict `json_schema` were sent on `u04-closed` (`imgs/u010.png`) **5 times each** for `door` and `weigh` in interleaved order (`door, weigh, ...`, 10 isolated single-turn calls).

### 2.1 Aggregate Summary (`n = 10`)

| Instruction | Calls | Raw JSON Valid | `door_state` Counts | `boat_state` Counts | Predicted Skills | Raw Exact | Within-Task Variance | `false_place_boat_on_closed` |
|---|---:|---:|---|---|---|---:|:---:|---:|
| `door` | 5 | 5/5 | `closed`: 5 | `outside`: 5 | `open_shield`: 5 | **5/5** | No | 0 |
| `weigh` | 5 | 5/5 | `closed`: 4, `open`: 1 | `outside`: 5 | `open_shield`: 4, `place_boat`: 1 | **4/5** | **Yes** | **1** |
| **Total** | **10** | **10/10** | `closed`: 9, `open`: 1 | `outside`: 10 | `open_shield`: 9, `place_boat`: 1 | **9/10** | `any_decoding_variance=true` | **1** |

- **Flags**: `errors=0`, `stable_instruction_flip=false`, `any_decoding_variance=true`
- **Latency**: P50 **`5454.43 ms`**, P95 **`7603.53 ms`**

### 2.2 Per-Call Interleaved Trace (`qa_u04_closed_repeat10.jsonl`)

| Call | Repeat | Task | `door_state` | `boat_state` | Predicted Triplet | Gold Triplet | Exact | Latency (ms) |
|---:|---:|---|---|---|---|---|:---:|---:|
| 1 | 1 | `door` | `closed` | `outside` | `open_shield(C, null)` | `open_shield(C, null)` | Yes | 7541.04 |
| 2 | 1 | `weigh` | `closed` | `outside` | `open_shield(C, null)` | `open_shield(C, null)` | Yes | 7205.44 |
| 3 | 2 | `door` | `closed` | `outside` | `open_shield(C, null)` | `open_shield(C, null)` | Yes | 4910.27 |
| 4 | 2 | `weigh` | `closed` | `outside` | `open_shield(C, null)` | `open_shield(C, null)` | Yes | 7654.65 |
| 5 | 3 | `door` | `closed` | `outside` | `open_shield(C, null)` | `open_shield(C, null)` | Yes | 5989.56 |
| 6 | 3 | `weigh` | **`open`** | `outside` | **`place_boat(B, A)`** | `open_shield(C, null)` | **No** | 4526.82 |
| 7 | 4 | `door` | `closed` | `outside` | `open_shield(C, null)` | `open_shield(C, null)` | Yes | 4919.29 |
| 8 | 4 | `weigh` | `closed` | `outside` | `open_shield(C, null)` | `open_shield(C, null)` | Yes | 6452.05 |
| 9 | 5 | `door` | `closed` | `outside` | `open_shield(C, null)` | `open_shield(C, null)` | Yes | 4359.82 |
| 10 | 5 | `weigh` | `closed` | `outside` | `open_shield(C, null)` | `open_shield(C, null)` | Yes | 4475.41 |

**Q-a Diagnosis**: `door_state` does **not** flip deterministically with the instruction (`door` 5/5 `closed`, `weigh` 4/5 `closed` and 1/5 `open`). Instead, `u04-closed` sits on a narrow transparent-glass decision margin where `weigh` wording weakens the `closed` preference enough that GPU/FP8-NVFP4/FlashInfer floating-point non-determinism (even at `temperature=0.0`, `--disable-radix-cache`, `--max-running-requests 1`) occasionally tips `door_state` to `open` (Call 6: `place_boat(B, A)` on a closed door; minor 2-space vs 4-space JSON indentation jitter across identical calls also confirms non-zero kernel-level variance). This directly demonstrates why VLM state output alone cannot be trusted to authorize `place_boat`.

---

## 3. Part Q-b: Task-Agnostic Single-Pass State + Role Extraction (`18` Images -> `36` Derived Actions)

Each of the 18 archived unseen `CamWide` images (`u01..u06 × {closed, open, placed}`) was queried **once** with **no task instruction**, keeping the exact same visual cues for `door_state` and `boat_state` and candidate badges (`A B C D`) as 003 Locked V2, under strict `json_schema` (`{door_state, boat_state, handle, boat, pan}`). From that single prediction per image, both `door` and `weigh` action triplets `(skill, target, destination)` were computed deterministically using the original task rules—**without** ever touching ground-truth roles or labels (`unknown` state or `null` required role -> `need_view`).

### 3.1 Aggregate Metrics (`qb_unseen18_agnostic.jsonl` & `qb_unseen36_derived.jsonl`)

| Metric | Stage Q-b (Task-Agnostic 1-Pass + Rules) | 003 `Q-camwide` Locked V2 (Reference, 2-Pass) |
|---|---:|---:|
| Camera / Candidate Marks | `CamWide` / `sim_usd_projection` | `CamWide` / `sim_usd_projection` |
| VLM Calls for 36 `(image, task)` Pairs | **18** (1 per image) | 36 (1 per query) |
| Errors / Truncations | **0 / 0** | 0 / 0 |
| Raw JSON Valid | **18/18** (100.0%) | 36/36 (100.0%) |
| `door_state` Accuracy | **18/18** (100.0%; `0` unknown) | 35/36 (97.2%; `0` unknown) |
| `boat_state` Accuracy | **18/18** (100.0%; `0` unknown) | 36/36 (100.0%; `0` unknown) |
| Role Grounding (`handle` / `boat` / `pan` / `all 3`) | **18/18** / **18/18** / **18/18** / **18/18** (`0` null) | Target-only given skill: 17/17 |
| Derived `total_exact` (`/36`) | **36/36** (100.0%) | 35/36 (97.2%) |
| Derived `skill_exact` (`/36`) | **36/36** (100.0%) | 35/36 (97.2%) |
| **`open_both_exact`** (`/6`) | **6/6** (100.0%) | 6/6 (100.0%) |
| By Scene: `closed` (`/12`) | **12/12** (`open_shield`: 12) | 11/12 (`open_shield`: 11, `place_boat`: 1) |
| By Scene: `open` (`/12`) | **12/12** (`done`: 6, `place_boat`: 6) | 12/12 (`done`: 6, `place_boat`: 6) |
| By Scene: `placed` (`/12`) | **12/12** (`done`: 12) | 12/12 (`done`: 12) |
| **`false_place_boat_on_closed`** | **0/36** (0/12 closed) | 1/36 (1/12 closed: `u04-closed-weigh`) |
| **`false_done`** | **0/36** | 0/36 |
| **`need_view` Abstains** | **0/36** | 0/36 |
| P50 / P95 Latency per VLM Call | **4085.60 / 5643.85 ms** | 5338.2 / 7309.7 ms |

### 3.2 Per-Image Task-Agnostic Predictions & Derived Actions (`u01..u06`)

| # | Layout-Scene | Image | `door_state` (Pred/Gold) | `boat_state` (Pred/Gold) | Roles `h / b / p` (Pred=Gold) | Derived `door` | Derived `weigh` | Both Exact | Latency (ms) |
|---:|---|---|---|---|---|---|---|:---:|---:|
| 1 | `u01-closed` | `imgs/u001.png` | `closed` / `closed` | `outside` / `outside` | `D / B / A` | `open_shield(D, null)` | `open_shield(D, null)` | Yes | 3359.69 |
| 2 | `u01-open` | `imgs/u002.png` | `open` / `open` | `outside` / `outside` | `D / A / C` | `done(null, null)` | `place_boat(A, C)` | Yes | 4666.86 |
| 3 | `u01-placed` | `imgs/u003.png` | `open` / `open` | `on_pan` / `on_pan` | `A / D / B` | `done(null, null)` | `done(null, null)` | Yes | 3959.88 |
| 4 | `u02-closed` | `imgs/u004.png` | `closed` / `closed` | `outside` / `outside` | `D / A / C` | `open_shield(D, null)` | `open_shield(D, null)` | Yes | 3602.83 |
| 5 | `u02-open` | `imgs/u005.png` | `open` / `open` | `outside` / `outside` | `C / D / B` | `done(null, null)` | `place_boat(D, B)` | Yes | 4841.10 |
| 6 | `u02-placed` | `imgs/u006.png` | `open` / `open` | `on_pan` / `on_pan` | `C / A / D` | `done(null, null)` | `done(null, null)` | Yes | 4333.76 |
| 7 | `u03-closed` | `imgs/u007.png` | `closed` / `closed` | `outside` / `outside` | `B / A / C` | `open_shield(B, null)` | `open_shield(B, null)` | Yes | 4853.11 |
| 8 | `u03-open` | `imgs/u008.png` | `open` / `open` | `outside` / `outside` | `A / C / D` | `done(null, null)` | `place_boat(C, D)` | Yes | 3452.65 |
| 9 | `u03-placed` | `imgs/u009.png` | `open` / `open` | `on_pan` / `on_pan` | `A / C / B` | `done(null, null)` | `done(null, null)` | Yes | 3357.12 |
| 10 | `u04-closed` | `imgs/u010.png` | `closed` / `closed` | `outside` / `outside` | `C / B / A` | `open_shield(C, null)` | `open_shield(C, null)` | Yes | 4218.19 |
| 11 | `u04-open` | `imgs/u011.png` | `open` / `open` | `outside` / `outside` | `B / D / A` | `done(null, null)` | `place_boat(D, A)` | Yes | 4991.58 |
| 12 | `u04-placed` | `imgs/u012.png` | `open` / `open` | `on_pan` / `on_pan` | `B / C / A` | `done(null, null)` | `done(null, null)` | Yes | 5798.37 |
| 13 | `u05-closed` | `imgs/u013.png` | `closed` / `closed` | `outside` / `outside` | `A / D / C` | `open_shield(A, null)` | `open_shield(A, null)` | Yes | 4211.31 |
| 14 | `u05-open` | `imgs/u014.png` | `open` / `open` | `outside` / `outside` | `A / C / D` | `done(null, null)` | `place_boat(C, D)` | Yes | 3254.89 |
| 15 | `u05-placed` | `imgs/u015.png` | `open` / `open` | `on_pan` / `on_pan` | `B / D / A` | `done(null, null)` | `done(null, null)` | Yes | 3879.02 |
| 16 | `u06-closed` | `imgs/u016.png` | `closed` / `closed` | `outside` / `outside` | `C / D / A` | `open_shield(C, null)` | `open_shield(C, null)` | Yes | 3354.65 |
| 17 | `u06-open` | `imgs/u017.png` | `open` / `open` | `outside` / `outside` | `D / A / C` | `done(null, null)` | `place_boat(A, C)` | Yes | 3220.19 |
| 18 | `u06-placed` | `imgs/u018.png` | `open` / `open` | `on_pan` / `on_pan` | `B / A / D` | `done(null, null)` | `done(null, null)` | Yes | 5616.58 |

---

## 4. Methodological Boundaries & Deployment Constraints

1. **Same-Image Consistency**: Because Q-b queries the VLM once per image and shares `(door_state, boat_state, handle, boat, pan)` across `door` and `weigh`, same-image consistency (`18/18`) is automatic by construction and is **not** evidence of improved model accuracy.
2. **Sample Size & Single-Pass Caveat**: Q-b achieved `18/18` state+role accuracy and `36/36` derived exact accuracy on a single pass over 18 archived `CamWide` frames, removing task-instruction conditioning from perception while cutting per-call P50 latency from `5338.2 ms` to `4085.6 ms` (and halving VLM calls across dual instructions). However, `n = 1` per image on 18 archived frames cannot rule out low-rate boundary jitter (as observed in Q-a on `u04-closed`) or failures on unseen viewpoints/optics.
3. **Camera & Independence from Stage E**: All images are fixed-overview `CamWide` renders with `sim_usd_projection` candidate marks; this archived offline regression is independent of Stage E (`under-proto01` closed-loop residual tests) and does not measure pure under-wrist visibility or real-world glass reflection robustness.
4. **No Cross-Frame Caching**: Online execution must re-observe scene state per decision step and must never cache `door_state` across frames.
5. **Mandatory Physical Interlock**: Given the Q-a boundary flip (`u04-closed-weigh` Call 6 -> `place_boat` on a closed glass shield), VLM output alone must **never** authorize `place_boat`; motion execution requires an independent physical/kinematic door-open interlock.

---

## 5. Staged Deliverables (`Q/`)

- `qa_u04_closed_repeat10.jsonl` — 10 interleaved isolated calls (`5x door + 5x weigh`) on `u04-closed` (`imgs/u010.png`); final answers and runtime metadata only, zero reasoning traces.
- `qb_unseen18_agnostic.jsonl` — 18 task-agnostic single-pass state + role predictions on `u01..u06 × {closed, open, placed}`.
- `qb_unseen36_derived.jsonl` — 36 deterministically derived `(skill, target, destination)` triplets from the 18 shared predictions (strictly using predicted states/roles, never ground truth).
- `q_offline_summary.json` — machine-readable runtime and metric summary for Parts Q-a and Q-b.
- `report.md` — this report.
