# Studio

A fully automated YouTube channel of illustrated, narrated stories: dark, psychological, philosophical stories under
calm, hand-painted pictures that a physics engine brings to life (wind, rain, snow, water, light).

## How an episode is made

| Step | Where | What |
|---|---|---|
| write | Kaggle CPU | six pitches, the strongest outlined, two drafts and the stronger kept, edited for retention, rewritten, then a continuity-and-realism read (dates, ages, numbers, plausible actions, real dialogue); scene plan (with indoor/outdoor per scene); YouTube packaging (searchable title, two-line hook, tags, hashtags, spoiler-free chapters); new concepts learn from YouTube Analytics (views, % watched) |
| voice | Kaggle CPU | Gemini TTS (Sulafat, plain text, no directions) by passage; a spent allowance waits for the next day (Kokoro-82M only if Gemini's voice is broken outright); every take is transcribed and checked (no missing words, natural pace) |
| images | Kaggle T4 | FLUX.2 klein 9B: character portraits, then candidates per scene conditioned on them |
| vision | Kaggle CPU | Gemini (four scenes a call) chooses each scene's picture (no painted weather, text, broken anatomy, wrong faces) and reads its physics |
| engine | Kaggle T4 | the physical engine animates every picture (solid things never bend: towers, ships, rocks stay still in moving water and sky; fire is animated like hand-drawn anime fire: the painter (FLUX.2 klein) redraws the flame's moment several times, drawings that changed anything away from the flame are dropped, and the rest are flipped ~10 a second (a lantern's ~6, its wires never touched), the room's firelight following each drawing; without good drawings the painted flame stays and only its light wavers; painted smoke billows; indoors, rain exists only beyond the window) and records what the sound needs |
| final | Kaggle CPU | narration first: ambience 15 LU and music 18 LU under the voice in the pauses, 6-8 dB further down under the words, no sound ever within 7 LU of the voice (BS.1770 loudness), mastered to -14 LUFS; Remotion render, Drive, YouTube (unlisted, captions, thumbnail, chapters, subscribe + playlist links, added to the Full Stories playlist), Telegram; Shorts open with the full story's link |

Gemini writes the story and judges the pictures (four scenes per call): in a side-by-side test it wrote the best
openings. Nothing waits for tomorrow's allowance: when Gemini is spent, text moves to NVIDIA's free Nemotron Ultra and
then Groq, and the picture judge moves to NVIDIA's free Nemotron VL. Mistral's free tier is a further backup for both. The narrator is always Gemini's voice (an episode
waits for the allowance rather than use a robotic one), and the GPU hours go only to painting and animation. The VPS
runs only `pipeline/orchestrate.py`, which starts the Kaggle jobs. Every file an episode makes lives in the owner's
Google Drive (`Studio/<episode>/`), including the production state.

- `pipeline/` the production: Gemini, NVIDIA and Groq (with fallbacks), Kokoro, Drive, YouTube, Telegram, the steps and the orchestrator
- `spike/` the physical animation engine and the sound engine
- `composer/` the Remotion film
- `deploy/` the VPS service and deploy script

Secrets (`.env`, `secrets/`) are never committed. Kaggle reads them from the private `cozy-secrets` dataset.
