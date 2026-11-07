# Operations

## Deploy

```
VPS_HOST=... VPS_PASS=... python deploy/deploy.py
PYTHONPATH=src modal deploy src/studio/cloud/modal_app.py   # only when cloud/ or media/reading.py changes
```

The bundle holds tracked files plus `secrets/youtube/`. `.env.server` becomes `/opt/studio/.env`.

## Services on the VPS

| Unit | Does |
|---|---|
| `studio-producer` | Advances light steps. Never renders |
| `studio-tick.timer` | Every 10 minutes: scheduled publishing, daily summary, cleanup |
| `studio-dashboard` | The owner's page on 127.0.0.1:8742, behind nginx at `/studio/` |

All run at the lowest CPU and I/O priority, because the same server hosts client websites.

nginx: `deploy/nginx/studio.conf` is installed by hand as `/etc/nginx/conf.d/story-site.conf`. Run `nginx -t` before reloading. The public pages for the API audit are `deploy/site/`, served from `/var/www/story-factory`.

## When the YouTube audit passes

Set `publish.audited = true` in that channel's `channel.toml` and deploy. The dashboard's one-click button appears at once. Scheduled publishing stays off unless `publish.mode = "slots"` is also set.

Since 2 November 2026 YouTube no longer locks uploads from unaudited projects to private. Tested once on this project on 7 November 2026: private upload, then public, read back through the API. Always set the privacy status explicitly.

## Reading state

```
python -m studio status
journalctl -u studio-producer -n 50
```

A `held` production has the reason in its note. Fix the cause, then delete the failed step from its `state.json` under `data/channels/<slug>/productions/<id>/`, and set `status` to `working`.

## Money

Modal is the only metered service. `data/ledger.json` tracks spend for all channels, and work stops at 80% of the month's credit. Weights on the `sf-models` volume are billed monthly.
