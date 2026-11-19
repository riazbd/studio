# Studio

A fully automated YouTube channel of illustrated, narrated stories: dark, psychological, philosophical stories under
calm, hand-painted pictures that a physics engine brings to life (wind, rain, snow, water, light).

## How an episode is made

| Step | Where | What |
|---|---|---|
| write | Kaggle CPU | six pitches, the strongest outlined, drafted, edited for retention, rewritten; scene plan; YouTube packaging |
| voice | Kaggle CPU | Gemini TTS (Sulafat) by passage; every take is transcribed and checked (no spoken directions, no missing words, natural pace) |
| images | Kaggle T4 | FLUX.2 klein 9B: character portraits, then candidates per scene conditioned on them |
| vision | Kaggle CPU | Gemini chooses each scene's picture (no painted weather, text, broken anatomy, wrong faces) and reads its physics |
| engine | Kaggle T4 | the physical engine animates every picture and records what the sound needs |
| final | Kaggle CPU | fake-motion check, real-recording ambience + narration + music mastered to -14 LUFS, Remotion render, Drive, YouTube (unlisted), Telegram |

Only the best model is used for each job; when the free allowance is spent, the step waits for the next one
(14:00 Bangladesh time). The VPS runs only `pipeline/orchestrate.py`, which starts the Kaggle jobs. Every file an
episode makes lives in the owner's Google Drive (`Studio/<episode>/`), including the production state.

- `pipeline/` the production: Gemini, Drive, YouTube, Telegram, the steps and the orchestrator
- `spike/` the physical animation engine and the sound engine
- `composer/` the Remotion film
- `deploy/` the VPS service and deploy script

Secrets (`.env`, `secrets/`) are never committed. Kaggle reads them from the private `cozy-secrets` dataset.
