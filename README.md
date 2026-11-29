# Studio

A fully automated YouTube channel of illustrated, narrated stories: dark, psychological, philosophical stories under
calm, hand-painted pictures that a physics engine brings to life (wind, rain, snow, water, light).

## How an episode is made

| Step | Where | What |
|---|---|---|
| write | Kaggle CPU | six pitches, the strongest outlined, two drafts and the stronger kept, edited for retention, rewritten; scene plan; YouTube packaging (searchable title, two-line hook, tags, hashtags, spoiler-free chapters); new concepts learn from YouTube Analytics (views, % watched) |
| voice | Kaggle CPU | Gemini TTS (Sulafat, plain text, no directions) by passage, Kokoro-82M for a whole episode Gemini's voice cannot start; every take is transcribed and checked (no missing words, natural pace) |
| images | Kaggle T4 | FLUX.2 klein 9B: character portraits, then candidates per scene conditioned on them |
| vision | Kaggle CPU | Gemini (four scenes a call) chooses each scene's picture (no painted weather, text, broken anatomy, wrong faces) and reads its physics |
| engine | Kaggle T4 | the physical engine animates every picture and records what the sound needs |
| final | Kaggle CPU | real-recording ambience + narration + music mastered to -14 LUFS, Remotion render, Drive, YouTube (unlisted, captions, thumbnail, chapters, subscribe + playlist links, added to the Full Stories playlist), Telegram; Shorts open with the full story's link |

Gemini writes the story and judges the pictures (four scenes per call): in a side-by-side test it wrote the best
openings. Nothing waits for tomorrow's allowance: when Gemini is spent, text moves to NVIDIA's free Nemotron Ultra and
then Groq, and the picture judge moves to NVIDIA's free Nemotron VL. Mistral's free tier is a further backup for both. The narrator is Gemini's voice (Kokoro
if it is unavailable when an episode starts), and the GPU hours go only to painting and animation. The VPS
runs only `pipeline/orchestrate.py`, which starts the Kaggle jobs. Every file an episode makes lives in the owner's
Google Drive (`Studio/<episode>/`), including the production state.

- `pipeline/` the production: Gemini, NVIDIA and Groq (with fallbacks), Kokoro, Drive, YouTube, Telegram, the steps and the orchestrator
- `spike/` the physical animation engine and the sound engine
- `composer/` the Remotion film
- `deploy/` the VPS service and deploy script

Secrets (`.env`, `secrets/`) are never committed. Kaggle reads them from the private `cozy-secrets` dataset.
