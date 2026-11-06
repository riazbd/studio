# Studio

A production studio for several YouTube channels. One engine, one folder per channel, one folder per video.

Start with [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

```
pip install -e ".[dev,maps]"
pytest                                   # everything, no network
python -m studio status                  # what every channel is doing
python -m studio run                     # one step of the next production
STUDIO_HEAVY=1 python -m studio produce  # keep going, on a machine allowed to render
```

| I want to | Go to |
|---|---|
| Add a channel | [docs/runbooks/new-channel.md](docs/runbooks/new-channel.md) |
| Deploy or operate the server | [docs/runbooks/operations.md](docs/runbooks/operations.md) |
| See the research behind the plan | [docs/research/](docs/research/) |
