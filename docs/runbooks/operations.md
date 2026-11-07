# Operations

## Deploy

```
VPS_HOST=... VPS_PASS=... python deploy/deploy.py
PYTHONPATH=src python -m modal deploy src/studio/cloud/modal_app.py   # only when cloud/ or production/reading.py changes
```

The bundle holds tracked files plus `secrets/youtube/`. `.env.server` becomes `/opt/studio/.env`, and `deploy/site/` is copied to the public pages.

## Services on the VPS

| Unit | Does |
|---|---|
| `studio-producer` | Advances light steps. Never renders |
| `studio-tick.timer` | Every 10 minutes: daily summary, cleanup |
| `studio-dashboard` | The owner's page on 127.0.0.1:8742, behind nginx at `/studio/` |

All run at the lowest CPU and I/O priority, because the same server hosts client websites.

nginx: `deploy/nginx/studio.conf` is installed by hand as `/etc/nginx/conf.d/story-site.conf`. Run `nginx -t` before reloading. Never edit `/etc/nginx/conf.d/rootcode-edge-sites.conf`: it holds client sites.

## Publishing

Every upload is private. The dashboard's approve button makes it public, and reads the status back to confirm it. Since 2 November 2026 YouTube no longer locks uploads from unaudited projects to private. That was tested once on this project on 7 November 2026, through the API only, so check the first real video from a signed-out browser.

## Reading state

```
python -m studio status
journalctl -u studio-producer -n 50
```

A `held` production has the reason in its note. Fix the cause, then delete the failed step from its `state.json` under `data/channels/<slug>/productions/<id>/`, and set `status` to `working`.

## Money

Modal is the only metered service, and only the VPS calls it, so `data/ledger.json` on the VPS is the one ledger. Work stops at 80% of the month's credit.

## Limits

Gemini free tier, read from AI Studio on 7 November 2026. Limits are per Google project, not per key.

| Model | Per minute | Per day |
|---|---|---|
| Gemini 3.8 Flash TTS | 3 | 10 |
| Gemini 3.8 Flash | 5 | 20 |
| Gemini 3.6 Flash | 5 | 20 |
| Gemini 3.5 Flash Lite | 15 | 500 |

Pixabay: 100 requests a minute, read from its response headers on 7 November 2026.
