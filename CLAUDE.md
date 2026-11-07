# Working on Studio

Read `docs/PLAN.md`, then `docs/ARCHITECTURE.md`. `tests/test_architecture.py` enforces the rules.

- The owner hands over decisions and reads Bengali. Reply in Bengali; code and docs stay in English, except `docs/PLAN.md`, which is the owner's.
- Never hand-make a video or a topic. Build the system that makes them.
- Spend nothing unless the owner says so: free tiers and the Modal credit only. Check `python -m studio status` before heavy work.
- Never put a channel's name in `src/`. A new channel is a folder, not a code change.
- The VPS also hosts client websites. Nothing heavy runs there, and nothing outside `/opt/studio`, `/var/www/story-factory`, its units and its nginx file is touched.
- Before calling a film ready, look at frames from every shot and diff every narration chunk against the script. Machine review has missed visible faults before. The owner's eye and ear decide taste.
- Every claim in a script needs a source in that production's evidence. If a source can't be opened, say so; don't state the claim as checked.
- Tests first for behaviour changes. Run `pytest`, all of it, before saying it passes.
