# Pilot: P0 gates and visuals v2 (first minute of Black Wednesday) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remake the first ~60 s of the Black Wednesday film so that it passes the research's P0 gates, and render it for the owner to judge.

**Architecture:**
- **Script.** New code-checked script gates go into the existing `script._hard` retry loop.
- **Voice.** The voice step moves to Gemini 3.8's own request shape, with paragraph turns and a short style string, plus a pitch/pace drift check.
- **Shot planner.** It plans 3–5 s "states": a base picture that is on the subject, with overlays (labels, charts, headline clippings). It replaces `pace()`, which padded every long shot with generic stock (the cause of 65% stock in the first film).
- **Rendering.** `reel.html` gains `archive`, `portrait` and `paper` bases and an overlay layer. Footage plays forward only.
- **Pilot runner.** A `pilot` CLI command runs the whole chain on a prefix of the script, in its own folder, so production state is never touched.

**Tech Stack:** Python 3.12, headless Chromium (Playwright) frame-by-frame, ffmpeg, Gemini (text, TTS, vision), Wikimedia Commons API, Pixabay API, librosa (ISC licence) for pitch.

**Spec:**
- `docs/research/reports/অর্থনীতি ভিডিওর স্ক্রিপ্ট ভিজ্যুয়াল ও ভয়েস.md` (the "report"; its implementation list items are cited as R1…R30).
- `docs/superpowers/specs/2026-11-09-visuals-v2-design.md`.

Where they differ, the report wins: it is newer and measured.

## Progress

- Task 1 done (8d9cfc6).
- Task 2 done (266bda1).
  - Ruling: pace is asked for, not demanded. A slow take is read again with "speaking a bit faster", and the take nearest the band is kept, because a hard pace gate would stall the voice on quota.
  - Ruling: the band is 140–190 wpm (125–175 for chunks dense with numbers), widened to the measured range of the top channels.
  - Ruling: the style is "lively storyteller, brisk conversational pace", measured at 179 wpm.
  - Ruling: R24 text preparation (CAPS emphasis, `<short pause>`) is deferred.
- Task 3 done (0768265).
  - Ruling: the design tokens live in `reel.html`'s CSS rather than a separate `tokens.css`, because a single page is drawn.
  - Ruling: the `icons` overlay is deferred, because no icon set is vendored yet.
  - The `archive`, `portrait` and `paper` page kinds landed here, not in Task 4. Task 4 is now the asset side only.
- Task 4 done (7b791de). Commons archive and portrait shots, no share-alike; footage carries the story's place and never borrows.
- Task 5 done (a9a9edf). Planner v2.
- Task 6 done (a0ddcc7). One grade; the check measures pace.
- Task 7 done (361eb36). Pilot runner.
  - Ruling: the writer uses gemini-3.6-flash first, never a lesser model, and waits instead (cb17006). On the same prompt, 3.6 wrote 2,050 words; 3.8 wrote 231.
- First pilot (old 479-word script, 9 Nov) was not shown to the owner. About half was dark satellite map: 8 of 13 shots fell back to a map. Soros was mapped to New York. Pace was 7.7 changes a minute. There were no charts.
- Fixes after the first pilot (10 Nov, 339e32e, 9948aec, f99db31):
  - Ruling: maps are drawn from Natural Earth 10m (public domain) as SVG in the page, not MapLibre. MapLibre needs WebGL, which our GPU-less headless Chromium only fakes, and a frame-exact render matters more. The look follows R17: flat land and sea, the place's country lit amber, a 4–5 s flight in then a hold. Cost if wrong: no terrain or relief.
  - Ruling: a person with no free photo becomes a name card, never a map of "their" place.
  - Ruling: Commons searches return 40 results, and a failed search is retried with the plain entity name. "Bank of England building" found only BY-SA photos; "Bank of England" found free ones.
  - Ruling: the music is the owner's 12 Audio Library tracks, tagged once by Gemini listening (3 judged unfit). Effects are synthesised in numpy, so no licence risk. The mix is voice at −16 LUFS, music at −31 LUFS ducked by sidechain, then a two-pass loudnorm to −14 / TP −1.
  - Ruling: the planner asks for a beat every 7–11 words. `LONG_STATE` is 6 and `MAX_GAP` is 4.

## Global Constraints

**Script:**
- First sentence ≤20 words. It contains a place+date+named person/event, or a number that breaks an assumption, or a paradox (R1).
- First ~85 words: ≥2 numbers, ≥1 proper noun, ≥1 of but/yet/however. The central question within the first ~210 words. No greeting, channel name, "in this video" or definition in the first 30 s (R1).
- Main character named within the first 60 s (~170 words). Every chapter names at least one person from `beats.people` (R2).
- Ending: a verdict on who won and who lost. A callback to a key noun from the first paragraph. No "In summary / In conclusion / Ultimately / Time will tell". At most 2 sentences after the verdict (R4).
- AI-lint ban list: delve, tapestry, testament, pivotal, underscore(s), crucial, "Additionally", "not only … but also", "it's not just X, it's Y" (R5).

**Voice:**
- Model `gemini-3.8-flash-tts` only, never a fallback. Quota → wait (owner rule, R11).
- One request per paragraph, <1,500 characters. Style is empty or one short constant string. No "Audio Profile / Director's Notes". Never "quiet", "flat" or "careful" in style (R11).
- 150–180 WPM per chunk (130–150 in number-dense chunks) (R12).

**Visuals:**
- Median visual state 3–5 s. No still or clip held >20 s unless something changes inside it. No reversing, ping-pong or looping of clips (R8).
- Generic stock ≤15% of runtime, and never twice in a row (R7).
- A shot's place, person or organisation must match the entities of its sentence (R7).
- Charts have 2–5 items. A single value becomes a counter. One accent colour over grey. The title states the finding. Entrance 0.3–0.5 s `cubic-bezier(0,0,0.38,0.9)`, exit 0.2–0.3 s (R9).
- On-screen text sits inside the scene, never on a separate highlight card. Shown for at least max(1.5 s, chars/15 s), at most 7 s unless it is read with the voice (R10).
- Commons licences: allow PD / CC0 / CC BY only; avoid CC BY-SA (R22).
- Cut-outs only with BiRefNet (MIT). Parallax only with Depth Anything V2 Small (Apache 2.0). Never RMBG-2.0 or Base/Large (R23).

**Policy:**
- The narrator has no human name or credentials.
- No personal investment advice (R13).

**Project:**
- Free tools only.
- No Claude in the production line (owner rule).
- Code and docs in English. Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **A sentence whose person or place has no usable Commons photo** must fall back to a map of its place, or to a paper ground with a name label. It must never fall back to off-subject stock. Test in Task 4.
2. **A script that still fails a gate after `script.TRIES` drafts** must hold the film with the gate's reasons (`CheckFailed`). It must never ship. Test in Task 1.
3. **A drift check that rejects every take** must stop after `TRIES` and wait (`LLMError`). It must never loop forever or keep a bad take. Test in Task 2.
4. **A footage clip shorter than its state** must make the planner cut to the next visual. It must never reverse or hold a frozen frame. Test in Task 5.
5. **A chart with one value** must become a counter overlay. It must never be a one-bar chart. Test in Task 3.

---

### Task 1: Script gates (R1–R5)

**Files:**
- Create: `src/studio/writing/gates.py`
- Modify: `src/studio/writing/script.py` (`_hard`: append `gates.all_problems(draft)`)
- Test: `tests/writing/test_gates.py`

**Interfaces:**
- Produces: `gates.all_problems(draft: dict) -> list[str]`. Each item is a sentence telling the writer what to fix. `draft` has `beats` (dict) and `chapters[].sentences[].text`.
- Also produces `hook(draft)`, `characters(draft)`, `ending(draft)` and `lint(draft)`, each returning `-> list[str]`.

- [ ] **Step 1: Write failing tests**
  - `test_a_definition_opening_fails_and_a_dated_scene_passes`: "Black Wednesday was a financial crisis." gives ≥1 problem. "On 16 September 1992, Norman Lamont raised rates to 12%." passes `hook`.
  - `test_the_first_85_words_need_two_numbers_a_name_and_a_turn`.
  - `test_the_main_character_must_arrive_in_the_first_170_words`: with `beats.people="George Soros; Norman Lamont"`, Soros first appearing at word 1,500 → a problem naming Soros.
  - `test_a_recap_ending_fails_and_a_verdict_with_callback_passes`: "In summary, …" fails. An ending naming who won and who lost and reusing "Lamont" from the opening passes.
  - `test_ai_phrases_are_banned`: "This pivotal moment is a testament" gives 2 problems.
  - `test_a_script_that_keeps_failing_holds_the_film` (Review Focus 2): monkeypatch `llm.complete` to return a failing draft every time. `script.write` raises `CheckFailed` whose message contains the gate text.
- [ ] **Step 2: Run `pytest tests/writing/test_gates.py -q`.** Expected: FAIL (module missing).
- [ ] **Step 3: Implement `gates.py`.** Words are counted from the joined sentences. A "number" is any `\d`. A "proper noun" is a capitalised word not at a sentence start. "People" splits `beats.people` on `;` or `,` and matches each surname (last word). The callback compares capitalised words or nouns of ≥5 letters between the first chapter's first 3 sentences and the last chapter's last 3. Wire it into `_hard`.
- [ ] **Step 4: Run `pytest -q`.** Expected: all pass.
- [ ] **Step 5: Commit** with message "Script gates: hook, characters, ending and AI-phrase lint from the research".

### Task 2: Voice v2 (R11, R12, R24)

**Files:**
- Modify: `src/studio/providers/speech.py` (`synth`)
- Modify: `src/studio/production/voice.py` (`split`, `read_chunks`)
- Modify: `channels/why-here/channel.toml` (`[voice] direction` becomes `style`, one short line)
- Modify: `src/studio/core/channel.py` (`Voice.style`)
- Test: `tests/providers/test_speech.py`, `tests/production/test_voice.py`

**Interfaces:**
- Produces: `speech.synth(text: str, voice: Voice, models=None) -> tuple[bytes, str]`, with the same signature, and `speech.voice_print(wav: bytes) -> dict`, returning `{"f0": median Hz, "wpm": float}`.
- Produces: `voice.drifted(print_: dict, ref: dict, words: int) -> str | None`, returning the reason or `None`.

- [ ] **Step 1: Read the request shape.** Read https://aistudio.google.com/docs/speech-generation for 3.8 (`speech_metadata.style`, `speech_config`, endpoint). Make one live call with `style=""` and a 2-sentence text, and listen to it. Record the exact JSON in the test as `EXPECTED_BODY`.
- [ ] **Step 2: Write failing tests.**
  - `test_the_text_is_sent_verbatim_with_no_profile_header`: the body text equals the chunk, the style is `voice.style`, and "AUDIO PROFILE" appears nowhere.
  - `test_chunks_are_paragraphs_under_1500_characters`: `split` never produces >1,500 characters and never joins two chapters.
  - `test_a_take_whose_pitch_drifts_15_percent_is_read_again`.
  - `test_a_take_outside_150_to_180_wpm_is_read_again`.
  - `test_every_take_drifting_waits_instead_of_looping` (Review Focus 3): `read_chunks` raises `LLMError` after `TRIES`.
- [ ] **Step 3: Implement.**
  - `voice_print` uses `librosa.pyin` (fmin 60, fmax 300) for the median f0, and word count / duration for wpm.
  - The reference print is the first accepted chunk of the film, stored in `audio/vo/ref.json`.
  - Drift: |f0 − ref| / ref > 0.15 → drifted. wpm outside 150–180 → drifted, unless ≥3 digits per 40 words; those chunks allow 130–150.
- [ ] **Step 4: Run `pytest -q`.** Expected: all pass.
- [ ] **Step 5: Commit** with message "Voice v2: Gemini 3.8 request shape, paragraph turns, pitch and pace drift check".

### Task 3: Overlays and charts in the reel (R9, R10, R19)

**Files:**
- Modify: `src/studio/production/page/reel.html`
- Create: `src/studio/production/page/tokens.css` (palette, type, easing `cubic-bezier(0,0,0.38,0.9)`, durations)
- Test: `tests/production/test_pages.py` (parse), `tests/production/test_reel_overlays.py`

**Interfaces:**
- Consumes: shot dicts from Task 5:
  `{"kind": base, "start", "end", "overlays": [{"type": "label"|"chart"|"headline"|"counter"|"icons", "at": seconds, ...}]}`
- Produces: `window.seek(t)`, unchanged. Overlays draw over any base.
  - `label {text, at, place: "tl"|"bl"|"tr", style: "date"|"name"|"money"}`
  - `chart {title, unit, bars: [{label, value}] (2–5), at, accent_index}`
  - `counter {number, label, at}`
  - `headline {source, title, mark, at}`

- [ ] **Step 1: Write failing tests.** They render with Playwright at chosen t and check the DOM state through `page.evaluate`.
  - `test_a_label_is_hidden_before_its_word_and_fully_shown_0_4s_after`.
  - `test_chart_bars_reveal_one_per_second_after_at`.
  - `test_a_one_value_chart_is_drawn_as_a_counter` (Review Focus 5).
  - `test_no_scene_crossfades_except_chapter_dissolves`: opacity is 1 at `start+0.01` unless `s.dissolve`.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.**
  - Overlay drawers sit in a shared layer. The beige paper class applies only to the `paper` base.
  - The highlight sweep is timed to the words: `mark` reveals at the narration's word times, passed in as `s.words`.
  - Remove the per-scene `FADE` default. Hard cut by default, 0.75 s dissolve when `s.dissolve`.
- [ ] **Step 4: Run `pytest -q`.** Expected: all pass, page parses.
- [ ] **Step 5: Commit** with message "Reel: overlays (labels, charts, counters, headlines) over any picture; hard cuts".

### Task 4: On-subject pictures: archive and portrait bases (R7, R22)

**Files:**
- Modify: `src/studio/providers/commons.py` (`choose(pages, portrait=False)`: allow tall images when `portrait`; licence allow-list PD/CC0/CC BY; drop BY-SA)
- Modify: `src/studio/production/assets.py` (new `_archive(shot, i, folder)` and `_portrait(...)`; a vision check that the photo shows `shot["entity"]`)
- Modify: `src/studio/production/page/reel.html` (`archive` = graded photo with a slow pan; `portrait` = framed photo + name tag)
- Test: `tests/providers/test_commons.py`, `tests/production/test_assets.py`

**Interfaces:**
- Consumes: shot `{"kind": "archive"|"portrait", "entity": "George Soros", "search": "George Soros", "place": "London"}` from Task 5.
- Produces:
  - `assets` sets `shot["image"]` and `shot["credit"]`.
  - When nothing passes, it rewrites the shot to `{"kind": "map", "places": [shot["place"]]}` if a place exists, else to `{"kind": "paper", "overlays": [label(entity)]}`. It never falls back to `footage` (Review Focus 1).

- [ ] **Step 1: Write failing tests.**
  - `test_a_cc_by_sa_photo_is_not_chosen`.
  - `test_a_portrait_may_be_tall`.
  - `test_a_person_with_no_photo_becomes_a_map_of_their_place_never_stock`.
  - `test_the_credit_names_the_author_and_licence`.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.** Reuse `commons.find_all` and `download`, and `_shows(look, entity, judge)` for the vision check.
- [ ] **Step 4: Run `pytest -q`.** Expected: all pass.
- [ ] **Step 5: Commit** with message "Archive and portrait shots from Commons, licence-safe, never falling back to off-subject stock".

### Task 5: Shot planner v2 (R7, R8, R9, R10)

**Files:**
- Modify: `src/studio/production/shots.py`:
  - new `PROMPT`
  - `KINDS = ("archive","portrait","map","footage","paper")`
  - delete `pace()`
  - new `states(planned, times, words)`
  - new `problems_v2(plan, script)`
- Modify: `src/studio/production/page/reel.html` (`footage`: forward only, `i = min(f, n-1)+1`)
- Test: `tests/production/test_shots.py`

**Interfaces:**
- Consumes: `timing.sentence_times`; word times from `audio/words.json`.
- Produces: `shots.json` with `shots[]` as in Task 3.
  - Each footage shot carries `"place"`.
  - Each state lasts 3–7 s.
  - A state can last up to 20 s only if it has ≥1 overlay arriving every ≤5 s.

- [ ] **Step 1: Write failing tests.**
  - `test_no_generic_stock_padding`: a 30 s sentence span yields states from the plan's own bases and overlays. Footage stays ≤15% of the span.
  - `test_median_state_is_3_to_5_seconds`.
  - `test_footage_must_carry_the_sentences_place` (UK story + "Shanghai skyline" → rejected).
  - `test_a_clip_shorter_than_its_state_cuts_to_the_next_visual` (Review Focus 4).
  - `test_footage_never_plays_backwards`: frame index is monotonic in t.
  - `test_overlay_times_follow_the_words_they_name`.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.**
  - **Prompt.** The model gets the sentences with their entities (people, places, organisations, years) and is asked per sentence or clause for one base and 0–3 overlays. Each overlay is pinned to the word it names, which code maps to that word's time.
  - **Splitting.** `states` splits on clause boundaries at word times, so each state lasts 3–5 s.
  - **Checking.** `problems_v2` enforces the Global Constraints. Bad shots are dropped and their time is merged into neighbours with an extra label overlay.
- [ ] **Step 4: Run `pytest -q`.** Expected: all pass.
- [ ] **Step 5: Commit** with message "Shot planner v2: on-subject bases, overlays on the words, 3-5 s states, no stock padding".

### Task 6: Grade and render checks (R8, R18, R20)

**Files:**
- Modify: `src/studio/production/render.py`:
  - encode filter `eq=contrast=1.04:saturation=0.92,vignette=PI/6,noise=alls=5:allf=t`
  - new `measure(film: Path) -> dict`
- Modify: `src/studio/production/check.py` (fail on: median state outside 2.5–6 s; a still run >20 s from `freezedetect=n=0.003:d=20`; black frames as now)
- Test: `tests/production/test_render.py`, `tests/production/test_check.py`

**Interfaces:**
- Produces: `render.measure(film) -> {"cuts_per_min": float, "median_shot": float, "frozen": [[start, end]...]}`.

- [ ] **Step 1: Write failing tests** with ffmpeg-made test clips:
  - `test_a_25s_still_fails_the_check`
  - `test_a_film_cutting_every_4s_measures_15_per_min`
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement** with ffmpeg `select='gt(scene,0.25)',showinfo` and `freezedetect`.
- [ ] **Step 4: Run `pytest -q`.** Expected: all pass.
- [ ] **Step 5: Commit** with message "One grade over the whole film; render measured for pace and frozen frames".

### Task 7: Pilot runner and the pilot itself

**Files:**
- Modify: `src/studio/cli.py` (`pilot <slug> <production> <seconds>`)
- Create: `src/studio/pipeline/pilot.py`
- Test: `tests/pipeline/test_pilot.py`

**Interfaces:**
- Consumes: Tasks 1–6.
- Produces: `pilot.run(store, p, seconds: float, out: Path) -> Path`.
  - It writes the film to `out/pilot.mp4` plus `out/sheet.jpg` (one frame per second).
  - It never writes into the production's own folder or state.

- [ ] **Step 1: Write a failing test.** `test_the_pilot_leaves_the_production_untouched`: the state.json hash is the same before and after (steps monkeypatched).
- [ ] **Step 2: Implement.**
  - Copy `evidence.json` into `out`.
  - Run script (gated, the whole script so the story stays whole). Run voice for the chapters covering the first `seconds`.
  - Run shots, assets and render on that prefix, then the Task 6 checks.
- [ ] **Step 3: Run the pilot locally.** Command: `PYTHONPATH=src python -m studio pilot why-here 1992-uk-black-wednesday 60`. Expected: `pilot.mp4` of ~60 s, checks pass.
- [ ] **Step 4: Watch every frame.**
  - Look at `sheet.jpg` (60 frames) and play the mp4.
  - List any frame that is off-subject, unreadable, clipped or held too long. Fix the cause, then re-run.
- [ ] **Step 5: Commit and hand over.** Commit with message "Pilot runner". Give the owner the mp4 path and the measured numbers (cuts/min, median shot, stock %, WPM).

## Deferred, not in this pilot

- R14–R16 sound chain, music and SFX. A music library needs the owner to download Audio Library tracks once.
- R17 MapLibre maps. The pilot keeps the existing satellite plates.
- R21 whip pans.
- R23 cut-outs and parallax.
- R26–R30 positioning and the learning loop.

These come next if the owner approves the pilot.
