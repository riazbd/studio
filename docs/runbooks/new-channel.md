# Add a channel

1. Create the channel on YouTube and copy its ID (starts with `UC`).
2. Create `channels/<slug>/channel.toml`. Copy another channel's file and change the name, ID, format and voice. The slug is lowercase words joined by hyphens.
3. Put the logo, banner and watermark in `channels/<slug>/brand/`.
4. Sign in once, on a computer with a browser, as the Google account that owns the channel:
   ```
   python -m studio auth <slug>
   ```
   This writes `secrets/youtube/<slug>.json`. Deploy copies it to the VPS.
5. If the channel uses another Google project, put that project's OAuth client at `secrets/google/<name>.json` and set `google_client = "<name>"`. That project needs its own YouTube API audit before `publish.audited` can be `true`. If it shares a project, name the channel in that project's audit answers.
6. Run `pytest`. `test_every_real_channel_in_the_repo_loads` checks the file. Then deploy.

No code changes. The scheduler gives each active channel its turn, and the dashboard shows it automatically.

To pause a channel, set `active = false` in `channel.toml`.
