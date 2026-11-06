# Studio architecture

Studio makes videos for several YouTube channels from one codebase. Adding a channel means adding a folder. Adding a
kind of video means adding a format. Neither changes the engine.

## The ideas

| Word | What it is | Lives in |
|---|---|---|
| **Channel** | An identity on YouTube: name, voice, brand, publishing rules | `channels/<slug>/channel.toml` |
| **Format** | A way of making a video: the ordered steps and the tools for them | `src/studio/formats/<name>/` |
| **Production** | One video: its narration, shot list, data and sources | `channels/<slug>/productions/<id>/` |
| **Provider** | An outside service behind one small module | `src/studio/providers/` |
| **Step** | One resumable stage of a production; a finished step is never repeated | a format's `steps` list |

Everything a person writes is in `channels/` and is committed. Everything a machine makes is in `data/` and can be made
again. Secrets are in `.env` and `secrets/`, and neither is ever committed.

## The tree

```
assets/fonts/             fonts every channel can use (open licences)
channels/<slug>/
    channel.toml          identity, voice, publishing rules
    brand/                logo, banner, watermark
    productions/<id>/
        production.toml   title, chapters, music cues, sources of truth for metadata
        narration.py      what the narrator says
        film.py           the shots, each timed to a phrase of the narration
        layers.py         turns raw data into picture layers
        sources.md        where every claim comes from
data/                     made by machines, safe to delete (gitignored)
    channels/<slug>/productions/<id>/   state.json, audio/, media/, cache/, out/
    shared/geo/           downloaded public map data
    ledger.json           spend across every channel
deploy/                   VPS deployment: systemd units, nginx, the public site for the API audit
docs/                     this file, decisions (adr/), how-to (runbooks/), the old anime project (archive/)
secrets/                  per-channel YouTube tokens, Google OAuth clients (gitignored)
src/studio/
    core/                 settings, channels, production state, spend ledger; no outside services
    providers/            Gemini text and speech, Modal, YouTube, Telegram
    cloud/                the functions that run on Modal (mastering, word timing, music)
    media/                reusable picture and sound tools; knows nothing of any channel
    geo/                  reusable map tools: terrain, projection, satellite and photo sources
    formats/              one package per format, each declaring its steps
    pipeline/             the engine that advances productions, the scheduler, the publisher
    dashboard/            the owner's web page
    cli.py                `python -m studio ...`
tests/                    mirrors src/studio
```

## Rules that keep it clean

1. **Dependencies point inward.** `core` imports nothing else from Studio. `providers` and `media` import `core`.
   `formats` import those. `pipeline` and `dashboard` sit on top. A production imports only `media`, `geo` and its format's kit.
2. **No channel names in `src/`.** If code needs to know which channel it is, it reads `channel.toml`.
3. **One path authority.** Only `core.channel` and `core.production` build data paths.
4. **Secrets are read in one place**, `core.settings`, and are never printed or committed.
5. **A failed check holds a video back.** Nothing publishes around a failed step.
6. **A claim needs a source.** Every number in a narration is in that production's `sources.md`; every picture shows its credit.
7. **No image model draws on screen in `map_film`.** Pictures come from data, satellites, public photographs and code.

## Where work runs

The VPS also hosts client websites, so it only orchestrates and serves the dashboard, at the lowest CPU and I/O priority.
A step marked `heavy` (building layers, rendering) runs only where `STUDIO_HEAVY=1` is set: today the owner's PC, later a
Modal CPU function. GPU work (music) and audio mastering always run on Modal.

## How a production moves

```
draft -> working -> ready -> published
            |          |
            +-> held   +-> dropped
```

The scheduler takes active channels in turn and asks the engine to run one step of the next unfinished production.
Waiting for quota or budget is not a failure: the production stays where it is and tries later. Repeated real failures hold
it and tell the owner on Telegram. After the last step it is `ready`, and the owner publishes it from the dashboard. A channel
can later opt in to scheduled publishing with `publish.mode = "slots"`.

## Adding things

- A channel: [runbooks/new-channel.md](runbooks/new-channel.md)
- A video: [runbooks/new-production.md](runbooks/new-production.md)
- A format: create `src/studio/formats/<name>/`, declare `FORMAT` in its `__init__.py`, and add it to `formats.REGISTRY`

## Known limits

- A `map_film` production still has a hand-written shot list. The engine runs the steps; writing the production is not automated
  yet. See [adr/0002-productions-are-authored.md](adr/0002-productions-are-authored.md).
- One-click publishing needs the Google project to pass the YouTube API audit. Until then the dashboard guides a hand upload.
- The Modal volumes keep their old names (`sf-models`, `sf-work`), because renaming would mean downloading the weights again.
