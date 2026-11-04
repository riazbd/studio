# Story Factory Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a hands-off, $0 system that makes and publishes one anime-style story Short a day and one 8–12 min long
video a week.

**Architecture:**
- A Python orchestrator on the VPS runs a resumable state machine per video and calls three services: free APIs for
  text (Gemini, with Cloudflare LLM as backup), Cloudflare FLUX.2 klein for Shorts keyframes, and a Modal app for all
  GPU and heavy work (keyframes for long videos, Wan 2.2 motion, Qwen3-TTS narration, ACE-Step music, the FFmpeg cut).
- It uploads through the YouTube Data API and reports to Telegram.
- Every external call goes through a thin client, so the tests run without the network.

**Tech Stack:**
- Python 3.12, pytest, requests, Pillow, numpy.
- The Modal SDK (profile `riaznur96`).
- On Modal: Wan2GP at commit `6479db36…`, Qwen3-TTS, ACE-Step 1.5 at `ca1e85fe…`, openai-whisper, FFmpeg.
- google-api-python-client and google-auth-oauthlib.
- systemd.

**Spec:** `docs/specs/2026-11-04-shorts-factory-design.md` (Story Factory design v2). Proven spike code lives in
`spike/modal_spike.py`, `spike/modal_v2.py`, `spike/cf_keys.py`, `spike/plan_v3.json`. Port from it, don't reinvent.

## Global Constraints

- **Money:** $0 spend. The Modal ledger stops new GPU work at 80% of $30 a month. The Cloudflare ledger stops at
  9,000 neurons a day (resets 00:00 UTC). Never add a paid API.
- **No manual step:** nothing runs daily by hand. One-time setup is a documented CLI command.
- **Milo & Luna:** never read, import or touch `/opt/milo-luna`. A separate Linux user `story`, `/opt/story-factory`,
  separate systemd units `story-producer.service` and `story-tick.timer`.
- **systemd limits:** `Nice=19`, `IOSchedulingClass=idle`, `CPUQuota=100%`, `MemoryMax=2G`.
- **Outputs:** Shorts at 1080×1920 and long videos at 1920×1080, both 30 fps, H.264 + AAC, loudness −14 LUFS.
- **Shorts:** 40–60 s and 90–130 words, with a new beat every 2–3 s.
- **Long:** 8–12 min and 1,100–1,600 words in 3–5 chapters, with beats of 4–8 s. About 35% of beats get motion; the
  rest get a pan.
- **Captions:** Poppins SemiBold 54 px, white with a blurred shadow, y = 0.64·H, 1–3 words per chunk. On for Shorts,
  off for long videos.
- **Narrator:** Qwen3-TTS, designed once from the "cinematic" description in `spike/modal_v2.py:NARRATORS`, stored as
  `/models/narrator/ref.wav` + `ref.txt`, then cloned for every sentence with 0.28 s gaps.
- **Motion:** `i2v_2_2_Enhanced_Lightning_v2`, 4 steps, guidance 1.0, rife2, frames = 4n+1 clamped to [41, 81].
- **Cut timing:** stretch at most 1.25×, freeze at most 0.3 s, otherwise extend the clip.
- **Schedule:** a Short daily at 23:00 UTC and the long video on Saturdays at 15:00 UTC. Buffer 2 Shorts and 1 long.
- **Secrets:** only in `/opt/story-factory/.env` (mode 600) and locally in `story-factory/.env` (gitignored).

## Review Focus

- **A Modal call dies mid-video:** the video resumes from its last finished step on the next run. Nothing is
  regenerated or double-billed. Test in Task 1 (`test_resume_skips_done_steps`).
- **The LLM returns beats whose words don't add up to the narration:** the plan is rejected and the LLM retried, never
  cut with a missing or invented line. Test in Task 2 (`test_plan_rejected_when_words_mismatch`).
- **The Cloudflare daily budget runs out halfway through a Short's keyframes:** generation waits for the reset or
  falls back to Modal. It never sends a request it knows will be refused. Test in Task 3
  (`test_cf_budget_exhausted_falls_back`).
- **A beat's narration is longer than its clip can cover:** the clip is re-rendered longer, never frozen for more than
  0.3 s. This was a real spike bug. Test in Task 4 (`test_timeline_never_freezes_long`).
- **The YouTube upload fails or the token expires:** the video stays "ready", gets retried, and Telegram is told. The
  video is never marked published. Test in Task 6 (`test_upload_failure_keeps_ready`).

---

### Task 1: Repo, config, ledgers, video state

**Files:**
- Create: `story-factory/pyproject.toml`, `story-factory/.gitignore`, `story-factory/sf/config.py`,
  `story-factory/sf/ledger.py`, `story-factory/sf/state.py`
- Test: `story-factory/tests/test_ledger.py`, `story-factory/tests/test_state.py`

**Interfaces:**
- Produces:
  - `config.load(path=".env") -> Config`, a frozen dataclass with these fields: `modal_profile`, `cf_account`,
    `cf_token`, `gemini_key`, `telegram_token`, `telegram_chat`, `data_dir: Path`, `monthly_modal_usd=30.0`,
    `modal_stop_frac=0.8`, `cf_daily_neurons=9000`.
  - `Ledger(path)` with:
    - `spend_modal(usd, note)`
    - `modal_left() -> float` (resets on calendar month UTC)
    - `spend_cf(neurons)`
    - `cf_left() -> int` (resets at 00:00 UTC)
    - `can_modal(usd_estimate) -> bool`
    - `can_cf(neurons) -> bool`
  - `Video` dataclass with `id`, `kind ("short"|"long")`, `status`, `steps: dict[str, dict]`, `created`.
  - `VideoStore(dir)` with `new(kind) -> Video`, `save(v)`, `get(id)`, `all()`, and `mark(v, step, **result)`.
  - Steps run in the order `STEPS = ["story", "script", "cast", "keys", "motion", "voice", "music", "cut", "meta",
    "upload"]`.

- [ ] **Step 1:** Create the repo with `git init` in `story-factory/` and a pyproject declaring pytest. `.gitignore`
  covers `.env`, `data/`, `__pycache__`, `*.mp4`, `*.wav`, `*.png`.
- [ ] **Step 2: Write failing tests**
  - `test_modal_month_reset`: spend 10 in October; `modal_left()` in November is 24.0, which is 30·0.8.
  - `test_cf_day_reset`: spend 8,900 today; `can_cf(200)` is False; tomorrow `can_cf(200)` is True.
  - `test_resume_skips_done_steps`: after `mark(v, "keys", files=[...])`, `next_step(v) == "motion"`, and a reloaded
    store returns the same.
- [ ] **Step 3:** Run `pytest -q`. Expect FAIL (imports missing).
- [ ] **Step 4: Implement**
  - `config.py`, `ledger.py` and `state.py`. Ledger and state are JSON files written atomically: write a tmp file,
    then `os.replace`.
  - Add `next_step(v) -> str | None` to `state.py`.
- [ ] **Step 5:** Run `pytest -q`. Expect PASS. Commit: `feat: config, ledgers, resumable video state`.

### Task 2: Text brain (story picker, script, beat plan)

**Files:**
- Create: `sf/llm.py`, `sf/story.py`, `sf/script.py`, `sf/prompts/` (story, script_short, script_long, beats,
  factcheck, meta)
- Test: `tests/test_script.py`, `tests/test_story.py`

**Interfaces:**
- Consumes: `Config` and `Ledger`.
- Produces:
  - `llm.complete(prompt: str, *, json_schema: dict | None = None, image_paths: list[Path] = ()) -> str | dict`.
    Gemini Flash first, then Cloudflare `@cf/meta/llama-4-scout-17b-16e-instruct` on 429/5xx. It counts CF neurons in
    the ledger.
  - `story.pick(kind, store) -> dict` returns `{title, summary, true_story: bool, family, teaser_of: str | None}`.
    It dedupes against `store.all()` titles by normalized token overlap ≥ 0.6, then an LLM "same story?" check. It
    picks from:
    - an LLM brainstorm;
    - `story.outliers()`: a daily YouTube Data API `search.list` for high-view animated or anime story videos,
      cached, with titles turned into story ideas. It uses the Cloud project's API key.
    - a teaser of the current long story for 1–2 Shorts each week.
  - `script.write(story, kind) -> Script`. `Script` has `narration`, `cast: dict[name, desc]`, and
    `beats: list[Beat]`.
  - `Beat` has `id`, `words`, `cast: list[str]`, `image`, `motion`, `animate: bool`, `framing ("close"|"medium"|"wide")`.
  - Beat-plan JSON uses the same field names as `spike/plan_v3.json`.
- **Prompt rules (from the spec's §4.2):**
  - Shorts are 90–130 words; long videos are 1,100–1,600 words in 3–5 chapters.
  - The hook comes in the first sentence.
  - Every true-story claim goes through a factcheck pass.
  - Motion prompts say what stays unchanged.
  - No figurative verbs in image or motion prompts.
  - People-free beats use `style_env`.

- [ ] **Step 1: Write failing tests (fake `llm.complete`)**
  - `test_plan_rejected_when_words_mismatch`: beats whose joined words ≠ narration (whitespace and case normalized)
    raise `PlanError`, and `write` retries up to 3 times.
  - `test_short_word_bounds`: narration of 80 or 140 words is rejected.
  - `test_variety_rule`: three consecutive `close` beats sharing a cast member are rejected.
  - `test_figurative_words_flagged`: "cracks spider across" in a motion prompt is rejected. The banned list includes
    spider, snake, bleed and explode when used as metaphors, and it is checked by a separate LLM lint prompt. The
    test fakes that lint.
  - `test_long_animate_fraction`: 25–45% of long-video beats have `animate=True`.
  - `test_story_dedupe`: "Hachiko the loyal dog" is rejected when "The Dog Who Waited 10 Years (Hachiko)" exists.
- [ ] **Step 2:** Run `pytest tests/test_script.py tests/test_story.py -q`. Expect FAIL.
- [ ] **Step 3:** Implement the modules. The style strings (`style`, `style_env`) come from `spike/plan_v3.json`, and
  `sf/prompts/` holds the prompt templates.
- [ ] **Step 4:** Run the tests. Expect PASS.
- [ ] **Step 5:** Run a live smoke test, `python -m sf.script --kind short --dry` (real Gemini). It prints a valid
  plan. Commit: `feat: story picker, script and beat plan`.

### Task 3: Keyframes and cast references

**Files:**
- Create: `sf/keys.py`, `sf/cf_image.py`
- Test: `tests/test_keys.py`

**Interfaces:**
- Consumes: `Script`, `Ledger`, `llm.complete` (vision QA), and the Modal `keyframes_modal` from Task 4.
- Produces:
  - `cf_image.generate(prompt, seed, refs: list[Path], w=768, h=1344) -> bytes`. It posts multipart to
    `@cf/black-forest-labs/flux-2-klein-4b`, sending refs as `input_image_<i>` JPEGs at 512×896. Before the call it
    checks `ledger.can_cf(est)` (est = 150 neurons until it is measured), then records the spend.
  - `keys.cast_refs(script, video_dir) -> dict[name, Path]`. These are head-and-shoulders crops: people 12–88% wide
    and the top 45%, animals the top 55%.
  - `keys.make(script, video_dir, kind) -> dict[beat_id, Path]`. Two candidates per beat, chosen by vision QA, with up
    to 2 regenerations. Long videos are 16:9 (1344×768) and go to Modal.

- [ ] **Step 1: Write failing tests (mock `requests.post`)**
  - `test_refs_sent_as_multipart`: a beat with cast `["hachi"]` sends exactly one `input_image_0`.
  - `test_cf_budget_exhausted_falls_back`: with `cf_left()=100`, the Modal fallback is called and `requests.post` is
    not.
  - `test_flagged_output_retries_with_softened_prompt`: a CF 400 "flagged" triggers one retry with the cast labels
    replaced by plain descriptions. A second flag goes to the Modal fallback.
  - `test_people_free_beat_uses_env_style`: `cast=[]` and no "hand" in the image prompt means the prompt ends with
    `style_env`.
- [ ] **Step 2:** Run. Expect FAIL.
- [ ] **Step 3:** Implement by porting `spike/cf_keys.py`. QA asks the vision LLM for JSON
  `{score 0-10, problems: [..]}` per candidate. The keeper must score at least 6.
- [ ] **Step 4:** Run. Expect PASS. Commit: `feat: keyframes with cast references and QA`.

### Task 4: Modal app (motion, narration, music, cut)

**Files:**
- Create: `sf/modal_app.py` (images and functions), `sf/timeline.py` (pure timing math), `sf/render_local.py`
  (client wrappers)
- Test: `tests/test_timeline.py`

**Interfaces:**
- Produces Modal functions, all with the volume `sf-models` at `/models`:
  - `keyframes_modal(prompts: list[dict]) -> dict[str, bytes]`: FLUX.1-schnell bf16 on L40S.
  - `motion(tasks, images, profile="3") -> {clips, gen_s, total_s}`: ported from `spike/modal_spike.py`. It takes
    an `upscaler: "general"|"anime"` parameter, where anime is `realesr-animevideov3`, SRVGG with convs=16.
  - `narrate(text) -> bytes`: designs the narrator only if `/models/narrator/ref.wav` is missing, then clones per
    sentence.
  - `music(caption, duration, seed) -> bytes`: ported from `spike/modal_v2.py` with the diffusers==0.37.0 re-pin.
  - `cut(plan, clips, keys, narration, music, kind) -> {video, beats, seconds}`.
- Produces in `timeline.py`:
  - `frames_for(seconds) -> int`: 4n+1 in [41, 81] at 16 fps, before rife.
  - `beat_windows(words: list[dict], beat_word_counts: list[int], total: float) -> list[tuple[float, float]]`.
  - `frame_index(local_t, clip_len, window) -> int | None`, where None means the beat needs a longer clip.
  - `chunk_captions(words) -> list[(start, end, text)]`.
  - `pan_path(seconds, framing) -> list[(scale, cx, cy)]`, a slow Ken Burns for non-animated beats.
- `render_local.py` wraps each call: it estimates the cost (L40S $/s × measured seconds), checks `ledger.can_modal`,
  calls `.remote`, and records the actual seconds.

- [ ] **Step 1: Write failing tests**
  - `test_frames_for`: `frames_for(2.0)=41`, `frames_for(3.2)=53`, `frames_for(9)=81`, and every result satisfies
    `(f-1)%4==0`.
  - `test_beat_windows_scale`: 10 whisper words against plan counts [4, 6] gives the second window starting at word
    4's start minus 0.05.
  - `test_timeline_never_freezes_long`: a 4.0 s window with a 2.5 s clip gives a stretch of 1.25 (3.125 s), so
    `frame_index` returns None for t > 3.425.
  - `test_chunk_captions`: chunks break at 3 words, at `.,?!`, or past 16 characters.
- [ ] **Step 2:** Run. Expect FAIL.
- [ ] **Step 3:** Implement `timeline.py` and `modal_app.py`, ported from the spike files. The cut uses `timeline`.
  For long videos the cut uses 1920×1080, 0.4 s dissolves at chapter boundaries, pans for `animate=False`, no
  captions, and one music track per chapter crossfaded over 2 s. The orchestrator answers a `None` from `frame_index` by re-rendering that beat with
  `frames_for(window+0.3)`.
- [ ] **Step 4:** Run `pytest tests/test_timeline.py -q`. Expect PASS.
- [ ] **Step 5:** Run a live check, `modal run sf/modal_app.py::smoke`. It renders the Hachiko plan
  (`spike/plan_v3.json` + `spike/out3/keys`) end to end. Expect an MP4 of 40–60 s with no window frozen for more than
  0.3 s. Commit: `feat: modal render app`.

### Task 5: Quality push (spec §5)

**Files:**
- Create: `sf/ab.py`, `docs/quality-results.md`

**Interfaces:**
- Consumes: `motion`, `keyframes_modal` and `cut` from Task 4.
- Produces: `ab.run(test_name) -> Path` (a side-by-side sheet or a pair of MP4s), plus a results table in
  `docs/quality-results.md` with the cost per clip and the verdict.

- [ ] **Step 1:** Upscaler. Re-render 3 Hachiko beats with `upscaler="anime"` and compare frame sheets against
  general.
- [ ] **Step 2:** Resolution. Render the same 3 beats with Wan at `720x1280`. Record the cost and look.
- [ ] **Step 3:** Keyframe model. Test FLUX.2 dev / Qwen-Image on Modal against CF klein 4B on 4 prompts, scored for
  painterly quality and cast match.
- [ ] **Step 4:** Foley. Pick an open video-to-audio model whose weights allow commercial use (check the license
  file). Add ambient sound to the Hachiko cut. If no suitable license exists, record "skipped".
- [ ] **Step 5:** Write the verdicts. Change the defaults in `modal_app.py` for each winner. Send the owner the
  before/after MP4 paths for taste calls. Commit: `perf: adopt quality-test winners`.

### Task 6: Packaging and publishing

**Files:**
- Create: `sf/meta.py`, `sf/thumb.py`, `sf/youtube.py`, `sf/telegram.py`
- Test: `tests/test_publish.py`

**Interfaces:**
- Produces:
  - `meta.write(script, kind) -> {title ≤ 70 chars, description, tags}`. Shorts get `#shorts`. A teaser Short gets
    "Full story on the channel".
  - `thumb.make(key_path, words) -> Path`: 1280×720, with 2–4 uppercase words.
  - `youtube.auth_cli()`: a one-time local OAuth that saves `token.json`.
  - `youtube.upload(path, meta, publish_at: datetime | None, thumbnail: Path | None) -> video_id`. It does a
    resumable upload with `containsSyntheticMedia=True` and `selfDeclaredMadeForKids=False`.
  - `telegram.send(text)`.

- [ ] **Step 1: Write failing tests (mock the googleapiclient build)**
  - `test_upload_failure_keeps_ready`: an HttpError 500 leaves the status at "ready" and sends Telegram once.
  - `test_unaudited_private_note`: config `audited=False` means `privacyStatus="private"`, and the Telegram message
    contains the Studio link.
  - `test_title_length`: a title is truncated at a word boundary to 70 characters or fewer.
- [ ] **Step 2:** Run. Expect FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run. Expect PASS. Commit: `feat: metadata, thumbnail, youtube, telegram`.

### Task 7: Orchestrator, schedule, deployment

**Files:**
- Create: `sf/producer.py`, `sf/tick.py`, `sf/__main__.py` (CLI), `deploy/story-producer.service`,
  `deploy/story-tick.service`, `deploy/story-tick.timer`, `deploy/deploy.sh`, `docs/SETUP.md`
- Test: `tests/test_producer.py`

**Interfaces:**
- Consumes: everything above.
- Produces:
  - `producer.run_once(store, ledger) -> str`. It fills the buffer: if the long buffer is below 1 and the ledger
    allows ~$2.0, it advances a long video. Otherwise, if the Shorts buffer is below 2, it advances a Short. It does
    one step per call, so it is resumable.
  - `tick.run(now)`: publishes when due (Short 23:00 UTC daily, long Saturday 15:00 UTC), sends a daily summary at
    16:00 UTC, and cleans work files 7 days after upload.
  - The CLI: `python -m sf produce|tick|auth|status|smoke`.

- [ ] **Step 1: Write failing tests**
  - `test_long_first_when_budget`: an empty buffer with $20 left chooses long.
  - `test_waits_when_budget_low`: $1 left means no Modal step; the status says `waiting for credit reset`.
  - `test_publish_slots`: Friday 23:05 UTC publishes a Short. Saturday 15:05 publishes the long video and the Short
    at 23:00.
- [ ] **Step 2:** Run. Expect FAIL.
- [ ] **Step 3:** Implement. The producer service loops `run_once` with a 60 s sleep when idle. The timer runs tick
  every 10 min.
- [ ] **Step 4:** Run. Expect PASS.
- [ ] **Step 5: Deploy**
  - `deploy.sh` rsyncs to `/opt/story-factory` over SSH (paramiko helper).
  - It creates the user `story` and a venv, installs the units with the Global Constraints limits, and copies
    `.env`.
  - Check with `systemctl status story-producer` (active) and `python -m sf status`.
- [ ] **Step 6:** Write `docs/SETUP.md` in Bengali, with the owner's one-time steps: the Cloud project, Gemini key,
  YouTube API, OAuth client, audit form, Brand channel, `python -m sf auth` and the Telegram bot.
- [ ] **Step 7:** Commit: `feat: producer, scheduler, deployment`.
