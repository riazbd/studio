# Voice narration: what makes explainer narration engaging, and how to direct AI TTS (Gemini TTS first)

Research date: 2026-11-09. All claims carry a source URL. Where a claim comes only from a blog, vendor or forum post, that is said.

## What makes documentary/explainer narration engaging (expert technique + measured speaking rates of top explainer channels)

### Takeaway
Coaches describe engaging narration as conversational, not announcer-like. The narrator stresses the "operative" (new-information) words, varies pace on purpose, and pauses before complex or key words. My own measurement from YouTube caption tracks (Nov 2026) shows top explainer channels spread widely, from about 140 to 205 words per minute (WPM) of speech time:
- PolyMatter ~140
- Kurzgesagt ~150
- Business Casual ~165
- Wendover ~182
- Economics Explained ~200 (the closest comparable for an economics channel)
- Johnny Harris ~107–172, depending on format

### Cited Findings
**Delivery technique (coaching / journalism-teaching sources)**
- Operative words are the words that would still give the listener the gist if you read only them, usually the who/what/where/when/why/how words. Proper names should be marked (stressed) the first time they appear. — [LibreTexts, Journalism 2.0 (Briggs), Voice-overs](https://socialsci.libretexts.org/Bookshelves/Communication/Journalism_and_Mass_Communication/Journalism_2.0%3A_How_to_Survive_and_Thrive_(Briggs)/12%3A_Writing_Scripts_Doing_Voice-overs/12.03%3A_Voice-overs); [LibreTexts JCCC version](https://socialsci.libretexts.org/Courses/Johnson_County_Community_College/Digital_Journalism_for_Communities/13%3A_Writing_Scripts_Doing_Voice-overs/13.03%3A_Voice-overs)
- Emphasis levers are volume, rhythm, tempo and pitch. You can pause before a word, after it, or both. A pause works especially well before a complex or technical word. Slow down in dense sections and stretch the vowel of a key word. (Search-snippet level; the coaching pages returned were Edge Studio and voice-talent pages.) — [Edge Studio](https://edgestudio.com/?p=69298); [Berkeley J-School: Standups and Voice-overs](https://multimedia.journalism.berkeley.edu/tutorials/standups/)
- Emphasis must not sound mechanical. If it sounds like you are reading a script and deliberately stressing some words, the whole piece suffers. Pause at natural points in the sentence instead of obeying every punctuation mark. Read the script aloud several times before recording. — [Berkeley J-School](https://multimedia.journalism.berkeley.edu/tutorials/standups/); [LibreTexts](https://socialsci.libretexts.org/Bookshelves/Communication/Journalism_and_Mass_Communication/Journalism_2.0%3A_How_to_Survive_and_Thrive_(Briggs)/12%3A_Writing_Scripts_Doing_Voice-overs/12.03%3A_Voice-overs)
- A documentary-voice page warns against a constant, smooth pace, which makes viewers feel they are watching TV rather than real life. A reviewer criticised a narrator who paused mid-sentence and sounded like an audiobook. — [voiceovers.co.uk documentary](https://www.voiceovers.co.uk/recordings/documentary/) (search-snippet level)

**Measured speaking rates (my measurement, 2026-11-09)**
- Method: I downloaded YouTube caption tracks (json3; ASR "en-orig" and, where present, uploader "en") with yt-dlp for each channel's latest long-form uploads. WPM = caption words ÷ (last caption end − first caption start). The span includes music beds, pauses, sponsor reads and interview clips, so it slightly *understates* pure narration rate. Video metadata comes from YouTube via yt-dlp. Video URLs are below.

| Channel | Video (upload date, length) | Words | WPM (speech span) |
|---|---|---|---|
| Kurzgesagt | [How I Survived Late-Stage Cancer](https://www.youtube.com/watch?v=5_Fayfx2NUM) (2026-10-27, 14:54) | 2,222 | 149.6 |
| Kurzgesagt | [We Finally Know More About Humanity's First Civilization](https://www.youtube.com/watch?v=_y9JuojAIg0) (2026-10-08, 17:30) | 2,621 | 150.1 |
| Kurzgesagt | [AI Just Crossed the Terrifying Line](https://www.youtube.com/watch?v=ujkD4SxPKOI) (2026-10-05, 21:44) | 3,285 | 153.1 |
| Kurzgesagt | [You Will Only Like Half of This Video](https://www.youtube.com/watch?v=PXbVn-f_wuM) (2026-10-20, 3:33) | 486 | 141.3 |
| PolyMatter | [How America's 4,488 Banks Work](https://www.youtube.com/watch?v=Jz5L3X453Jw) (2026-07-03, 16:04) | 2,316 | 144.4 |
| PolyMatter | [Why the Average New Car Costs $50,000](https://www.youtube.com/watch?v=QEVTeJtzJFo) (2026-07-24, 16:28) | 2,131 | 129.5 |
| PolyMatter | [Can Switzerland Stay Neutral?](https://www.youtube.com/watch?v=Y2v6rAK6pZs) (2026-05-29, 17:29) | 2,446 | 140.1 |
| PolyMatter | [The Entry-Level Job Crisis](https://www.youtube.com/watch?v=j2QEieIiiXg) (2026-06-12, 19:39) | 2,731 | 139.2 |
| Business Casual | [The War of Dirty Tricks (Branson vs BA)](https://www.youtube.com/watch?v=yn9huAoV3R0) (2020-02-08, 11:37) | 1,929 | 166.2 |
| Business Casual | [J.P. Morgan Documentary](https://www.youtube.com/watch?v=5jjdErDkDZE) (2020-06-25, 40:21) | 6,625 | 164.4 |
| Johnny Harris | [The REAL reason China built so much](https://www.youtube.com/watch?v=axRhjqd-rus) (2026-10-15, 50:25) | 8,569 | 171.7 |
| Johnny Harris | [Why Egypt Guards This River With an Army](https://www.youtube.com/watch?v=20CgG5pUv9Q) (2026-11-07, 41:27) | 4,422 | 106.8* |
| Johnny Harris | [The world's most extreme places, explained](https://www.youtube.com/watch?v=WFzFT2wW9sI) (2026-09-24, 3:00:24, compilation) | 24,431–25,840 | 135–143 |

| Wendover Productions | [Why There Are So Many Different Hotel Brands](https://www.youtube.com/watch?v=Fz9vY4DVCQ8) (2026-11-06, 20:02) | 3,636 | 181.4 |
| Wendover Productions | [Why Botswana Got So Wealthy](https://www.youtube.com/watch?v=PXuQ5ZEBfTA) (2026-09-30, 18:42) | 3,437 | 183.5 |
| Economics Explained | [Living Paycheck to Paycheck? So Is Everyone Else](https://www.youtube.com/watch?v=FZWLIOKUcIo) (2026-10-18, 17:31) | 3,562 | 203.3 |
| Economics Explained | [Why Argentina Wants the World's Corrupt Billionaires](https://www.youtube.com/watch?v=deQXeIhyhc4) (2026-11-01, 16:30) | 3,245 | 196.6 |
| Economics Explained | [How China Is Restarting Its Economy](https://www.youtube.com/watch?v=vQodCxq7b9g) (2026-10-28, 13:50) | 2,900 | 209.7 |

\*The Egypt figure is probably pulled down by long on-location / music / interview stretches. Johnny Harris's format mixes narration, on-camera talk and interviews, so his pure narration rate is not isolated here.
- Wendover and Economics Explained figures come from ASR ("en-orig") tracks only. A third Wendover video ([Waymo vs Tesla](https://www.youtube.com/watch?v=2hx9r7JE6mg)) was blocked by YouTube rate limiting (HTTP 429).
- Published benchmarks: one script-writing blog estimates explainer narration at ~140–160 WPM and documentary narration at ~130–150 WPM (estimate, not a measurement). — [FlashToolbox](https://flashtoolbox.com/blog/youtube-script-words-per-minute)
- A study of radio news bulletins found averages from 168 WPM (English, BBC) to 210 WPM (Spanish, RNE). — [Wikipedia: Speech tempo](https://en.wikipedia.org/wiki/Speech_tempo)
- Kurzgesagt's main-channel narrator is Steve Taylor (fan wiki / IMDb). — [IMDb](https://www.imdb.com/title/tt6169222/characters/nm8525732/)

### Inferences
- No single "right" pace exists. Successful channels range from deliberate (PolyMatter ~140, Kurzgesagt ~150) to fast (Wendover ~182, Economics Explained ~200). Each channel is internally consistent: Kurzgesagt 141–153, PolyMatter 129–144, Economics Explained 197–210.
- A reasonable target for an AI-narrated economics explainer is **~150–180 WPM speech-span**, between the calm (Kurzgesagt) and the brisk (Wendover/EE) styles. That is fast enough to avoid "slow audiobook" delivery and slow enough for number-heavy passages. PolyMatter slows to ~130 on its most number-dense topic (car prices), which matches the coaching advice to slow down for dense material.
- Planning rule: script length ≈ 165 words × target minutes (e.g. ~1,650 words for a 10-minute video). This is my derivation from the table above. Then measure Gemini's actual output WPM per chunk and adjust the `style` ("speaking a bit faster", "speaking slowly") if it falls outside the band.

### Gaps
- No published WPM for any of these channels; all figures above are my own caption-based measurements. Samples are small (2–4 videos per channel).
- The measurement does not separate narration from pauses. Measuring pitch range or pause length per channel would need audio analysis, which I did not do.
- No authoritative source found on "smile in the voice" for documentary narration specifically.

## Research on narration and listener engagement/comprehension (speech rate, prosody, voice perception, AI vs human 2023–2026)

### Takeaway
Wider pitch range and more loudness variation correlate with charisma and with YouTuber success. Faster speech correlated with longer viewing in MOOC data, though that comes from secondary sources and is correlational. Recent studies find no clear retention penalty for synthetic voices. Perceived human-likeness, which drives motivation, is what matters, and modern AI voices can be rated as trustworthy as or more trustworthy than human ones.

### Cited Findings
- Berger, Niebuhr & Zellers (Interspeech 2019), "A Preliminary Study of Charismatic Speech on YouTube": greater pitch range and greater intensity (loudness) variation correlated with higher subscriber counts. It was small and exploratory: about ten minutes of speech from five English and five North American YouTubers. — [ISCA Archive](https://www.isca-archive.org/interspeech_2019/berger19_interspeech.html)
- Guo, Kim & Rubin (2014), edX MOOC study of ~6.9M viewing sessions from ~128k students: faster-speaking instructors (up to ~254 WPM) held viewers about twice as long as slow ones (<166 WPM). The differences shrink or disappear after ~12 minutes, and engagement drops sharply after ~6 minutes. These are secondary summaries; I did not retrieve the original paper. — [MIT News](https://news.mit.edu/2014/what-69-million-clicks-tell-us-about-how-fix-online-education); [UMD video guidance](https://pm.umd.edu/2020/12/09/video-production-guidance/); [Delta State summary PDF](https://www.deltastate.edu/fordctl/wp-content/uploads/sites/71/2019/09/Viewer-Retention-in-Videos.pdf)
- Real vs AI instructors and human vs synthetic voices (2×2 experiment, N=130, *Education and Information Technologies*, 2026): voice type had no direct effect on motivation or knowledge retention. AI-generated instructors were perceived as less human-like, which lowered motivation and indirectly hurt retention. — [Springer](https://link.springer.com/article/10.1007/s10639-026-14085-y)
- QMUL / *PLOS One* (Oct 2025, "Voice clones sound realistic but not (yet) hyperrealistic", co-led by Nadine Lavan): voice clones can sound as realistic as human voices, though there was no "hyperrealism" effect. Both cloned and fully synthetic AI voices were rated **more dominant** than human voices, and some were rated **more trustworthy**. — [QMUL news](https://www.qmul.ac.uk/news/latest-news/2025/science-and-engineering/se/ai-generated-voices-now-indistinguishable-from-real-human-voices.html)
- A 2025 study (ResearchGate) compared AI- and human-generated voices and avatars on engagement and cognitive load. I saw only its title, not its findings. — [ResearchGate](https://www.researchgate.net/publication/392770810_AI_versus_human-generated_voices_and_avatars_rethinking_user_engagement_and_cognitive_load)
- Claims attributed to "Mak & Zhang (2024)" (human voices beat synthetic on learning) and "Fan et al. (2025)" (human emotional voices more authentic) appear only in a vendor blog. **Unverified.** — [unmixr blog](https://unmixr.com/ai-vs-human-voiceover-in-2025-can-synthetic-voices-replace-real-narration/)

### Inferences
- For TTS direction, *variation* is the lever the evidence supports: pitch range and loudness contrast. Monotone delivery is the main risk.
- Speech rate: the MOOC data points the same way as top explainer channels. Brisk delivery is fine. Gemini output that sounds slow (<130 WPM span) is probably a liability.

### Gaps
- No 2023–2026 study found that specifically measures *YouTube retention* for AI vs human narration.
- I found no primary, verifiable study on voice gender/age effects on explainer engagement.

## Gemini TTS: official controls, prompt formats, voices, limits, consistency, known problems

### Takeaway
As of November 2026 the current models are **Gemini 3.8 Flash TTS** (`gemini-3.8-flash-tts`) and **3.8 Flash-Lite TTS** (`gemini-3.8-flash-lite-tts`), announced around 22–24 Sept 2026. The prompting model changed:
- The `text` is spoken **verbatim**.
- Delivery goes in a short per-turn `speech_metadata.style` string.
- Momentary vocal events use **angle-bracket** inline tags (`<short pause>`, `<sigh>`).
- Emphasis uses CAPITALISED words.
- A persistent persona is made with **Voice design** (`voice_...` ID).

The older long "Audio Profile / Scene / Director's Notes" prompts from 3.1/2.5 are now officially called the most common cause of voice drift. Voice drift inside a single long request (~every 2 minutes or ~1,900 characters) is a widely reported, unresolved bug on 3.8.

### Cited Findings
**Models and status**
- AI Studio docs list `gemini-3.8-flash-tts` ("studio-grade work, complex multi-speaker dialogue, heavy vocal tags, and long-form narration") and `gemini-3.8-flash-lite-tts` (faster, lower-cost, high-volume; "replaces `gemini-3.1-flash-tts-preview`"), plus the previews `gemini-3.1-flash-tts-preview` and `gemini-2.5-pro-preview-tts`. — [Google AI Studio docs: Speech generation](https://aistudio.google.com/docs/speech-generation)
- Cloud Text-to-Speech docs still list `gemini-3.1-flash-tts-preview`, `gemini-2.5-flash-tts`, `gemini-2.5-flash-lite-preview-tts` (single-speaker only) and `gemini-2.5-pro-tts` ("High control for structured workflows" such as podcasts and audiobooks). The same page carries a note that 3.8 Flash / Flash-Lite TTS are "Generally Available", but its model tables do not list them yet. — [Google Cloud TTS: Gemini-TTS](https://docs.cloud.google.com/text-to-speech/docs/gemini-tts)
- Launch coverage: 3.8 Flash TTS supports 130 languages and Flash-Lite 101. It offers 2,000+ voices, voice creation from natural-language prompts, and voice cloning from ~30 s of audio (blocked in UK/EEA). Google claims #1 on Hume AI's Voice Design Benchmark (71.4), a Google-reported figure. — [AlternativeTo](https://alternativeto.net/news/2026/9/google-unveils-gemini-3-8-flash-tts-model-letting-you-design-expressive-audio-experiences/); [DataNorth](https://datanorth.ai/news/google-releases-gemini-3-8-flash-tts); [Mixed News (UK block)](https://mixed-news.com/en/?p=34782); [Inside (zh)](https://www.inside.com.tw/article/42485-google-gemini-3-8-flash-tts-audio-generation-2026)
- Since 18 Sept 2026, access to 2.5 TTS models is limited to users who used them before (third-party article). — [laozhang blog](https://blog.laozhang.ai/en/posts/gemini-3-8-flash-tts-api.md)

**Free tier and price (third-party summary of Google's pricing page)**
- Both 3.8 TTS models are on the free tier: input and output "free of charge" on Standard. No per-model RPM/RPD is published; check AI Studio. Paid Standard pricing: Flash $9 per 1M audio tokens (~$0.0135/min) and Flash-Lite $6 per 1M (~$0.009/min) through 31 Dec 2026, doubling on 1 Jan 2027. Audio runs at 25 tokens/s. — [laozhang blog](https://blog.laozhang.ai/en/posts/gemini-3-8-flash-tts-api.md)

**Voices (30 prebuilt, official descriptors)**
- Zephyr–Bright, Puck–Upbeat, Charon–Informative, Kore–Firm, Fenrir–Excitable, Leda–Youthful, Orus–Firm, Aoede–Breezy, Callirrhoe–Easy-going, Autonoe–Bright, Enceladus–Breathy, Iapetus–Clear, Umbriel–Easy-going, Algieba–Smooth, Despina–Smooth, Erinome–Clear, Algenib–Gravelly, Rasalgethi–Informative, Laomedeia–Upbeat, Achernar–Soft, Alnilam–Firm, Schedar–Even, Gacrux–Mature, Pulcherrima–Forward, Achird–Friendly, Zubenelgenubi–Casual, Vindemiatrix–Gentle, Sadachbia–Lively, Sadaltager–Knowledgeable, Sulafat–Warm. — [AI Studio docs](https://aistudio.google.com/docs/speech-generation)
- Gender split: female voices are Achernar, Aoede, Autonoe, Callirrhoe, Despina, Erinome, Gacrux, Kore, Laomedeia, Leda, Pulcherrima, Sulafat, Vindemiatrix and Zephyr. Male voices are Achird, Algenib, Algieba, Alnilam, Charon, Enceladus, Fenrir, Iapetus, Orus, Puck, Rasalgethi, Sadachbia, Sadaltager, Schedar, Umbriel and Zubenelgenubi. — [Cloud TTS docs](https://docs.cloud.google.com/text-to-speech/docs/gemini-tts)
- An Extended Voice Library adds hundreds more voices, filterable by language, region, accent, gender, pitch, persona, contexts and type. Custom voices come from Voice design, Voice replication or Voice remixing. — [AI Studio docs](https://aistudio.google.com/docs/speech-generation)

**Gemini 3.8 prompting (official, AI Studio docs)**
- "Gemini 3.8 TTS treats the `text` field strictly as a verbatim transcript." Style is set per turn in `speech_metadata`. — [AI Studio docs](https://aistudio.google.com/docs/speech-generation)
- Official structure:
  1. sustained delivery goes in `style`, momentary sounds go inline in angle brackets;
  2. pacing comes from punctuation/ellipses, `<short pause>` / `<long pause>`, and style such as "speaking slowly";
  3. prosody/pitch is set via `style`, and the script is split into turns when prosody changes;
  4. emphasis comes from capitalising key words;
  5. vocal bursts use `<laugh>`, `<sigh>`, `<cough>`, `<gasp>`, `<whispering>`;
  6. backchannels use pipe-wrapped `|oh really?|`;
  7. for consistency, design the persona up front, test with an empty style, and add short style strings only when needed.
  — [AI Studio docs](https://aistudio.google.com/docs/speech-generation)
- Exact official examples:
  - single speaker: text `"Have a wonderful day!"` with style `"cheerful and friendly"`;
  - multi-speaker: `"Wait... <short pause> look under that fallen log! Is that a blue-spotted salamander?"` (speaker "Dr. Anya", style `"whispered urgently"`) and `"<gasp> No way! <laugh> We've been searching for this species all season!"` (speaker "Liam", style `"warm and enthusiastic"`);
  - emphasis: `"This is a VERY important point!"` and `"It was a VERY long day <sigh> ... nobody listens anymore."`
  - other style values: "out of breath", "whispers", "sarcastic", "speaking rapidly", "high pitch, cheerful and excited inflection", "monotone and flat", "casual, friendly", "muttering, then reassuring".
  — [AI Studio docs](https://aistudio.google.com/docs/speech-generation)
- Request shape: each text item in `content` carries `annotations` with a `speech_metadata` object (`speaker`, `style`). For a single speaker use `"speech_config": [{"voice": "Kore"}]`; for multi-speaker use `"speech_config": {"speakers": [{"speaker": "Joe", "voice": "Puck"}, {"speaker": "Jane", "voice": "Kore"}]}`. Samples use the Interactions API with `model: gemini-3.8-flash-tts`. — [AI Studio docs](https://aistudio.google.com/docs/speech-generation)
- Tags: about 35–40 recommended tags, all human vocalisations, breaths and pauses (e.g. `<laugh>`, `<sigh>`, `<breath>`, `<cough>`, `<throat-clearing>`, `<whispers>`, `<sob>`, `<short pause>`, `<long pause>`). Avoid non-vocal sound effects (applause, thuds). For non-English transcripts, keep the tags in English. — [AI Studio docs](https://aistudio.google.com/docs/speech-generation)
- Official anti-patterns: "Long-form "Audio Profile" paragraphs and multi-bullet "Director's Notes" carried over from earlier models" are "the most common cause of voice drift". Do not add meta-instructions like "maintain identical timbre" or "do not switch speaker identity", which increase drift. Do not put age, gender, names or permanent accents in `style`; use a different voice. Keep style empty or one short constant string across turns. Write natural transcripts, with realistic disfluencies where suitable. Split long responses into shorter turns rather than strengthening style prompts. — [AI Studio docs](https://aistudio.google.com/docs/speech-generation)
- Migration notes (third-party): stage directions leave the text, inline tags narrow to vocal events, persona blocks become a designed voice, and old prefixes like "Say cheerfully:" or "Speaker 1:" are now **spoken aloud**. Pronunciation fix: IPA inside slashes. — [laozhang blog](https://blog.laozhang.ai/en/posts/gemini-3-8-flash-tts-api.md)
- Multi-speaker: up to 2 speakers per request, prebuilt voices only. Custom voices in dialogue must be synthesised turn by turn. Output is WAV 24 kHz/16-bit mono (unary) or raw PCM `audio/l16` 24 kHz (streaming). Voice design supports 200 stateful voices per project, kept 1 year after last use; `voicekey_` voices last 7 days. — [AI Studio docs](https://aistudio.google.com/docs/speech-generation)

**Older generation (2.5 / 3.1 preview, still documented in Cloud TTS) — prompt formats**
- Cloud TTS: "ensure all three of the following components are consistent": Style Prompt ("primary driver of the overall emotional tone and delivery"), Text Content ("An evocative phrase that is emotionally consistent with the style prompt will produce much more reliable results than neutral text") and Markup Tags (for "a specific, localized action", not overall tone). Be specific: "Speak like a 1940s radio news announcer" beats "Speak in an old-fashioned way". — [Cloud TTS docs](https://docs.cloud.google.com/text-to-speech/docs/gemini-tts)
- Cloud TTS example style prompts: "Narrate this in the calm, authoritative tone of a nature documentary narrator."; "You are having a casual conversation with a friend. Say the following in a friendly and amused way."; "React with an amused laugh" (better than `[laughing]` alone). — [Cloud TTS docs](https://docs.cloud.google.com/text-to-speech/docs/gemini-tts)
- Cloud TTS square-bracket tags, with documented behaviour:
  - non-speech sounds: `[sigh]`, `[laughing]`, `[uhm]`;
  - style modifiers: `[sarcasm]`, `[robotic]`, `[shouting]`, `[whispering]`, `[extremely fast]`;
  - "vocalized adjectives" such as `[scared]`, `[curious]`, `[bored]`, where the word itself may be spoken ("likely an undesired side effect");
  - pauses: `[short pause]` ≈250 ms (comma), `[medium pause]` ≈500 ms (sentence break), `[long pause]` ≈1000 ms+ ("Avoid overuse").
  - The page warns: "A tag you assume is a style modifier might be vocalized. Always test." — [Cloud TTS docs](https://docs.cloud.google.com/text-to-speech/docs/gemini-tts)
- Cloud TTS limits: text ≤4,000 bytes; prompt ≤4,000 bytes; combined ≤8,000 bytes; output ~655 s, after which it is truncated; input 8,192 / output 16,384 tokens. In streaming, "The `prompt` field must be set in the first input chunk". Vertex AI ignores `temperature`, `top_k` and `top_p`. A Media Studio "Speed" control is available (<1 slower, >1 faster), and "Controlling delivery speed helps to ensure more accuracy in pronunciation". — [Cloud TTS docs](https://docs.cloud.google.com/text-to-speech/docs/gemini-tts)
- Google's 3.1 Flash TTS prompting post (fofr, Google AI, 15 Apr 2026): "A good prompt includes a few key elements before the transcript": Audio profile, Scene, Director's notes, plus Sample Context, then `#### TRANSCRIPT`. The example uses headers `# AUDIO PROFILE: Jaz R.`, `## THE SCENE: The London Studio`, Director's notes covering style/accent/pacing, and transcript lines like `[excitedly] Yes, massive vibes in the studio!`. Square-bracket tags; "There are no limits to the tags you can use". Advice: "keep the script and the direction coherent", "don't overspecify", "give the model space to fill in the gaps", and use specific accents ("British English accent as heard in Croydon, England"). — [dev.to / Google AI](https://dev.to/googleai/how-to-prompt-gemini-31s-new-text-to-speech-model-24bb); [Google blog: Gemini 3.1 Flash TTS](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-3-1-flash-tts)
- LiveKit's tested guide for 3.1 Flash TTS (27 Apr 2026):
  - What worked: a preamble saying the sections are direction only ("Speak ONLY the lines under #### TRANSCRIPT"); the exact `#### TRANSCRIPT` delimiter; short labels (`PERFORMANCE`, `CONTEXT`); scenes of 2–3 concrete sentences; commas between tagged clauses; 1–2 ellipses and one em-dash per utterance; documented emotional tags (warmly, thoughtfully, sighs, gently, soft laugh, cheerfully).
  - What failed: a `### DIRECTOR'S NOTES` header was read aloud; the words "quiet", "flat", "no rush" and "careful" produced monotone; quoting transcript words inside notes got them spoken; period-separated fragments sounded choppy and robotic; invented tags ([measured], [softly], [carefully]) were flatter; context words leaked into the transcript; there were 500 / empty-part errors (retry up to 5x).
  — [LiveKit](https://livekit.com/blog/gemini-3.1-flash-tts-prompting-guide)

**Known problems (forums)**
- Voice drift on 3.8 inside one request:
  - a ~10 min / ~9,580-character single-speaker job changed voice every ~120 s;
  - French users measured shifts every ~1,900–1,950 characters (suspected ~500-token internal chunks);
  - a 3-minute Spanish clip (Despina) changed at ~2:09 in a single request.
  — [Forum: drift every ~120 s](https://discuss.ai.google.dev/t/tts-bug-voice-consistency-fails-voice-drift-occurs-every-120-seconds-in-long-audio-generation-10-min/195216); [Forum: changes every ~500 tokens](https://discuss.ai.google.dev/t/gemini-3-8-flash-tts-voice-changes-every-500-input-tokens-on-long-text-internal-chunking/191419); [Forum: 3.8 consistency, p.2](https://discuss.ai.google.dev/t/gemini-3-8-tts-voice-consistency-issue/186103?page=2)
- The same thread (Nov 8, 2026) reports a regression around 5 Nov 2026: Zephyr turns dropped to the male pitch range (~103–139 Hz) in multi-speaker. 8–10-turn requests still swapped. Adding a style line naming the unwanted sex made it worse (7/14 swapped vs 0/14 without). No Google fix had been posted. In a related thread a Google reply said it could not reproduce the issue. — [Forum p.2](https://discuss.ai.google.dev/t/gemini-3-8-tts-voice-consistency-issue/186103?page=2); [Forum: consistency between runs](https://discuss.ai.google.dev/t/how-to-keep-audio-tts-voices-consistent-between-runs/179424)
- Older 2.5 Pro TTS: voice differs across chapters or runs, especially with an accent specified. — [Forum: 2.5 Pro TTS review](https://discuss.ai.google.dev/t/gemini-2-5-pro-tts-text-to-speech-review-urgent-request-for-commercial-ga/107929); [TTSAudit (vendor)](https://ttsaudit.com/blog/google-cloud-tts-quality-issues)
- I found no Gemini-specific reports about number mispronunciation. — (search, see Gaps)

### Inferences
- For 3.8 narration:
  - **One request per paragraph or section**, kept well under ~1,900 characters (~300 words, ~2 minutes), so the suspected internal chunk boundary never falls mid-take.
  - Use a fixed voice: a designed `voice_...` persona, or a prebuilt narrator voice.
  - Use an empty or one short, constant `style` (e.g. "curious, engaged storyteller").
  - Change `style` only at section boundaries: hook vs explanation vs reveal.
- Prebuilt voices that match documentary/explainer descriptors: Charon / Rasalgethi (Informative), Sadaltager (Knowledgeable), Iapetus / Erinome (Clear), Schedar (Even), Gacrux (Mature), Sulafat (Warm), Orus / Kore / Alnilam (Firm), Algenib (Gravelly). Choose by listening; this is only a descriptor match.
- Engagement levers inside the verbatim text: CAPS on the single operative word of a key sentence, `<short pause>` before a key number or reveal, ellipsis/dash for suspense, and commas instead of choppy full-stop fragments.
- Avoid words like "quiet", "flat" and "careful" in style; LiveKit found they cause monotone on 3.1, and it is plausibly similar on 3.8.
- Because drift is model-side and changes over time (e.g. the Nov 5 regression), a pipeline needs an automatic check of each chunk against a reference (pitch/speaker-embedding similarity), plus re-generation of chunks that drift.

### Gaps
- No official chunk-size guidance for long-form narration, and no official parameter to carry voice state across requests.
- No official free-tier RPM/RPD for 3.8 TTS, and no official figure for max output length on 3.8 (the 655 s / 16,384-token limit is documented for Cloud/2.5-era).
- No official guidance on number normalisation. The Google AI blog post for 3.8 itself was not retrieved; only secondary coverage was.
- Speed control exists in Cloud Media Studio, but I found no documented speed parameter in the 3.8 Gemini API.

## How creators make AI narration sound human (chunking, per-section direction, post-processing, pronunciation, numbers)

### Takeaway
Little rigorous evidence exists; most of it is official prompting advice plus vendor blogs. The consistent advice is:
- align text and direction;
- split by emotional or prosodic section;
- avoid dead silence (room tone);
- apply gentle EQ and compression;
- fix pronunciations explicitly (IPA on 3.8).

### Cited Findings
- Split the script into separate turns when emotion or prosody shifts. Split long responses into shorter turns rather than writing stronger style prompts. — [AI Studio docs](https://aistudio.google.com/docs/speech-generation)
- "Evocative" text consistent with the style produces more reliable results than neutral text. — [Cloud TTS docs](https://docs.cloud.google.com/text-to-speech/docs/gemini-tts)
- Pronunciation on 3.8: IPA inside slashes (third-party). On Cloud TTS, slower delivery improves pronunciation accuracy. — [laozhang blog](https://blog.laozhang.ai/en/posts/gemini-3-8-flash-tts-api.md); [Cloud TTS docs](https://docs.cloud.google.com/text-to-speech/docs/gemini-tts)
- EQ/compression for AI vocals (vendor guide): high-pass 80–100 Hz; gentle presence 2–5 kHz; narrow cut of 2–4 dB at 800 Hz–1.2 kHz; +1–2 dB shelf above 8 kHz; compression 3:1–4:1 with 10–30 ms attack and 100–300 ms release. — [Sonarworks](https://www.sonarworks.com/blog/learn/mastering-ai-vocals-eq-and-compression-tips)
- Other blog advice, from search snippets with uncertain attribution among the results:
  - room-tone bed at about −50 to −60 dB (one source says −40 dB) so silences are not digital-dead;
  - cut harsh 2–4 kHz if nasal;
  - 2:1–3:1 soft-knee compression;
  - over-compression sounds lifeless;
  - missing breaths make cuts sound wrong.
  — [dev.to: why AI voiceovers sound robotic](https://dev.to/ezinne_anne/why-your-ai-voiceovers-sounds-robotic-and-how-to-fix-them-4ga3); [Pixflow](https://pixflow.net/blog/?p=89911); [Lilach Bullock](https://www.lilachbullock.com/what-makes-ai-videos-sound-weird-how-to-fix-it/)
- Gemini 3.8 offers a `<breath>` tag, so breaths can be generated rather than spliced in. — [AI Studio docs](https://aistudio.google.com/docs/speech-generation)

### Inferences
- Number normalisation should happen in the script step. Write "four thousand four hundred eighty-eight" or a deliberately rounded spoken form ("almost four and a half thousand"), "fifty thousand dollars", and spelled-out years and percentages where ambiguity exists. This follows the verbatim-transcript rule and is not a documented Gemini fix.
- Keep a pronunciation dictionary of names and terms, mapped to IPA-in-slashes or respellings, and test each new term once.
- Post-chain (inference from the above): HPF → gentle EQ → light compression → room-tone bed under the whole track → loudness-normalise at the end.

### Gaps
- No verified source for a YouTube loudness target (−14 LUFS is commonly cited, but not verified here).
- No controlled study shows which post-processing makes TTS less detectable.

## Audience reaction to AI narration on YouTube (2025–2026) and what triggers detection/dislike

### Takeaway
YouTube does not ban AI narration. Its July 2025 "inauthentic content" monetisation rule targets mass-produced, repetitive, low-originality content. Viewer backlash mostly targets recognisable default voices and flat, unchanging delivery. Evidence is mostly anecdotal or from blogs.

### Cited Findings
- YouTube's renamed "inauthentic content" monetisation policy took effect on 15 July 2025, aimed at mass-produced and repetitive content. — [Gulf News](https://gulfnews.com/technology/youtube-updates-monetisation-policies-ai-and-repetitive-content-ban-begins-july-15-1.500192660)
- Commentators say enforcement targets repetitive, low-original-value output, not AI narration as such, and faceless channels remain eligible. (Blogs.) — [invideo](https://invideo.io/blog/youtube-kills-ai-faceless-channels/); [newmoneymatrix](https://newmoneymatrix.org/youtube-inauthentic-content-policy-explained/); [earninglivingonline](https://www.earninglivingonline.com/youtube-inauthentic-content-faceless-channel-crackdown-2026/)
- Viewer reaction (blogs citing Reddit threads):
  - some viewers leave as soon as they hear a fake-sounding voice;
  - one creator reported better average view duration with an AI voice than with their own;
  - commentators argue viewers recognise *overused default voices* rather than synthesis itself.
  - A cited "2026 Nielsen study" (≈28% higher irritation with unchanging AI narration) could not be found in any primary source. **Unverified.**
  — [SpeakSay blog](https://www.speaksay.com/blog/ai-voice-fatigue-comment-backlash-unique-voice-2026); [ViralFaceless](https://viralfaceless.io/blog/ai-voiceover-faceless-channel-that-doesnt-sound-like-slop-2026)
- One blog reports YouTube began mobile surveys in March 2026 asking viewers to rate suspected AI content. **Unverified with YouTube.** — [air.io](https://air.io/en/news-air/how-youtube-treats-ai-in-2026-new-update)
- A 2026 arXiv paper investigates humans as synthetic-speech detectors ("I Hear, Therefore I Trust"). I did not read the findings. — [arXiv 2605.28064](https://arxiv.org/pdf/2605.28064)

### Inferences
- Choosing a less common voice (a designed voice, or a less-used prebuilt voice) and keeping prosody varied addresses the two main dislike triggers named in commentary.
- Original scripting and visuals matter more for policy risk than the voice itself.

### Gaps
- No rigorous, primary study of YouTube viewer reactions to AI narration in 2025–2026 was found.
- No verified list of named successful AI-voiced explainer channels with retention data.

## Free / alternative TTS options compared (context only)

### Takeaway
On the Artificial Analysis arena (late 2026), Gemini 3.8 Flash TTS ranks #6 overall (Elo 1283), behind ElevenLabs v4, Qwen-Audio-3.1, Cartesia Sonic 3.6 and Speechify Simba 3.5. It is far above open-weight options such as Kokoro (#63) and Chatterbox (#85; HD #43). Among open models, licences matter: Kokoro (Apache 2.0) and Chatterbox (MIT) allow commercial use, while F5-TTS weights (CC BY-NC) and XTTS-v2 (Coqui Public Model License) do not.

### Cited Findings
- Artificial Analysis TTS leaderboard (Provider Voice, page © 2026, newest entries Oct 2026; Elo):
  - top of the board: #1 Eleven v4 1339, #2 Eleven v4 Turbo 1335, #3 Qwen-Audio-3.1-TTS-Plus 1303, #4 Cartesia Sonic 3.6 1297, #5 Speechify Simba 3.5 1286, **#6 Gemini 3.8 Flash TTS 1283**, #7 Fish Audio Drama 3 1275, **#11 Gemini 3.8 Flash-Lite TTS 1260**, #20 Gemini 3.1 Flash TTS 1215;
  - older Gemini models: 2.5 Flash Lite #55 (1085), 2.5 Flash (Dec 2025) #60 (1071), 2.5 Pro (Dec 2025) #77 (1040);
  - others: OpenAI TTS-1 HD #45 (1107), Kokoro 82M #63 (1064), Chatterbox HD #43 (1111), Chatterbox #85 (1023), MiniMax Speech 2.8 HD #28 (1175).
  — [Artificial Analysis](https://artificialanalysis.ai/text-to-speech/leaderboard)
- Licences (checked 10 Oct 2026):
  - Kokoro-82M: Apache 2.0, commercial OK, CPU-capable.
  - Chatterbox: MIT, commercial OK, GPU needed; TTS Arena 1481±19 vs Kokoro 1478±22.
  - XTTS-v2: Coqui Public Model License, not commercial.
  - F5-TTS: code MIT, weights CC BY-NC.
  - Fish/OpenAudio S2 Pro: research licence.
  - IndexTTS-2.5: bilibili licence, treat as non-commercial.
  - Dia, Orpheus and Qwen3-TTS: Apache 2.0.
  - VibeVoice: Microsoft removed the long-form TTS code on 5 Sept 2025.
  - No model was tested for long-form narration.
  — [Yaps.ai](https://www.yaps.ai/blog/best-local-tts-models)
- Chatterbox output is watermarked, though commercial use is allowed. The top open-weights model on Artificial Analysis (Breeze TTS 2, ~1220) is research / non-commercial only. — [Cartesia licence guide](https://www.cartesia.ai/learn/open-source-tts); [Artificial Analysis open-weights](https://artificialanalysis.ai/text-to-speech/leaderboard/provider-voice/open-weights)
- The legacy TTS Arena V1 leaderboard is read-only. — [TTS Arena (HF)](https://tts-agi-tts-arena.hf.space/)

### Inferences
- On blind-preference evidence, Gemini 3.8 Flash TTS is the best free-tier option. The open models score roughly 200+ Elo lower, and the paid leaders (ElevenLabs v4) are only ~55 Elo higher.
- StyleTTS2 was not covered by the licence/quality sources I retrieved.

### Gaps
- StyleTTS2 licence and quality, and the current ElevenLabs/OpenAI free-tier quotas, were not verified.
- No benchmark is specific to long-form (10+ minute) narration consistency.
