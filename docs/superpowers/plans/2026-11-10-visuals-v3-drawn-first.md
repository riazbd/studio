# Visuals v3 (drawn first) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Films are built from drawn scenes plus Wikipedia lead portraits. There is no archive or stock imagery. Variety and similarity to past films are enforced by code.

**Architecture:**
- The planner (`scenes.py`) asks Gemini for beats of 12 scene kinds and validates every kind's data against the facts.
- A variety pass (`variety.py`) checks the mix. On a violation it asks again with the problems listed, then fixes what code can and holds the rest.
- `look.py` gives each film a look (palette, type pairing) that differs from recent films.
- `reel.html` draws every kind from the look's CSS tokens.
- `check.py` fingerprints each film (frame hashes plus kind sequence) and holds one too close to a past film.

**Tech Stack:**
- Python 3.12, numpy and Pillow.
- Playwright Chromium page (`reel.html`, vanilla JS, SVG).
- Gemini through `llm.complete`.
- Tabler Icons (MIT), vendored as SVG.
- Natural Earth (already in use).

**Spec:** `docs/superpowers/specs/2026-11-10-visuals-v3-drawn-first.md`

## Global Constraints

- No archive or stock photos and no stock video. The planner never emits `archive`, `footage` or `photo`. People come only from the Wikipedia lead image, and only if its Commons licence passes `commons.choose` (no BY-SA, no NC/ND).
- Every number on screen is held by a cited fact (`shots._backed`) or said in its sentence (`scenes._in_words`).
- No kind twice in a row. No kind over 25% of runtime. At least 4 distinct kinds in every full minute. Portraits only where the story names that person.
- Look: never the same palette as either of the last 2 films, and never the same full look as any of the last 6.
- Similarity: a film is held when over 30% of its sampled frames are within Hamming distance 6 (64-bit dHash) of one earlier film, or when its kind sequence ratio to an earlier film is over 0.8.
- Production code never imports `studio.writing` (`tests/test_architecture.py`).
- Code and docs are in English. Comments say why, citing the pilot or owner rule that caused them.

## Review Focus

- **A person whose Wikipedia page has no lead image, or only a non-free one.** The portrait must become the name card, never a search hit. Test in Task 1.
- **A plan where every beat is the same kind, or that is too short for a full minute.** The variety rules must not loop, crash, or hold a film under 60 s for the per-minute rule. Test in Task 6.
- **The first film on a channel.** No past looks and no past fingerprints must mean pass, not crash. Tests in Tasks 5 and 8.
- **A number in a drawn scene (versus, flow, timeline, line) that no fact holds.** The value must be dropped, and the scene dropped if it is left empty. Test in Task 3.
- **Icons the model names that are not in the vendored set.** The scene must fall back to the default icon, and never draw a missing image. Test in Task 2.

---

### Task 1: Portraits from the Wikipedia lead image

**Files:**
- Modify: `src/studio/providers/wikipedia.py`: add `lead_image`.
- Modify: `src/studio/providers/commons.py`: add `file_info(title) -> dict | None`.
- Modify: `src/studio/production/assets.py`: portrait uses `lead_image`, then the name card.
- Test: `tests/production/test_portraits.py`

**Interfaces:**
- Produces:
  - `wikipedia.lead_image(title: str) -> str | None`, the file name such as `"File:John Major 1993.jpg"`.
  - `commons.file_info(title: str) -> dict | None`, the page dict the API returns, in the shape `commons.choose` reads.
  - `assets._portrait(shot, i, folder) -> bool`.

- [ ] Test `test_a_portrait_is_the_wikipedia_lead_image_when_its_licence_is_free`. With `lead_image` stubbed to `"File:A.jpg"`, `file_info` to a CC BY page, and `download` to True, the result is `shot["image"] == "assets/portrait_000.jpg"`, `shot["source_title"] == "File:A.jpg"`, and the credit contains "CC BY".
- [ ] Test `test_a_lead_image_that_is_not_free_or_missing_makes_a_name_card`. With `file_info` returning a CC BY-SA page, and in a second case `lead_image` returning None, the shot becomes `{"kind": "paper", "card": entity}`.
- [ ] Test `test_a_person_shown_again_reuses_their_lead_image_without_a_second_download`. A protagonist's face may recur, unlike a building photo. Variety (Task 6) keeps it from appearing twice in a row, and layouts alternate. Ruling: this reverses the "never a photo twice" rule for people only.
- [ ] Run them and watch them fail. Implement:
  - `lead_image`: `action=query, prop=pageimages, piprop=name, redirects=1`.
  - `file_info`: Commons query by `titles`, `prop=imageinfo`, `iiprop=size|extmetadata`.
  - Wire `_portrait` in `assets.run` for `kind == "portrait"`. The judge is not needed (an editor chose the image) and is not called.
- [ ] Full suite green. Commit.

### Task 2: Vendored icons

**Files:**
- Create: `scripts/vendor_icons.py`, a one-off fetcher of the named Tabler outline SVGs from jsdelivr, with a pinned version.
- Create: `src/studio/production/page/icons/*.svg` and `icons/LICENSE` (MIT text).
- Create: `src/studio/production/icons.py`, with `NAMES: tuple[str, ...]` and `name(raw) -> str` (unknown means `"circle"`).
- Test: `tests/production/test_icons.py`

**Interfaces:**
- Produces: `icons.NAMES` and `icons.name(raw: str) -> str`.
- The page reads `icons/<name>.svg`, inlined by `render.build_page` as `ICONS` (a name-to-path map), so the page never fetches anything.

Vocabulary (about 40 names): `bank`, `building-bank`, `coins`, `cash`, `currency-pound`, `currency-dollar`, `currency-euro`, `currency-yen`, `chart-line`, `chart-bar`, `trending-up`, `trending-down`, `users`, `user`, `briefcase`, `building`, `building-factory`, `home`, `ship`, `truck`, `plane`, `oil`, `gas-station`, `wheat`, `world`, `flag`, `scale`, `gavel`, `file-text`, `news`, `lock`, `shield`, `alert-triangle`, `arrows-exchange`, `arrow-right`, `clock`, `calendar`, `percentage`, `receipt`, `circle`.

- [ ] Test `test_every_name_has_its_svg_and_the_licence_is_kept`.
- [ ] Test `test_an_unknown_icon_falls_back_to_the_circle`.
- [ ] Run the vendor script once. Commit the SVGs, LICENSE, module and tests.

### Task 3: Scene schema v3 in the planner

**Files:**
- Modify: `src/studio/production/scenes.py`, covering `PROMPT`, `BASES` (renamed `KINDS`), `_base` (split into `_scene(raw, pack, sentence, place) -> dict | None`) and per-kind validators.
- Test: `tests/production/test_scenes_v3.py`

**Interfaces:**
- Consumes: `icons.name`, `shots._backed`, `_in_words`, and the overlay validators.
- Produces: scene dicts, each with a `kind` and the data that kind needs. The page reads them.

| kind | data after validation |
|---|---|
| `map` | `places`, `route?` |
| `portrait` | `entity`, `place` |
| `counter` | `number`, `value`, `unit`, `label` |
| `bars` | `title`, `unit`, `bars:[{label,value}]` (2–5) |
| `line` | `title`, `unit`, `points:[{label,value}]` (3–12), `mark` (index) |
| `versus` | `title`, `left:{name,number?,note}`, `right:{...}` |
| `timeline` | `events:[{date,text,at?}]` (2–6) |
| `flow` | `source:{name,icon}`, `target:{name,icon}`, `amount?`, `label` |
| `document` | `fact`, `mark`, `quote`, `source` |
| `icons` | `actors:[{name,icon}]` (2–4), `action` |
| `title` | `text` |
| `ranking` | `title`, `unit`, `items:[{label,value}]` (3–6) |

- [ ] One validation test per kind:
  - an unbacked number is dropped from `versus`, `flow` and `counter`;
  - a scene left empty is refused;
  - a chart outside its size range is refused;
  - `line.mark` is clamped into range;
  - `timeline` dates must be in words or facts;
  - `icons` actors map to known icons;
  - `document.mark` must be in the fact.
- [ ] Test `test_the_planner_never_emits_archive_footage_or_photo`. Those kinds become a `map` of their place when they have one, and are refused otherwise.
- [ ] Rewrite `PROMPT` with the 12 kinds, one JSON example each, and the rule "the picture is a drawing of the idea; real photos only of people named".
- [ ] Implement, then run the suite. The v2 tests that assumed archive bases are updated to the new kinds (list each changed test in the commit message). Commit.

### Task 4: Renderer kinds

**Files:**
- Modify: `src/studio/production/page/reel.html` to add KINDS `counter`, `bars`, `line`, `versus`, `timeline`, `ranking`, `title`, `flow` and `icons`, plus `document` updated for v3 fields.
- Modify: `src/studio/production/render.py`: `build_page` inlines `ICONS` and `LOOK`.
- Test: `tests/production/test_reel_v3.py`, which runs Playwright on each kind with `page.evaluate` measurements, in the style of the existing `test_reel_overlays.py`.

**Interfaces:**
- Consumes the scene dicts from Task 3 and `FILM.look` from Task 5. Until Task 5 lands, `look` defaults to the current palette.
- Each kind takes `layout` (an int 0..2) and draws one of its variants.

Rules every kind obeys:
- It uses only CSS tokens (`--ground`, `--ink`, `--accent`, `--accent2`, `--muted`, `--sea`, `--land`), with no literal colours.
- Entrances take 0.3–0.5 s on `EIN`.
- Every number counts or grows from the moment its word is said (`at`), except numbers under 10.
- Text never overflows 1920×1080. A kind measures its text and shrinks the font size down to a floor, and refuses to draw below the floor (a page error, which the render test catches).

- [ ] Test per kind:
  - it draws without a page error;
  - its main element is inside the frame at `t = end - 0.1`;
  - its values are correct when settled;
  - the `line` path's final point reaches its last value;
  - `versus` has two halves;
  - `timeline` reveals events in order;
  - `flow` stream particles move from source to target;
  - `icons` uses inline SVG paths only.
- [ ] Implement each kind, render a contact sheet of all kinds × layouts with `scratchpad/look.py`, and inspect it. Fix overlaps, then commit.

### Task 5: A look per film

**Files:**
- Create: `src/studio/production/look.py`, with `PALETTES`, `TYPES`, `choose(past: list[dict], seed: str) -> dict` and `past_looks(store, p) -> list[dict]`.
- Modify: `scenes.run` writes `look` into `shots.json`. `render.film_data` passes it on.
- Test: `tests/production/test_look.py`

**Interfaces:**
- Produces: `look = {"palette": str, "type": str, "tokens": {css var: value}, "fonts": {...}}`. The tokens keep the brand accent `#f2a31c`; the ground, ink, sea, land and second accent vary.

- [ ] Test `test_a_look_never_repeats_the_last_two_palettes_or_the_last_six_looks`.
- [ ] Test `test_the_first_film_gets_a_look`.
- [ ] Test `test_the_look_is_the_same_on_a_rerun` (deterministic for the film's seed).
- [ ] Implement and commit.

### Task 6: Variety rules

**Files:**
- Create: `src/studio/production/variety.py`, with `problems(states, seconds) -> list[str]`, `fix(states) -> list[dict]` and `layouts(states) -> None`.
- Modify: `scenes.run`, which does plan, then `problems`, then up to 2 re-asks with the problems appended, then `fix`, then `problems` again. Anything left means `CheckFailed` naming them.
- Test: `tests/production/test_variety.py`

Rules (the Global Constraints):
- `fix` converts where data allows:
  - `bars` with 3 or more items becomes `ranking`, and the reverse;
  - `bars` becomes `counter`, holding its last value;
  - `timeline` with 2 events becomes `versus`.
- It merges a short repeat into its neighbour only when no conversion exists.
- `layouts` gives each scene `layout = (k + count of that kind so far) % 3`, so the same kind never gets the same layout twice running.

- [ ] Tests:
  - same kind twice gets converted;
  - one kind over 25% is reported;
  - a 61 s film with 3 kinds in its first minute is reported, and a 45 s film is not judged per minute;
  - a plan of all `title` scenes cannot be fixed and raises;
  - `fix` never loops (bounded passes).
- [ ] Implement and commit.

### Task 7: Sound cues and thumbnails for the new kinds

**Files:**
- Modify: `src/studio/production/sound.py`, `cues`:
  - `counter` ticks;
  - `bars` and `ranking`: a knock per item;
  - `line`: one swish;
  - `timeline`: a pop per event;
  - `flow`: a whoosh;
  - `versus`: a thock at each half;
  - `title`: a swell.
- Modify: `src/studio/production/thumb.py`, `material`:
  - `bars` becomes chart material;
  - `counter` becomes stat;
  - `portrait` becomes photo;
  - `map` stays.
- Tests: additions to `test_sound.py` and `test_thumb.py`.

- [ ] Write the failing tests, implement, and commit.

### Task 8: Similarity check against past films

**Files:**
- Modify: `src/studio/production/check.py`, adding `fingerprint(film, plan) -> dict` and `similar(fp, others) -> str | None`. `run` writes `fingerprint.json` and holds a film that is too close.
- Test: `tests/production/test_similarity.py`

**Interfaces:**
- `fingerprint = {"hashes": [int, ...] (64-bit dHash of a frame every 2 s), "kinds": "map,portrait,bars,..."}`.
- Others come from `store.all()`: every other production whose workdir has `fingerprint.json`.

- [ ] Tests:
  - an identical fingerprint is held;
  - a film with different frames passes;
  - the same kind sequence with ratio over 0.8 is held;
  - no past films means pass.
- [ ] Implement dHash on 9×8 grey frames (ffmpeg `fps=0.5,scale=9:8,format=gray` to rawvideo), then commit.

### Task 9: Pilot and frame review

- [ ] Push and wait for the CI run on this HEAD.
- [ ] Clear the pilot's `shots.json`, `assets`, `render` and outputs, and keep the script and voice.
- [ ] Run the pilot. Download the film and sheet, and look at every second.
- [ ] List any fault, fix it with a failing test first, and re-run. Show the owner only when the sheet is clean.
- [ ] Record progress and rulings in this plan.
