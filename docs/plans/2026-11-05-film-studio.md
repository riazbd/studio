# Film Studio Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn Story Factory from "one AI Short a day" into a weekly hand-painted film studio (10-14 min film +
two Shorts cut from it) with a writers' room, consistent cast and places, sound design, parallax camera, film
polish, an automatic director's review and better packaging.

**Architecture:** The film is the existing `long` kind with more steps; derived Shorts are normal Shorts whose
script comes from a film segment. New pure-Python logic (prompts, validation, mixing, warps, mapping) is unit
tested; Modal and LLM calls stay behind the existing `render_local` / `llm` seams and are faked in tests.

**Tech Stack:** Python 3.12, Modal (L40S), FLUX.2 klein 4B, Wan 2.2 (Wan2GP), Qwen3-TTS, ACE-Step 1.5,
Depth Anything V2 Small (Apache-2.0), Gemini (text, vision, video via Files API), Sonniss GDC bundles, ffmpeg,
OpenCV, pytest.

**Spec:** `docs/specs/2026-11-05-film-studio-design.md`

## Global Constraints

- $0 spend: Modal free credit through the ledger only; Cloudflare free tier; Gemini free tier.
- Only permissive / commercially usable models and assets (Depth Anything V2 **Small** only; Sonniss license).
- Never read or touch `/opt/milo-luna`. VPS work runs with Nice=19 / idle IO; downloads are rate-limited.
- Uploads stay held until `SF_AUDITED=1`.
- Film narration 1,400-1,900 words; chapters 3-5 plus host prologue and epilogue.
- At most 35% of film beats animated with Wan; the rest get parallax.
- Brand font Cinzel for title cards and thumbnails; captions keep Poppins.
- Every step stays resumable and idempotent (re-running a step after a crash must not double-bill or duplicate).

## Review Focus

1. A film whose story has no Wikipedia source (legend): the bible and fact checks must not invent citations.
2. An LLM reply that drops a storyboard field (no `camera`, unknown `location`): defaults, not a crash.
3. A director review timestamp outside the film or inside the bumper/end screen: mapped to no beat, ignored.
4. SFX index with no match for a cue: the scene gets no ambience, the mix still renders.
5. Derived Short segment at the very start or end of the film (prologue/epilogue): excluded from segments.

---

### Task 1: Writers' room (bible, series, outline, draft, critic)

**Files:** Modify `sf/story.py`, `sf/script.py`; create prompts `bible.txt`, `outline.txt`, `critic.txt`,
`revise.txt`; rewrite `script_long.txt`. Tests `tests/test_writers_room.py`.

**Interfaces:**
- Produces: `story.pick` returns `series` ("true" | "legend") for long; consecutive films alternate.
- Produces: `script.write(story, "long")` runs bible → outline → draft → critic/revise (≤2 rounds) and returns a
  Script with `bible: dict`, `critic: dict` (last scores), `chapters` including `"Prologue"` first and
  `"Epilogue"` last. `WORDS["long"] = (1400, 1900)`.
- Produces: `script.critic_ok(scores: dict) -> bool` (every rubric item ≥ 8).

- [ ] Tests: `test_series_alternates` (last film legend → next pick forced true, via prompt `series` value and
  filter), `test_critic_revises_until_ok` (fake critic returns 6 then 9 → one revise call),
  `test_critic_stops_after_two_rounds_keeps_best`, `test_film_has_prologue_and_epilogue`.
- [ ] Implement; run `pytest tests/test_writers_room.py -q` → PASS; full suite green; commit.

### Task 2: Storyboard fields, host and locations

**Files:** Modify `sf/script.py` (Beat, Script, `_beats_from`, `_check_beats`), `sf/prompts/beats.txt`.
Tests `tests/test_storyboard.py`.

**Interfaces:**
- `Beat` gains `location: str = ""`, `expression: str = ""`, `camera: str = "parallax"`, `ambience: str = ""`,
  `sfx: str = ""`. `CAMERAS = {"static","push_in","pull_out","pan_left","pan_right","parallax"}`; unknown →
  `"parallax"`; unknown location → `""`.
- `Script` gains `locations: dict[str, dict]` (key → {"desc"}). `KEEPER = {"desc": ..., "label": "the old storyteller"}`
  and location `hill` are always present in film scripts; prologue/epilogue beats must include `keeper`.
- `MAX_ANIMATE_FILM = 0.35`; `_balance_animate` targets 30% for films.

- [ ] Tests: `test_unknown_camera_defaults_to_parallax`, `test_unknown_location_cleared`,
  `test_prologue_beats_use_keeper`, `test_old_script_json_still_loads` (dict without new keys).
- [ ] Implement; tests PASS; suite green; commit.

### Task 3: Location references and stricter keyframe QA

**Files:** Modify `sf/keys.py`, `sf/prompts/qa_keys.txt`, `sf/producer.py` (`step_cast`). Tests `tests/test_keys_refs.py`.

**Interfaces:**
- `keys.location_refs(sc, video_dir) -> dict[str, Path]` (cached in `cast_lib` by desc hash, wide establishing
  shot, no people, 1344x768).
- `beat_prompt(sc, b, refs, loc_refs)` appends the location reference as an extra input image and says
  "the place looks like reference image N"; includes `expression`.
- `qa_keys` rubric adds: duplicates of one character, wrong species/breed, expression mismatch, wrong place.
- `step_cast` returns `{"refs": ..., "locations": ...}`; `step_keys` passes both.

- [ ] Tests: `test_beat_prompt_adds_location_ref_and_expression`, `test_location_refs_cached`.
- [ ] Implement; PASS; suite green; commit.

### Task 4: Sonniss sound library

**Files:** Create `sf/sfx.py`, `tests/test_sfx.py`.

**Interfaces:**
- `sfx.tags(filename: str) -> list[str]` (lower-case words from UCS-style names, category prefix expanded:
  AMB→ambience, WTR→water, WTHR→weather, ANML→animal, FOLY→foley, FIRE, BELL...).
- `sfx.search(index: list[dict], query: str, k=12) -> list[dict]` (token overlap score, ambience preferred for
  `kind="bed"`).
- `python -m sf.sfx build` (VPS): downloads chosen bundle parts with `curl --limit-rate 15M`, extracts only files
  whose tags hit the keep-list, converts to 48 kHz stereo FLAC ≤ 90 s, writes `data/sfx/index.json`, deletes zips.

- [ ] Tests: `test_tags_from_ucs_name`, `test_search_ranks_by_overlap`, `test_search_no_match_empty`.
- [ ] Implement; PASS; run build on VPS in background; commit.

### Task 5: Sound step and mixer

**Files:** Modify `sf/state.py` (STEPS gets `sound` after `music`), `sf/producer.py` (`step_sound`),
`sf/cutter.py` (`mix_audio`), create `sf/prompts/sound.txt`. Tests `tests/test_sound.py`.

**Interfaces:**
- `step_sound` (films only; Shorts record `{"skipped": True}`): per scene (run of beats with one location) an
  ambience bed, per beat an optional spot effect, chosen by the LLM from `sfx.search` candidates; files uploaded
  to `sfx/` in the work volume; returns `{"beds": [{"file","start","end"}], "spots": [{"file","at"}]}` and the
  cut reads `sound.json`.
- `cutter.duck(voice, sr, depth=0.55) -> np.ndarray` gain envelope (1 when silent, 1-depth under speech, 150 ms
  attack, 400 ms release). Music and beds are multiplied by it. Beds start 0.5 s before their scene (J-cut).

- [ ] Tests: `test_duck_lowers_under_speech`, `test_bed_leads_scene_by_half_second`,
  `test_missing_sound_json_mixes_like_before`.
- [ ] Implement; PASS; suite green; commit.

### Task 6: Parallax camera

**Files:** Modify `sf/modal_app.py` (`depth` function on klein_image), `sf/render_local.py` (`depth`),
`sf/producer.py` (`step_motion` also requests depth for still beats), `sf/cutter.py` (`parallax_maps`,
`BeatSource`). Tests `tests/test_parallax.py`.

**Interfaces:**
- Modal `depth(vid, keys: list[str])` writes `depth/<bid>.png` (uint16) with Depth Anything V2 Small.
- `cutter.parallax_maps(depth: np.ndarray, t: float, amp: float, direction: int) -> (map_x, map_y)`; near pixels
  move up to `amp` (fraction of width) more than far ones; a 1.06 base zoom hides edges.
- `BeatSource` uses parallax when `camera == "parallax"` and a depth map exists; else the existing pan;
  `push_in`/`pull_out`/`pan_*` map to deterministic pan paths.

- [ ] Tests: `test_parallax_far_pixels_move_less`, `test_parallax_zero_at_t0_except_zoom`,
  `test_camera_pan_left_moves_left`.
- [ ] Implement; PASS; deploy Modal; commit.

### Task 7: Film polish (bumper, chapter cards, end screen)

**Files:** Modify `sf/modal_app.py` (cut_image: Cinzel font, `brand/` dir), `sf/cutter.py`. Tests
`tests/test_polish.py`.

**Interfaces:**
- Films: `BUMPER = 2.5` s logo + name on dusk background before the narration (audio offset by BUMPER),
  chapter titles overlaid in Cinzel for 3.5 s from each chapter start (fade 0.6 s), `END = 20` s end screen
  after the narration (last keyframe, slow push, darkened to 55%, "...and the light fades." for the first 4 s).
- `cutter.timeline_offsets(kind) -> (lead, tail)`; review mapping uses it.

- [ ] Tests: `test_film_total_includes_bumper_and_end`, `test_chapter_card_alpha_fades`,
  `test_short_has_no_bumper`.
- [ ] Implement; PASS; commit.

### Task 8: Director's review

**Files:** Create `sf/review.py`, `sf/prompts/review.txt`; modify `sf/state.py` (STEPS: `review` after `cut`),
`sf/producer.py` (`step_cut` keeps the work dir for films; `step_review`). Tests `tests/test_review.py`.

**Interfaces:**
- `review.gemini_watch(path: Path, prompt: str) -> dict` (Files API upload, poll, generateContent; QuotaExhausted
  on 429).
- `review.beats_at(problems, windows, lead) -> list[str]` (mm:ss ranges → beat ids, out-of-range ignored).
- `review.auto_checks(path) -> dict` (ffmpeg blackdetect / freezedetect, duration).
- `step_review`: watch; if flagged beats and not redone: re-render ≤8 (keys with new seed + note, motion for
  animated, depth), recut, watch again; record scores; `visuals < 6 or story < 6` → raise so the video is
  retried/dropped with a Telegram report; cleanup the work dir at the end.

- [ ] Tests: `test_beats_at_maps_timestamps`, `test_beats_at_ignores_bumper_and_end`, `test_review_redo_once`.
- [ ] Implement; PASS; suite green; commit.

### Task 9: Packaging

**Files:** Modify `sf/meta.py`, `sf/thumb.py`, `sf/prompts/meta.txt`, `sf/producer.py` (`step_meta`), create
`sf/prompts/keyart.txt`, `sf/prompts/pick_thumb.txt`. Tests `tests/test_packaging.py`.

**Interfaces:**
- `meta.write` returns `titles` (3 options) and picks `title` via critic score; description adds chapters,
  `Sources:` (Wikipedia URL from the story), AI disclosure.
- Films: key art = 3 renders from an LLM-written key-art prompt with cast refs; Gemini picks by small-size
  legibility; `thumb.make(..., font="cinzel")`.

- [ ] Tests: `test_description_lists_sources`, `test_best_title_chosen`, `test_thumb_uses_cinzel`.
- [ ] Implement; PASS; commit.

### Task 10: Derived Shorts and schedule

**Files:** Modify `sf/story.py` (`_teaser` → `segment_short`), `sf/script.py` (`from_segment`),
`sf/producer.py` (`_choose`, `BUFFER`, budget), `sf/tick.py` (slots). Tests in `tests/test_producer.py`,
`tests/test_story.py`.

**Interfaces:**
- `story.segment_short(store) -> dict | None`: the newest film with a script and fewer than 2 derived Shorts;
  LLM picks a 35-55 s run of beats (by word count at 2.6 words/s) outside prologue/epilogue, not overlapping the
  film's other Short; returns `{"title", "teaser_of", "segment": [i, j], ...}`.
- `script.from_segment(film: Script, i, j) -> Script` (kind short, narration = those beats' words, re-beated for
  Shorts with the same cast and locations).
- Shorts never start without a film to cut from. `BUFFER = {"long": 1, "short": 2}`; Short slots Sunday and
  Wednesday 23:00 UTC; film Saturday 15:00 UTC; Shorts end with a 2 s card "Full story on the channel".

- [ ] Tests: `test_no_short_without_film`, `test_segment_excludes_prologue_epilogue`,
  `test_second_segment_does_not_overlap`, `test_short_slots_sunday_wednesday`.
- [ ] Implement; PASS; suite green; commit.

### Task 11: End-to-end film and deploy

- [ ] `modal deploy sf/modal_app.py`; run one film end to end locally against Modal (`python -m sf smoke long`
  extended to all steps), watch the review output and the final file, fix what it shows.
- [ ] Deploy to the VPS, restart, confirm the producer starts a film; update `docs/SETUP.md` and memory.
