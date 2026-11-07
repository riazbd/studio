# Studio

An automated YouTube business: topics from data, videos from code, one approval from the owner.

Start with [docs/PLAN.md](docs/PLAN.md), then [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

```
pip install -e ".[dev]"
pytest                                   # everything, no network
python -m studio status                  # what every channel is doing
python -m studio run                     # one step of the next production
```

| I want to | Go to |
|---|---|
| See what we are building and why | [docs/PLAN.md](docs/PLAN.md) |
| Add a channel | [docs/runbooks/new-channel.md](docs/runbooks/new-channel.md) |
| Deploy or operate the server | [docs/runbooks/operations.md](docs/runbooks/operations.md) |
| See the research behind the plan | [docs/research/](docs/research/) |
