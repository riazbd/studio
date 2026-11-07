# Add a channel

The first channel must earn before a second starts: see [PLAN.md](../PLAN.md). When that time comes:

1. Create the channel on YouTube and copy its ID (starts with `UC`).
2. Create `channels/<slug>/channel.toml`. Copy another channel's file and change the name, ID and voice. The slug is lowercase words joined by hyphens. Give it a different subject, music and look from the others, because the same template across channels is what YouTube's policy targets.
3. Sign in once, on a computer with a browser, as the Google account that owns the channel:
   ```
   python -m studio auth <slug>
   python -m studio reports <slug>
   ```
   This writes `secrets/youtube/<slug>.json` and starts YouTube's daily reports. Deploy copies the token to the VPS.
4. If the channel uses another Google project, put that project's OAuth client at `secrets/google/<name>.json` and set `google_client = "<name>"`. In that project, enable the YouTube Data, Analytics and Reporting APIs.
5. Run `pytest`. `test_every_real_channel_in_the_repo_loads_and_its_format_exists` checks the file. Then deploy.

No code changes. The scheduler gives each active channel its turn, and the dashboard shows it automatically.

To pause a channel, set `active = false` in `channel.toml`.
