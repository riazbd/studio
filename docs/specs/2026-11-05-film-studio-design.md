# Fading Light Tales: film studio design

Date: 2026-11-05. Owner handed every research, planning and design decision to me ("প্ল্যান, সিদ্ধান্ত তোমার").
Everything below is my call. It replaces the "one AI Short a day" model of `2026-11-04-shorts-factory-design.md`;
the hard constraints of that spec still hold: $0 spend, fully hands-off, permissive licenses only, never touch
Milo & Luna.

## 1. Why the model changes

Evidence from the research report (`../reports/ইউটিউব ফেসলেস চ্যানেল বিশ্লেষণ.md`) and the 2026-11-05 checks:

- YouTube's inauthentic-content policy (clarified July 2026) targets templated storylines, AI clips stitched without
  story structure, emotional formulas, and mass production. Enforcement is channel-level. A daily AI Short is in the
  highest-risk class; AI fiction story channels and a 588k Bible-story channel were demonetized.
  Researched, original, directed work with varied formats is what holds up.
- Money comes from long-form: Shorts RPM is $0.07-0.20. Healthy channels keep Shorts at 25-40% of uploads.
- Packaging is judged on watch time, not CTR. Series and a recognisable voice give viewers a reason to subscribe.
- A Gemini review of our own e2e Short found what viewers will see: the same man drawn twice in one frame, a dog
  smiling while the narration announces a death, and the dog changing breed in the last shot. Consistency and
  emotional accuracy are the main quality gaps, not resolution.

## 2. The channel

- **Format:** one hand-painted animated film a week, 10-14 minutes, published Saturday 15:00 UTC.
  Two Shorts a week are cut from that film (Sunday and Wednesday 23:00 UTC) and point to it. Shorts are trailers,
  not separate productions.
- **Host:** the Lantern Keeper, an old storyteller who sits under the lone tree on the hill from the logo. He opens
  each film (about 20 s, in his own scene) and closes it (about 20 s, then a 20 s end screen). His lines are written
  fresh for every film; only the sign-off "...and the light fades." repeats. The narrator voice is his voice.
- **Series:** films rotate between two series so the channel never looks templated:
  - *True Tales*: researched true stories (loyal animals, quiet heroes, survival). Every fact comes from sources;
    the description lists them.
  - *Old Legends*: public-domain folktales and legends from many cultures, retold with an original angle.
  Each series has its own grade and title-card colour; the story picker never makes the same series twice in a row.
- **Honesty:** every upload declares synthetic media; the description says the film is illustrated and narrated
  with AI and lists sources. No invented "true" stories, no fake facts, no manipulative formulas.

## 3. Production pipeline (slow, resumable, one film a week)

A film moves through these steps. Each step is resumable (existing `VideoStore` model) and may take a day; the
producer starts a new film as soon as the previous one is ready, so there is always about a week of slack.

1. **story**: brainstorm (existing picker + outliers + dedupe), forced series alternation, sources (Wikipedia for
   true stories; for legends the model names the tradition and the oldest known telling).
2. **bible**: from the sources, a story bible: fact list (true stories), cast with fixed visual descriptions and the
   emotional arc of each character, locations with fixed descriptions, era, palette.
3. **outline**: a beat sheet with a retention structure: cold open with a promise (0-30 s), host intro, 3-5
   chapters each with its own turn, a re-hook every 60-90 s, a midpoint turn, climax, resolution, what happened
   after (true stories), host outro.
4. **draft** the narration from the outline (1,400-1,900 words).
5. **writers' room**: a separate critic pass scores the draft against a rubric (hook, clarity, emotional curve,
   concrete paintable imagery, pacing, factual fidelity against the bible, no formula/manipulation). Below 8/10 on
   any item: revise with the notes, at most 2 rounds; keep the best version.
6. **design**: reference sheets for every cast member (existing cast library) and every location (new). Each beat
   names its location, so keyframes get both the character and the location reference.
7. **storyboard**: beats as today, plus `location`, `expression` (per visible character), `camera`
   (static / push_in / pull_out / pan_left / pan_right / parallax), `ambience` and `sfx` cues.
8. **keys**: keyframes as today (Cloudflare free quota first, Modal fallback). The vision QA rubric adds: each cast
   member appears at most once, matches the reference (species, breed, clothes), shows the storyboard expression,
   and the place matches the location reference.
9. **voice**: as today (Qwen3-TTS clone, whisper alignment), per chapter.
10. **motion**: Wan 2.2 for at most 35% of beats (action); every other beat gets a 2.5D parallax move from a depth
    map (Depth Anything V2 Small, Apache-2.0) instead of a flat pan.
11. **sound**: ambience beds and spot effects from the Sonniss GDC bundles (royalty free, monetized YouTube
    explicitly allowed, no attribution; only ML training is banned and we do not train), indexed by file name on
    the VPS; the LLM picks files for each scene and beat from the index. Music per chapter (ACE-Step) ducked under
    the voice.
12. **cut**: logo bumper (2.5 s), chapter title cards in the brand font (Cinzel), dissolves, J-cuts (next scene's
    ambience leads by 0.5 s), end screen (20 s, Lantern Keeper still with space for YouTube end-screen elements),
    -14 LUFS.
13. **review**: automatic checks (freezes, black frames, loudness, A/V length) plus a Gemini "director" that
    watches the whole film (Files API, free) and returns scores and timestamped problems. Problems are mapped to
    beats; up to 8 flagged beats are re-rendered once (new seeds, notes added to the prompt) and the film is recut.
    A film that still scores below 6 on visuals or story is not published; the producer reports it.
14. **package**: a dedicated key-art render for the thumbnail (3 candidates, Gemini picks the most legible at
    small size), 2-4 words of title text in Cinzel; three title options scored by the critic, the best is used;
    description with chapters, sources, AI disclosure.
15. **shorts**: the LLM picks two 35-55 s segments that stand alone (hook in the first line). Their beats are
    re-rendered vertically (same prompts, refs and seeds; vertical keyframes and motion), the narration audio is
    reused, captions burned in, last 2 s say "Full story on the channel".

## 4. Budget (Modal, after ~$6.5/month storage; ~$17.5 usable)

Per film (estimates from measured rates): keyframes on Modal fallback ~$0.7, motion (~40 Wan clips) ~$2.0,
parallax depth ~$0.1, voice ~$0.2, music ~$0.3, cut + review recut ~$0.3: about $3.6. Two derived Shorts about
$0.35 each. Four films and eight Shorts: ~$20 worst case, so the ledger's existing stop line governs: when money is
short, the Shorts of a film are skipped before the next film is delayed. Cloudflare's free quota is used first
for keyframes, which pulls the real number well below the worst case.

## 5. Out of scope now

Multi-language audio tracks (the Data API cannot upload them), captions upload (needs another scope), A/B
thumbnail tests (Studio only), community posts.

## 6. What stays

Resumable steps, ledger, budget waits, Telegram, audit-gated uploads, cast library, Qwen3-TTS narrator, Wan 2.2,
ESRGAN general upscaler, grade.
