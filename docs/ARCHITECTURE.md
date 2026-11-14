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

## Adding things

- A channel: [runbooks/new-channel.md](runbooks/new-channel.md)
- A step: write it in its stage, then add it to the format in `pipeline/steps.py`

## Known limits

- The planner starts films by itself from `pipeline/planner.py`; the line is `evidence, script, voice, shots, assets, render, thumb, package, check, upload` in `pipeline/steps.py`.
- No music or sound effects yet: the film carries voice only until the owner's Audio Library tracks arrive.
- Rendering runs on the VPS through the capped producer service: about 5 hours for a 12-minute film, measured on a test mix.

## Delivery

Every push to `main` on `riazbd/studio` runs the tests on GitHub Actions and, if they pass, deploys code to the VPS. The server keeps its own `.env`, sign-in tokens and data; change those with `VPS_HOST=194.163.191.50 python deploy/deploy.py` from a machine that has them.
