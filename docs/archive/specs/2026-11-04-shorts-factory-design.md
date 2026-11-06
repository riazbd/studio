# Story Factory: design (v2)

A fully automated, $0 YouTube channel of anime / Ghibli-style narrated story videos: one Short a day and one long video
(8–12 min) a week. Written 2026-11-04 for the builder. Replaces v1, which planned 3D Zack D. Films-style fact Shorts.
"Owner" means the channel owner.

## 1. Intent and how we got here

- The owner first wanted Zack D. Films-style 3D fact Shorts.
- Two spikes compared formats:
  - 3D "how to escape a sinking car": `spike/out2/final_chatter_calm.mp4`.
  - Anime "Hachiko, the dog who waited 10 years": `spike/out3/final_cinematic.mp4`.
- The owner chose **anime**. AI makes visibly fewer mistakes in 2D painted styles, and characters stay consistent.
- The owner rated the Hachiko spike with the Qwen3-TTS "cinematic" narrator "very good". They asked for long videos
  next to Shorts, and for quality pushed toward the best achievable.
- The owner has accepted all platform-policy risk. Don't add policy warnings or gates.

### The format

**Content:** emotional, true or traditional stories told in 40–60 s (Shorts) or 8–12 min (long): true events, history,
legends and folktales, loyal-animal stories, moral tales. The hook comes in the first two seconds, then a clear
emotional arc, and the ending lands (and on Shorts, loops back to the start).

**Look:** hand-painted Ghibli-inspired anime (watercolor backgrounds, soft warm light, cel shading). The same
characters stay on-model across every shot, using reference images.

**Shorts edit:**
- A new beat every ~2–3 s, matched word-for-word to the narration (whisper word timings).
- Small white captions with a soft shadow, 2–3 words at a time, at ~64% of frame height.
- A music bed under the voice.

**Long edit:**
- Slower beats of 4–8 s.
- Chapters, with soft dissolves between scenes.
- The same captions are optional and off by default. Long-form viewers often watch on TV.

**Voice:**
- One fixed channel narrator, designed with Qwen3-TTS VoiceDesign from the "cinematic" description, then cloned with
  Qwen3-TTS Base for every sentence. Don't redesign it per video: the voice is the brand.
- Store the reference clip once in the Modal volume.

**Music:** ACE-Step 1.5 (MIT) instrumentals matched to each story's mood. The 60 s spike track is the baseline.

## 2. Goals, non-goals, anti-goals

**Goals**
- Publish 1 Short every day and 1 long video every week, with zero recurring owner effort.
- Push quality to the best the free compute allows (§5), and measure every quality change against the current
  baseline before adopting it.
- Shorts tease the long video: a Short ends with "Full story on the channel" when a long version exists.

**Non-goals for v1:** dubbing, a web dashboard, comment replies, custom thumbnails for Shorts. Long videos do get an
auto thumbnail (§4.6).

**Anti-goals: any of these is a failure, even if videos come out**
- Any money spent, or any usage that can bill. Modal is capped: usage limit $30, spend limit $0, set by the owner on
  2026-11-04. Keep an internal ledger too.
- Any daily manual step.
- Opening, reading or touching the Milo & Luna project on the VPS (`/opt/milo-luna`): not as a reference, not
  anything. The owner was explicit.
- Slowing the client websites on the VPS.

## 3. Constraints

**VPS (orchestrator only)**
- Ubuntu 24.04, 4 vCPU, 7.8 GB RAM (~3.9 GB free), no GPU, 93 GB free disk.
- The service runs as its own user under `/opt/story-factory`, with `Nice=19`, `IOSchedulingClass=idle`,
  `CPUQuota≈100%`, `MemoryMax≈2G`.
- All heavy work runs on Modal.

**Compute budget per month**
- **Modal:** the free $30. Measured on L40S:
  - Wan 2.2 Lightning, 480p, 41 frames: ~25–30 s a clip.
  - A Short costs ~$0.40–0.50 all-in.
- **Cloudflare Workers AI:** 10,000 neurons/day. FLUX.2 klein 4B costs roughly 150 neurons per 768×1344 image
  (estimate; the ledger should measure it), so about 50 images a day. Use it for Shorts keyframes.
- **Gemini free tier:** scripts, story research, image QA, metadata.

**YouTube**
- Upload through the Data API from a new Cloud project on the owner's Google account, into a new Brand channel.
- Unaudited projects upload private: apply for the audit on day 1. Until it's approved, uploads go private and
  Telegram gets the links.
- If the audit is denied, add a headless-browser "make public" path later, not in v1.

**Kaggle:** unavailable (second accounts get banned).

## 4. Pipeline (decided)

```
story picker → script → beat plan → keyframes → keyframe QA → motion clips → clip QA
  → narration → music → (optional) foley → cut → final QA → metadata → upload → Telegram
```

### 4.1 Story picker
- **Sources:**
  - an LLM brainstorm within the content families, checked against Wikipedia for true stories;
  - outlier research: YouTube Data API search for high-view anime and animated story Shorts and long videos.
- **Selection:** keep a backlog, dedupe against everything already made, and score each candidate for emotional
  pull, visual potential and how well it fits a long version.
- **Pairing:** the weekly long story is chosen first. That week's Shorts include 1–2 teasers of it, plus standalone
  stories.

### 4.2 Script and beat plan (Gemini)
- **Shorts:** 90–130 words. **Long:** 1,100–1,600 words, in 3–5 chapters.
- **Fact check:** a second pass lists every claim in a true story and drops or softens any it can't support.
- **Beat plan:**
  - Each beat has its exact narration words, the cast present, an image prompt, a motion prompt, and a "motion or
    pan" flag (long videos).
  - Each story gets a cast list with descriptions. Character reference images are generated once per story, and once
    per recurring character across the series.
- **Lessons from the spikes:**
  - Never write metaphors that a model can draw literally. "Cracks spider across" produced a spider.
  - People-free beats use the scenery-only style suffix, or the model adds faces.
  - Motion prompts must state what does *not* change: "stays lying down", "mouth stays closed", "the tool keeps its
    shape".

### 4.3 Keyframes
- **Shorts:** Cloudflare FLUX.2 klein 4B through multipart `input_image_0..n`, with head-and-shoulders crops of the
  cast references, not full-body shots (a full body copies the standing pose). Two candidates per beat.
- **Long:** the same model on Modal, or the best image model found in §5, so Cloudflare's daily cap stays with
  Shorts.
- **QA:** a vision LLM scores the candidates for prompt match, cast match, anatomy and artifacts (extra heads,
  morphing), and picks one or regenerates.
- **Variety rule:** no more than two consecutive close-ups of the same subject. The spike had too many front-facing
  dog portraits.

### 4.4 Motion (Modal)
- **Model:** Wan 2.2 I2V Enhanced Lightning v2 (14B) via Wan2GP, pinned to the commit used in the spike, with
  `temporal_upsampling: rife2` (32 fps), upscaled to 1080×1920 with Real-ESRGAN.
- **Clip length:** from the beat's narration length; frames = 4n+1, from 41 up to 81. The cut stretches at most
  1.25× and never freezes for more than 0.3 s.
- **Long videos:** only beats flagged "motion" (~30–40%) get Wan. The rest get a slow pan or zoom on the keyframe,
  plus light parallax.
- **QA:** sample frames per clip and have the vision LLM look for morphing, extra limbs, characters acting against
  the prompt, or literal metaphors. Re-render once with a new seed and a tightened prompt, then fall back to a pan.

### 4.5 Narration, music, foley
- **Narration:** Qwen3-TTS Base clones the fixed narrator for each sentence, with 0.28 s gaps.
- **Music:** ACE-Step 1.5 turbo, with a caption per story mood. The track is at least as long as the video. Long
  videos get one track per chapter, crossfaded.
- **Foley:** optional, adopted only if §5 shows it helps. Ambient sound (rain, trains, wind, birds) at low level.

### 4.6 Cut, packaging, publish
- **Cut:** Modal CPU, 1080×1920 for Shorts and 1920×1080 for long videos (keyframes made at 16:9 for long), 30 fps,
  loudness −14 LUFS.
- **Metadata:** Gemini writes the title, description and tags.
- **Long-video thumbnail:** the best keyframe plus 2–4 large title words, rendered with Pillow.
- **Publish:** a Short daily at 23:00 UTC and the long video on Saturdays at 15:00 UTC (both configurable). Keep a
  buffer of 2 Shorts and 1 long video. Mark synthetic content where the API supports it.
- **Telegram:** each upload, a daily summary with quota and credit left, and failures.

### 4.7 Operations
- **Shape:** one Python app with a resumable state machine per video, run by a systemd producer service plus a timer.
- **Secrets:** in `/opt/story-factory/.env` with mode 600 (Modal token, CF token, Gemini key, YouTube OAuth,
  Telegram).
- **Storage:** work files are deleted 7 days after upload, and only JSON is kept.
- **Code:** a local git repo at `C:\projects\idea\story-factory`, deployed by a script. The spike code in
  `C:\projects\idea\spike` is the starting point (`modal_spike.py`, `modal_v2.py`, `cf_keys.py`).

## 5. Quality push: test before adopting

Each candidate is an A/B test against the current baseline on the same story. A candidate is adopted only if it wins
on a side-by-side the builder judges from sampled frames or audio stats. Taste-heavy calls go to the owner as a
before/after pair. The tests, in order of expected payoff:

1. **Motion resolution:** Wan Lightning at 720p native vs 480p + ESRGAN. Measure the cost per clip.
2. **Upscaler:** Real-ESRGAN `realesr-animevideov3`, which is made for anime, vs `general-x4v3`.
3. **Keyframe model:** FLUX.2 klein 4B (Cloudflare) vs larger open models on Modal (FLUX.2 dev, Qwen-Image) for
   painterly quality and character consistency.
4. **Foley:** ambient sound design (an open video-to-audio model with a license that allows commercial use) vs
   music-only.
5. **Transitions and grade:** soft dissolves on scene changes, plus one shared color grade per video.
6. **Script:** a stronger hook and emotional beats. Test hook variants on retention once real analytics exist.

## 6. One-time owner setup (the builder writes the steps)

Already done: the Modal account and token (profile `riaznur96`, limits set), and the Cloudflare account and token.
Still needed:
1. A Google Cloud project: a Gemini API key, YouTube Data API v3 enabled, an OAuth client, and the audit
   application.
2. A new YouTube Brand channel, plus one OAuth sign-in. The builder proposes the name and branding.
3. A Telegram bot through @BotFather, then send it /start.

## 7. Left to the builder

Prompts, thresholds, retries, module layout, the test strategy, the channel name proposal, and swapping between
equivalent free providers, as long as the anti-goals hold.
