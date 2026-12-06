# True Mysteries Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Every new episode is a researched true historical mystery, told by a storyteller, voiced with natural
pauses, and painted without text or steam.

**Spec:** docs/superpowers/specs/2026-12-07-true-mysteries-design.md

**Tests:** plain scripts (`python tests/<file>.py`), with Gemini, HTTP and YouTube stubbed. The baseline already has two
failures: test_gem_keys and test_shorts.

## Global Constraints

- Topic at least 50 years old (year <= current year - 50); no repeat of a history topic.
- Outgoing requests carry no owner or channel name. The User-Agent is `studio-research/1.0`.
- Sources are capped at 60k characters in total, per dossier.
- Speed-up is capped at ×1.10.
- Image candidates: 4 per round.

### Task 1: research.py

- **Tests** (`tests/test_research.py`):
  - `pick_topic` drops a candidate that is too recent, has no article, has a short article, or is already in history;
  - it keeps the one with the highest demand;
  - `dossier` respects the 60k cap;
  - `fact_sheet` returns a dict with `facts`.

### Task 2: story.py

The new flow is `research_concept(history)`, then `write(c)` with the fact sheet in the prompts, then `fact_check`.

- **Tests** (`tests/test_story_length.py`, updated, and `tests/test_true_story.py`):
  - the draft and rewrite prompts contain the fact sheet;
  - the check prompt is the fact check;
  - `package` puts the sources in the description;
  - the scene prompt carries the closed-paper rule and the no-steam rule.

### Task 3: kernels.py and runner.py

- 4 seeds per round, and the STYLE line forbids lettering and steam.
- `step_write` uses research.

**Tests** (`tests/test_kernels.py`): 4 seeds per round, and the STYLE line contains "no lettering".

### Task 4: voice.py

- Scene clips are cut in the middle of the pause, with no trimming inside a passage.
- LEAD = 0 and TAIL = XF, so the gap between scenes is the narrator's own pause.
- Pace is capped at ×1.10, and there is a new DIRECTION.

**Tests** (`tests/test_voice.py`): on synthetic audio of two tones separated by a 0.8 s silence, the two clips together
keep about 0.8 s of silence, and the caption timings start at the start of the tone within 0.1 s.

### Task 5: voice samples for the owner and deploy

- Put one passage in 4 Gemini voices on Drive Studio/samples.
- Deploy to the VPS before ep014 starts.
