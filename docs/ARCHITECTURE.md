# Studio architecture

Studio is an automated YouTube business. It picks topics from data, makes the video and its Short, and publishes them: by itself where the channel says so, otherwise on the owner's one approval.
[PLAN.md](PLAN.md) says what is being built and why. This file says how the code is laid out.

## The ideas

| Word | What it is | Lives in |
|---|---|---|
| **Channel** | An identity on YouTube: name, voice, publishing rules | `channels/<slug>/channel.toml` |
| **Production** | One video: its scored topic, script, sources and state. Made by the system | `data/channels/<slug>/productions/<id>/` |
| **Format** | The ordered steps that make a kind of video | `src/studio/pipeline/steps.py` |
| **Step** | One resumable stage of a production; a finished step is never repeated | a format's `steps` |
| **Stage** | A package doing one part of the work, passing files through the production's folder | `src/studio/<stage>/` |
| **Provider** | An outside service behind one small module | `src/studio/providers/` |

The repo holds code and channel config. Everything a machine makes is in `data/`, and secrets are in `.env` and `secrets/`. None of those is ever committed. No video is ever written by hand into the repo.

## The tree

```
channels/<slug>/     channel.toml
deploy/              VPS: systemd units, nginx, the public pages the API audit reads
docs/                PLAN, this file, runbooks/, research/
src/studio/
    core/            settings, channels, production state, spend ledger; no outside services
    providers/       Gemini text and speech, Modal, YouTube, Telegram
    production/      voice, mastering helpers, the final checks
    publishing/      private upload, approve, reject
    pipeline/        formats and steps, the engine, the scheduler, housekeeping
    cloud/           what runs on Modal when Kaggle can't
    dashboard/       the owner's page
    cli.py           python -m studio ...
tests/               mirrors src/studio
data/, secrets/      never committed
```

These stages arrive with their part of the plan: `discovery/` (census, demand, Gap score, clone test), `writing/` (evidence, script, verification), `packaging/` (titles, thumbnails), `learning/` (analytics, retention, repetition audit). `render/` (maps, charts, frames) and `workers/kaggle/` sit beside `src/`.

## Rules that keep it clean

1. **Dependencies point inward.** `core` imports nothing else from Studio. `providers` import `core`. Stages import those. `pipeline` and `cloud` sit on top, then `dashboard`.
2. **No stage imports another stage.** They pass files through the production's folder, so each can be rebuilt alone.
3. **No channel names in `src/`.** If code needs to know which channel it is, it reads `channel.toml`.
4. **One path authority.** Only `core.channel` and `core.state` build data paths.
5. **Secrets are read in one place**, `core.settings`, and are never printed or committed.
6. **Nothing starts without a scored topic.** `ProductionStore.create` refuses a topic with no score and reason, so hand-picked videos cannot enter.
7. **A failed check holds a video back.** Nothing publishes around a failed step.
8. **Nothing goes public except through `publishing.approval.approve`.** Uploads are always private. `approve` makes a video (and its Short) public and reads the status back. It runs on the owner's yes on the dashboard, or, for a channel whose `[publish] auto = true` (the owner's standing choice, 14 Nov 2026), at the daily slot in `pipeline.housekeeping.publish`: one film a day at 15:00 UTC.
9. **A video's record is kept.** Cleanup removes bulky files only, because the script, evidence and state are the proof for an appeal.

`tests/test_architecture.py` enforces rules 1, 2, 3 and 5. The rest have their own tests.

## Where work runs

The VPS also hosts client websites, so it only orchestrates, calls APIs and serves the dashboard, at the lowest CPU and I/O priority. A step marked `heavy` runs only where `STUDIO_HEAVY=1` is set. Kaggle is the first choice for heavy work, Modal the fallback. The owner's PC is not needed.

## How a production moves

```
draft -> working -> ready -> published
            |          |
            +-> held   +-> dropped
```

The scheduler takes active channels in turn and asks the engine to run one step of the next unfinished production. Waiting for quota or budget is not a failure: the production stays where it is and tries later. Repeated real failures hold it and tell the owner on Telegram. The last step uploads privately and makes it `ready`, which means waiting for the owner. Rejecting deletes the private copy and keeps the reason, which the system learns from.

## How a film is made to look like itself

Visuals v4 (15 Nov 2026), after the owner said films looked like a website or a slideshow:

- `production/direction.py` reads the whole story and the channel's `niche` and `audience` once, before any scene is planned, and writes `direction.json`: the visual idea, the real things the story keeps returning to, a colour grade (never the last film's), the kinds it favours, and how it opens. Every minute's planner is given it, and the next films are shown it so they differ.
- `production/pictures.py` gathers up to 24 photographs: the editors' choices in the subject's own Wikipedia article and the articles it links to, then the director's things searched on Commons. A model looks at every one and keeps it only if it shows its caption and belongs to the story.
- `production/kinds.py` lets a photograph stand whole, mounted, beside a number its fact holds, or beside a second photograph, under one of five camera moves. Icon discs joined by a verb are no longer planned, and a flow is drawn only for money moving with its amount.
- No prompt names a niche. A channel's identity is its `channel.toml`.

Visuals v5 (15 Nov 2026), after the dry plans of the dollar showed what the old counts made: the same orange map of the
United States 18 times, the same quotes three times, half-empty comparisons and person icons standing in for faces.

- **Story first.** `writing/script.py` settles the story's shape (mystery, chronology, cause and consequence...), its
  ordered reveals and its payoff before a sentence, writes for the channel's own viewers, and never promises in the
  title more than the payoff delivers.
- **One director for the whole film.** `production/direction.py` runs once, right after the script (from `voice.run`),
  and also decides what the film is about and, for each chapter, its feeling, how the narrator delivers it, the music
  mood under it and how it is shown. The voice reads each chapter with its delivery (the channel's style line plus a few
  words), `sound.beds` takes the chapter's mood before its fixed arc, and every minute's planner sees its chapter.
- **Scenes, not cards.** No count of scenes, kinds or shares a minute. `production/variety.py` holds a scene as long as
  what it shows says something (a photograph 12 s, a chart until it is drawn and read, a title 5 s) and cuts a longer
  hold only with what the film has: an unshown photograph of what is said, an unshown source, or a second look at the
  same photograph. Never the story's map, a name or number card, or a person icon: with nothing real, the scene on
  screen carries on. `check.pace` no longer holds a film for its cut rate; a picture frozen 20 s still does.
- **Nothing comes back to fill time.** A map of the same places and a source's own words appear once a film; a
  comparison needs a number on both sides; a person with no free photograph is left out (`assets`).
- **Footage of real activity.** The planner may ask for a clip of what the narration describes (a port, a factory, a
  crowd, animals); `assets` finds it on Pixabay, a model must see the search in it, and it is graded like the film.
- **A photograph is placed only on words it shows.** `assets` shows each of the film's photographs to a model with the
  words said over it and its caption: another thing standing in, or another time (an old photograph for today), and
  it is not placed; the scene before carries on. The answer is kept in the plan, so a resume never asks twice.
- **Lost time is filled, not held.** The time a lost shot leaves goes to its neighbours, and a hold past what it shows
  is then cut with what the film has (`scenes.filler`): a photograph the words name, judged on them; a source; footage
  of a motif, only while video stays under `assets.STOCK` of the film. A photograph returns only after `scenes.AWAY`
  seconds off screen, and a date one timeline showed is never on another.
- **The critic.** After the render, `production/critic.py` looks at contact sheets of the finished film and says what a
  viewer would (a slideshow, repeats, unrelated pictures, broken frames). It never stops the film; the next film's
  director reads its advice.
- **What viewers did.** `learning/retention.py` (housekeeping, daily, two days to four weeks after a film goes public)
  reads its YouTube Analytics retention curve, ties the steepest drops to the words being said then, and keeps the
  lesson beside the film for the next film's director.
- **Voice casting.** `production/casting.py` auditions voices and models on passages from a real script or on
  `casting.GENRES` (opening, economics, history, science, names and numbers, a question to the viewer), measures and
  listens to every take, and ranks them for the owner's ear (`scripts/audition.py`). Takes are kept as they are made, an
  audition cut short by quota resumes with what is missing, and no ranking is written until every take is in. It never
  changes a channel's voice.
- **The agency.** `agency/` measures, diagnoses and remembers over the departments that already existed (discovery
  picks subjects, production and writing make films, packaging and publishing put them out). `analytics` reads what
  YouTube gives each published film (Analytics API: views, watch time, average view, subscribers, traffic sources,
  retention; the Reporting API's reach reports: impressions and click rate, a few days late) and what the owner reads
  off YouTube Studio (`agency/studio.json`, its source named; fresher counts win). `diagnose` turns each film's numbers
  into hypotheses with their evidence and confidence (too early, few impressions, packaging, opening, retention,
  conversion, where viewers came from), against the channel's own medians once it has three films. `memory` keeps them
  as lessons per channel; `core.lessons` hands them to the director, the writer (opening, story, positioning) and the
  title writer (packaging, subject). `monetization` measures Partner Program progress, never a date. `community` reads
  comments, gathers questions and only drafts replies. `cycle` runs them all for every channel, a paused one too, once a
  day from the tick (`housekeeping.agency`) or by hand (`python -m studio agency`), and writes `agency/report.json`, which
  the dashboard's agency page shows in plain Bengali. Nothing in it makes, publishes or posts anything.
- **Every key, lent one request at a time.** `core.settings.gemini_keys` reads every Google key configured
  (`GEMINI_API_KEY`, `GEMINI_API_KEY_<n>` for any n, `GEMINI_API_KEYS`), with no limit on how many. `providers/keys.py`
  lends them: each key is tracked per service (text, tts) and model, rests after a limit until the delay Google gives (else
  midnight Pacific for a daily limit, else a minute), is never asked for that allowance meanwhile, and a key Google refuses
  is never lent again. Its state is a file in the data folder that every job on the machine shares, holding fingerprints,
  never keys. `llm`, the voice, the ear, casting and the music tagger all borrow from it.
- **The voice reads at once.** `voice.read_chunks` reads a film's first chunk alone (its model and voice print then hold
  for every chunk, so takes never mix voices or models) and the rest at the same time, one per key free for the voice.
  Every take is kept as it is made; a chunk that cannot be read now leaves the others kept, and only it is read later.
  A take is read again when the ear misses words, the voice drifted, it clipped, it holds a dead pause, or its loudness
  jumps from the first take. A channel's `[voice] say` lists how hard words are said, the director adds the film's own, and every word of the
  script with letters beyond English is respelled (asked for on its own if the director left it out); the ear still
  checks the script.
  `reading.json` keeps how the reading went. A wait for a key carries when one returns: the film waits until then
  (`retry_after`) and the channel's other films go on.

## Adding things

- A channel: [runbooks/new-channel.md](runbooks/new-channel.md)
- A step: write it in its stage, then add it to the format in `pipeline/steps.py`

## Known limits

- The planner starts films by itself from `pipeline/planner.py`; the line is `evidence, script, voice, shots, assets, render, thumb, critic, package, upload, short, hd, keep` in `pipeline/steps.py`.
- Rendering runs on the VPS through the capped producer service: about 5 hours for a 12-minute film, measured on a test mix.

## Delivery

Every push to `main` on `riazbd/studio` runs the tests on GitHub Actions and, if they pass, deploys code to the VPS. The server keeps its own `.env`, sign-in tokens and data; change those with `VPS_HOST=194.163.191.50 python deploy/deploy.py` from a machine that has them.
