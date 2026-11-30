# Multiplane studio, phase 1: cadence, motion lock, layer trials

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Put the owner's 3-4 episodes/week cadence in place and ship the motion lock. Then build and trial the
layer split (ours, Qwen-Image-Layered, See-through) on real scenes, so stages A+B can be planned from measured facts.

**Architecture:** The orchestrator gets a minimum gap between episode starts. The motion lock (already written,
uncommitted, on Kaggle trial `test5_`) ships after frame inspection. A new module `spike/layers.py` splits a picture
into depth-ordered RGBA layers over a filled backplate and composes them with per-layer offsets. It runs in the
`cozy-engine-test` kernel on real scenes next to two throwaway trial scripts for the external models. Nothing in this
plan changes what production renders, except the motion lock.

**Tech Stack:** Python 3, numpy, OpenCV, torch (T4, fp16), the engine kernel's loaded models (Mask2Former ADE,
depth-anything, LaMa via `lama_fill`, FLUX.2 klein via `FLAME_EDIT`), diffusers (Qwen-Image-Layered), See-through repo.

**Spec:** `docs/superpowers/specs/2026-11-30-multiplane-studio-design.md`

## Global Constraints

- T4 only (16 GB, fp16, no bf16); models in NF4/fp16; nothing paid.
- Media and state only on Drive; the VPS runs code only (/opt/studio). Trials write `testN_*` files that are deleted after inspection.
- Licences must allow a monetised YouTube channel. If unclear, ask the owner before use.
- No melting, bending, ghost of a painted thing, visible seam or hole; no physically wrong motion.
- An episode never stalls because of a new stage: every new stage falls back to today's engine.
- Recomposition QA (spec): composed at zero offset vs the picture, mean abs < 1.5/255, max local (15 px blur) < 8/255.
- Cadence (owner, 30 Nov 2026): 3-4 full-quality episodes a week, so a new episode starts at most every 2 days.
- Repo files are LF; commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Reports to the owner are in Bengali, with samples on Drive `Studio/samples`, and only after frames have been inspected.

## Review Focus

- A picture with no figure and almost no depth (a flat wall or a sky): `split_layers` returns one layer equal to the picture and composes back exactly. (Task 3 test `test_flat_picture_one_layer`.)
- A figure touching the frame edge: the backplate under it is filled up to the border, with no black or transparent strip after an offset. (Task 3 test `test_edge_figure_backplate_filled`.)
- A near layer covering most of the frame (a close-up): offsets never reveal a transparent edge; `compose` clamps them to the layer's margin. (Task 3 test `test_offsets_clamped_to_margin`.)
- A held or stalled older episode (ep006, ep007 are `held`): the gap rule reads the newest `bd_date` of all episodes, held ones included. (Task 1 test `gap counts held episodes`.)
- A trial run must never touch production: trials use only `cozy-engine-test` and the `testN_` tag. (Tasks 3-5 verification steps check the kernel id and the file prefix.)

---

### Task 1: Cadence, 3-4 episodes a week

**Files:**
- Modify: `pipeline/orchestrate.py:16-55` (constant and `should_start`, docstring line 3)
- Test: `tests/test_orchestrator.py` (append cases)

**Interfaces:**
- Produces: `GAP_DAYS = 2` in `pipeline/orchestrate.py`; `should_start(st) -> bool` keeps its signature.

- [ ] **Step 1: Write the failing tests** (append to `tests/test_orchestrator.py`, using `o.bd_now` patched to a fixed `datetime(2026, 12, 2, 15, tzinfo=o.BD)`):
  - `last start yesterday waits`: newest `bd_date` "2026-12-01", previous episode `done` set: `should_start` is False.
  - `two days later starts`: newest `bd_date` "2026-11-30", done: True.
  - `before 14:00 waits`: newest "2026-11-30", now 13:00: False.
  - `gap counts held episodes`: ep006 `bd_date` "2026-12-01" with `vision` held, current ep009 done "2026-11-29": False.
- [ ] **Step 2: Run** `python tests/test_orchestrator.py`. Expected: AssertionError on `last start yesterday waits`.
- [ ] **Step 3: Implement** `GAP_DAYS = 2`. In `should_start`, replace the "same bd_date today" check with "days since the newest `bd_date` over all episodes < GAP_DAYS → False". Update the module docstring: "One new episode every 2 days (3-4 a week, the owner's choice: full quality within the free GPU hours)".
- [ ] **Step 4: Run** `python tests/test_orchestrator.py`. Expected: `ALL ORCHESTRATOR TESTS PASSED`.
- [ ] **Step 5: Commit** "One episode every two days: 3-4 a week at full quality, within the free GPU hours". Deploy with `sh deploy/deploy.sh`; confirm `systemctl is-active studio-orchestrator` is `active` and `grep GAP_DAYS /opt/studio/pipeline/orchestrate.py` matches.

### Task 2: Ship the motion lock

**Files:**
- Modify (already edited, uncommitted): `spike/engine_main.py`, `spike/kaggle_fx/fx.py`, `spike/scene_understand.py`
- Test: `tests/test_motion_lock.py` (create)

**Interfaces:**
- Consumes: `is_alive(r) -> bool`, `box_mask(box, dev, feather=8) -> Tensor[OH,OW]`, `motion_lock(desc, rigid_box, solid, dev) -> Tensor[OH,OW]` in `spike/engine_main.py`; `A["solid"]` from `analyse`.

- [ ] **Step 1: Write the tests** in `tests/test_motion_lock.py` (CPU, `sys.path` to `spike`):
  - `is_alive`: False for "thylacine mount", "taxidermy thylacine", "stuffed bear", "a deer head trophy", {"label": "thylacine", "can_move": True, "alive": False}, and {"label": "cat", "can_move": False}; True for "sheep", "mountain goat", "dog" with `can_move` True.
  - `motion_lock`: a `can_move` False "radiator" box is > 0.99 at its centre; a `can_move` True "coat" (fabric) box inside a `can_move` False "man" box is < 0.01 at the coat's centre; a `can_move` False "outside smoke" with material `cloud` is not locked (< 0.01); a `solid` mask square is locked > 0.99 inside, < 0.01 at 20 px outside.
- [ ] **Step 2: Run** `python tests/test_motion_lock.py`. Expected: `ALL MOTION LOCK TESTS PASSED`. The code already exists, so these pin it and should pass. If one fails, fix the code, not the test.
- [ ] **Step 3: Inspect trial `test5_`** (ep009 scenes 047, 050, 001, 028, 015, 019, 055, 057) once background task `bv6b0qo1c` reports. Download `test5_render__*.mp4` and the kernel log. Pass when:
  - every `motion QA` rigid value is < 0.6;
  - zoomed frame strips show 047's window bars and walls still, 050's radiator still, and no breathing thylacine (001);
  - smoke still moves over the sky in 015 and 057, grass and clouds move in 055, and the fire in 019 is redrawn.
- [ ] **Step 4: Commit** "Nothing solid moves, whatever an effect computes: the motion lock" (the three spike files and the test). Deploy; confirm `grep -c motion_lock /opt/studio/spike/engine_main.py` ≥ 2. Trash `test5_*` on ep009's Drive folder and confirm 0 remain.

### Task 3: Our layer split (`spike/layers.py`) and its Kaggle trial

**Files:**
- Create: `spike/layers.py`
- Modify: `spike/kaggle_fx/fx.py` (`analyse`: add `A["figures"]` = person|animal, blur 0)
- Modify: `pipeline/kernels.py` (engine module list: add `layers.py` before `engine_main.py`; `_body`: when `args["layers_trial"]` is true, call `layers_trial(...)` instead of `render_shot` for each scene)
- Test: `tests/test_layers.py` (create; synthetic images, CPU)

**Interfaces:**
- Produces:
  - `@dataclass Layer: rgba: np.ndarray (H,W,4 uint8, full frame, 64 px transparent-safe margin handled by compose); depth: float (0 far..1 near); name: str`
  - `split_layers(master_u8, depth, figures, sky, fill, max_bands=3) -> tuple[np.ndarray, list[Layer]]`: the filled backplate (H,W,3 uint8) and the layers back to front. `fill(img_u8, hole_u8) -> img_u8` is injected (LaMa on Kaggle, a blur-fill stub in tests).
  - `compose(back, layers, offsets) -> np.ndarray`: offsets are a list of (dx, dy) px per layer, clamped to ±`MARGIN` = 24 px.
  - `recompose_error(master_u8, back, layers) -> tuple[float, float]`: (mean abs /255, max of 15 px-blurred abs /255).
  - `layers_trial(name, cfg, analyse, dev, OUT, ffmpeg) -> None`: writes `{OUT}/{name}_layer_k.png`, `{OUT}/{name}_back.png`, `{OUT}/{name}_parallax.mp4` (6 s, push-in, nearest layer moving 12 px) and prints `[name] layers: n=… err=(mean, max) secs=…`.

- [ ] **Step 1: Write the failing tests** in `tests/test_layers.py`:
  - `test_recompose_exact`: a synthetic 3-band picture (sky top, a grey box mid, a red figure front) recomposes with mean < 1.5/255 and max < 8/255.
  - `test_flat_picture_one_layer`: a uniform-depth picture with no figure gives 1 layer, error ≈ 0.
  - `test_edge_figure_backplate_filled`: a figure touching the right edge; the backplate has no pixel with alpha-hole value left under the figure (stub fill marks holes; assert none remain).
  - `test_offsets_clamped_to_margin`: an offset of (100, 0) on a full-frame near layer gives an output with no transparent or black column (min over the frame > 0 for a bright picture).
  - `test_layers_back_to_front`: depths are non-decreasing in the returned order.
- [ ] **Step 2: Run** `python tests/test_layers.py`. Expected: ImportError on `layers`.
- [ ] **Step 3: Implement** `spike/layers.py`:
  - Depth bands: split `depth` (excluding sky and figures) into up to `max_bands` bands by quantiles. A band under 3% of the frame merges into its neighbour.
  - Each figure component (> 0.5% of the frame) is its own layer at its median depth.
  - Sky is the backmost layer when present.
  - Alpha: hard mask, dilated 2 px, feathered 2 px.
  - Backplate: the picture with every non-back layer's area filled by `fill`, filling from the nearest layer back.
- [ ] **Step 4: Run** `python tests/test_layers.py`. Expected: `ALL LAYER TESTS PASSED`.
- [ ] **Step 5: Kaggle trial.** Push `cozy-engine-test` with args `{"scenes": [...], "tag": "test6_", "layers_trial": true}` on 4 ep008 scenes (022 fireplace, 041 lighthouse, 017 two lanterns, 006 burner) and 4 ep009 scenes (047, 050, 055, 001). Confirm the pushed metadata id is `mdnuruddinriaz/cozy-engine-test`. Download `test6_*`. Pass when:
  - each log line shows `err` within the spec thresholds;
  - each backplate has no visible smear where a figure stood (zoomed crop inspected);
  - parallax clips show no seam, hole or halo at layer edges (frame strips at 0 s, 3 s, 6 s, zoomed on every figure edge).
  Record seconds per scene.
- [ ] **Step 6: Commit** "Layers: a picture split into depth-ordered cards over a filled backplate (trial only)". Trash `test6_*` after recording results.

### Task 4: Qwen-Image-Layered trial (throwaway)

**Files:**
- Create (scratchpad, not the repo): `push_test7.py`, which builds a `cozy-engine-test` kernel from BOOT + pip (`diffusers` with `QwenImageLayeredPipeline`, `gguf` or `bitsandbytes`) and a script that decomposes the same 8 pictures.

- [ ] **Step 1:** Read the model card's licence (Apache-2.0 expected) and its inference example. Choose the 4-bit variant that loads on a T4 in fp16 (NF4 via bitsandbytes first, GGUF Q4 if NF4 fails).
- [ ] **Step 2:** Push with tag `test7_`; per scene, write the RGBA layers and print `[name] qil: n=… secs=… vram_peak=…`. On load or fp16 failure (NaN/black output), record the error and stop: the result is "not usable on T4".
- [ ] **Step 3:** Inspect against Task 3's outputs on the same scenes: layer cleanliness (figure edges, hair), backplate quality, recompose error, seconds per scene. Write the comparison as a short table into the spec under "Trial results". Trash `test7_*`.

### Task 5: See-through trial for characters (throwaway)

- [ ] **Step 1:** Read the See-through repo's licence and its weights' licence. If either forbids commercial use or is unclear, stop and ask the owner in Bengali (licence risk is theirs to accept). Record the answer in the spec.
- [ ] **Step 2:** If allowed, push `cozy-engine-test` with tag `test8_` running See-through (NF4, 1024 px) on character crops from ep009 scenes 001, 047 and ep008 scenes 006, 022 (crop = figure mask bbox + 15%). Print `[name] seethrough: layers=… secs=… vram_peak=…`; save the layers.
- [ ] **Step 3:** Inspect: are eyes, hair and clothes separate and clean on this watercolour anime style? Can a closed-eye frame be made by hiding or redrawing just the eye layer? Add to the spec's "Trial results". Trash `test8_*`.

### Task 6: Decide and report

- [ ] **Step 1:** In the spec's "Trial results", choose the scene-layer method and whether See-through is used, with the measured seconds per episode against the budget (about 4 episodes x (6 h + new stages) ≤ 30 h/week).
- [ ] **Step 2:** Upload 2-3 short parallax samples (from the chosen method) to Drive `Studio/samples`. Tell the owner in Bengali what was tried, what was chosen and why, with the links.
- [ ] **Step 3:** Commit the spec update. Write the phase 2 plan (stages A+B in production behind a switch, then E, then C) with this skill.
