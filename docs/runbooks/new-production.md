# Make a map film

A production is a folder, `channels/<slug>/productions/<id>/`. Copy `why-here/productions/nebraska-sandhills` as the pattern.

| File | What it holds |
|---|---|
| `production.toml` | Title, description, tags, music cues, chapters, and the scripts `prepare` runs |
| `narration.py` | `CHAPTERS`: what the narrator says. Numbers written the way they should be read |
| `film.py` | `PHRASES` (cues), the shot functions, and `SHOTS` |
| `layers.py`, `data.py`, `fetch_*.py` | Download public data and build picture layers |
| `thumbnail.py` | Writes `thumb.jpg` |
| `sources.md` | A source for every claim. It goes in the video's description |

## Choosing a topic

Search YouTube first. A specific, under-covered place can work; generic topics are full of near-identical channels getting almost no views. Look for a small channel doing well on the topic (demand) and no large channel owning it.

## Rules

- Open the source for every number. If a page can't be opened, find another source or drop the claim.
- Draw nothing that isn't data. A region without boundary data gets a label, not an invented shape. Anything illustrative says so on screen.
- A cue phrase must appear in the narration, in order, or the film refuses to build.

## Running it

```
python -m studio run                                       # voice and music, on any machine
STUDIO_HEAVY=1 python -m studio produce                    # layers, picture, checks, package
python -m studio.formats.map_film.render <ch>/<id> stills 5 60 120   # look at frames while writing
```

Look at frames from every shot before calling it ready. The `check` step diffs every chunk of narration against the script and measures loudness and black frames; a fault holds the production and tells the owner.

When the last step finishes the production is `ready`, and appears on the dashboard.
