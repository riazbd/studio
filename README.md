# Studio

A production studio for several YouTube channels. One engine, one folder per channel, one folder per video.

Start with [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

```
pip install -e ".[dev,maps]"
pytest                                   # everything, no network
python -m studio status                  # what every channel is doing
python -m studio run                     # one step of the next production
STUDIO_HEAVY=1 python -m studio produce  # keep going, on a machine allowed to render
python -m studio.formats.map_film.render why-here/nebraska-sandhills stills 12 60 200   # look at frames
```

| I want to | Go to |
|---|---|
| Add a channel | [docs/runbooks/new-channel.md](docs/runbooks/new-channel.md) |
| Make a video | [docs/runbooks/new-production.md](docs/runbooks/new-production.md) |
| Deploy or operate the server | [docs/runbooks/operations.md](docs/runbooks/operations.md) |
| See why something is the way it is | [docs/adr/](docs/adr/) |
