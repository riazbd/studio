# Sound Design, Music and Audio Mixing for Documentary/Explainer YouTube Videos (Automated, Free, Licence-Safe)

Research date: 2026-11-09. Independent research; no earlier project notes were used. Most mixing sources are practitioner blogs and tool vendors, not standards bodies. Where only a blog was available, that is said next to the claim.

---

## 1. How top explainer channels use music and SFX (Kurzgesagt/Epic Mountain, Wendover, PolyMatter, Johnny Harris, Economics Explained, Vox)

### Takeaway
The only channel with documented sound practice is Kurzgesagt. Every video gets its own score from Epic Mountain, timed to the visual pacing. A separate sound designer adds quiet, half-noticed effects: background tones, deep booms on key words, and futuristic textures. For Vox and Johnny Harris, only secondary analyses exist. They describe tactile foley synced to on-screen elements (paper rustles, shutter clicks, soft thuds, typing) under upbeat music. I found no primary interviews on music or sound for Wendover, PolyMatter or Economics Explained.

### Cited Findings
- Epic Mountain, a Munich music and sound design company, says it has handled all aspects of Kurzgesagt's audio: soundtracks, sound design, mixing and mastering. — [Epic Mountain](https://www.epic-mountain.com/); [Epic Mountain – Our work](https://www.epic-mountain.com/our-work/)
- Kurzgesagt says each video "gets its own specifically composed soundtrack from Epic Mountain music to give it a unique mood and emotional impact." — [Kurzgesagt – What we do](https://kurzgesagt.org/what-we-do?visit=videos)
- The score is written late in production. "As the visuals come together, the Kurzgesagt team composes an original soundtrack for each video." "The music is created by Epic Mountain Studios to match the pacing of the visual storytelling", highlighting key moments and setting the mood. — [10 Studio](https://10.studio/the-incredible-amount-of-work-behind-kurzgesagts-beautiful-animated-videos/)
- Kurzgesagt's SFX "you may not consciously notice, but subconsciously add to the immersion"; "Sounds like soft background tones, deep booms on key words, and futuristic effects complement the visuals." They are designed by Max Frisch, who has worked with the channel since 2017. — [10 Studio](https://10.studio/the-incredible-amount-of-work-behind-kurzgesagts-beautiful-animated-videos/)
- Kurzgesagt narration is recorded on a Neumann TLM 103 in Pro Tools, "re-recording paragraphs and sentences until the pacing, enunciation, and emphasis all work together flawlessly." — [10 Studio](https://10.studio/the-incredible-amount-of-work-behind-kurzgesagts-beautiful-animated-videos/)
- The full Kurzgesagt soundtracks are sold as albums (for example "Kurzgesagt Vol. 7"), which shows the score is a standalone composed asset. — [Epic Mountain Bandcamp](https://epicmountainmusic.bandcamp.com/album/kurzgesagt-vol-7-original-motion-picture-soundtrack); [kottke.org](https://kottke.org/18/01/the-soundtrack-to-kurzgesagt)
- The Vox/Johnny Harris style (secondary analysis) uses "Paper rustles, camera shutters, soft thuds as elements land. The style leans heavily on audio to reinforce the idea that objects are being physically placed on screen." The same guide says restraint is what separates the real style from imitations. — [FCPX Full Access](https://fcpxfullaccess.com/blogs/blog/vox-johnny-harris-documentary-style-final-cut-pro)
- Johnny Harris breakdown (one blog's analysis, figures not verified): "upbeat music under voiceover, with sound effects (door creaks, paper rustling, typing) that reinforce the investigative tone." Shots average 1–2 s in explanatory segments and under 1 s in hooks, and jump cuts remove dead air. — [EditorDuel blog](https://blog.editorduel.com/blog/johnny-harris-high-retention-documentary-content)
- The "Vox look" spread through YouTube documentaries as former Vox staff started their own channels (commentary pieces). — [Medium](https://medium.com/@seijiyushin/why-every-documentary-on-youtube-suddenly-looks-like-vox-6220588e60ba); [The Long Story (Substack)](https://thelongstory.substack.com/p/why-the-best-journalists-on-youtube)

### Inferences
- The Kurzgesagt pattern can be automated in three layers: (a) a music bed chosen per section to fit pacing and mood, (b) sparse "impact" SFX (a low boom or hit) on the key word or reveal of a section, and (c) a quiet tonal or ambient bed. The SFX should sit low enough to be felt rather than noticed.
- The Vox/Harris pattern maps directly onto motion-graphics events. Each time an element lands (a map pin, a document, a photo, a chart bar), play a short tactile foley sound (paper, thud, click, shutter, typing) at the frame the element arrives. The "restraint" advice means not every animation gets a sound; keep them for elements that matter.
- "Jump cuts to remove dead air" suggests these channels mostly *remove* silence in the voice track rather than holding it. Deliberate silence, such as a music dropout before a reveal, is a well-known film technique, but I found no source documenting it for these channels.

### Gaps
- No first-person interview with Epic Mountain composers or Max Frisch about methods (how often cues change, tempo choices, use of silence) turned up. The search returned only company pages and a secondary blog.
- No primary sources for Wendover (Sam Denby), PolyMatter, Economics Explained or Vox on music sourcing or sound design. I could not verify which libraries they use (Epidemic Sound, Musicbed and so on); searches returned only generic library comparisons.
- No measured data on how often music changes per minute on these channels. Getting it would mean analysing their videos directly, for example with onset or segment detection on the audio.

---

## 2. Measured impact of music and sound design on retention, comprehension and perceived quality

### Takeaway
The evidence is mixed and the effects are small. A 2023 meta-analysis found a small positive overall effect of background music on learning, strongest for factual retention. But one experiment found that music *under narration* did not change retention, and Mayer's coherence principle predicts that irrelevant music and SFX hurt learning. I found no published creator A/B tests linking music to YouTube audience retention.

### Cited Findings
- De la Mora Velasco et al. (2023, *Psychology of Music*), a systematic review and meta-analysis, found a small positive overall effect of background music on learners. Effects were strongest for factual knowledge retention and when music played before the assessment. — [SAGE Journals](https://journals.sagepub.com/doi/abs/10.1177/03057356231153070)
- In the same review, benefits depended on task complexity, music characteristics and learner traits, and comprehension benefits were larger for learners with higher working memory. — [ResearchGate (meta-analysis)](https://www.researchgate.net/publication/369490840_The_impact_of_background_music_on_learners_A_systematic_review_and_meta-analysis)
- In an instructional-video experiment, background music in a pre-training segment improved retention, but music played under narration did not significantly change retention. — [ResearchGate – Effects of Background Music in Instructional Videos on Learners' Retention](https://www.researchgate.net/publication/371194159_Effects_of_Background_Music_in_Instructional_Videos_on_Learners'_Retention); [ERIC full text, Journal of Educators Online](https://files.eric.ed.gov/fulltext/EJ1393962.pdf)
- Mayer's coherence principle predicts that extraneous music and SFX hurt multimedia learning. A space-science study tested background music and SFX against that prediction, and results across the literature are mixed. — [ResearchGate – Multimedia Learning: Effects of Background Music and Sound Effects on Space Science Concept Learning](https://www.researchgate.net/publication/383025355_Multimedia_Learning_Effects_of_Background_Music_and_Sound_Effects_on_Space_Science_Concept_Learning)
- In a meta-analysis of children's multimedia storybooks, music and sound effects that *match* the story supported comprehension and vocabulary. — [PMC4253734](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4253734/)
- A cueing meta-analysis found that the more cues reduce total cognitive load, the better retention and transfer in multimedia learning. This bears on SFX used as attention cues tied to on-screen events. — [PMC5576760](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5576760/)
- In a 2025 qualitative study (23 students; music with lecture slides), some students said music helped them remember and others found it distracting. — [Frontiers in Psychology 2025](https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2025.1637073/full)
- WCAG 2.2 success criterion 1.4.7 (AAA): for speech-primary audio, background sound should be at least 20 dB quieter than the foreground speech, or removable. — [WCAG 1.4.7 summary](https://www.disabilityworld.org/toolkit/standards/wcag/1-4-7-low-or-no-background-audio/)

### Inferences
- For an explainer whose main job is understanding, the evidence supports quiet, congruent music (mood matched to content) during dense explanation, and fuller music at intros, transitions and recaps where there is no narration. This mirrors the "pre-training music helps, music under narration is neutral" finding.
- SFX are best used as *signals* tied to meaningful visual events (cueing), not as decoration (the coherence-principle risk).
- Retention effects on YouTube have to be measured in-house. Chapter-level audience-retention curves can be compared across videos with different music density.

### Gaps
- I found no public creator A/B tests or YouTube-published data on music or SFX and audience retention or CTR. YouTube's "Test & Compare" covers thumbnails and titles, not audio; this is general knowledge I did not verify in this session.
- No studies specific to YouTube explainers or economics content.

---

## 3. Mixing standards and how to implement them in ffmpeg

### Takeaway
YouTube turns loud uploads down to about −14 LUFS integrated and does not turn quiet ones up. Target about −14 LUFS integrated with true peak at or below −1 dBTP. Practitioner guidance for documentary narration puts the music bed 18–25 dB under the voice; WCAG gives 20 dB as a formal reference. In ffmpeg: clean and EQ the voice, de-ess, compress, normalise the voice, then duck music with `sidechaincompress`, mix with `amix normalize=0`, and finish with a two-pass `loudnorm` to −14 LUFS / −1 dBTP.

### Cited Findings — loudness targets
- YouTube does not publish −14 LUFS as an upload requirement. It is an empirical reference from independent measurements of playback normalisation. — [Loudmeter](https://www.loudmeter.net/youtube-loudness); [RSWaver 2026](https://audio.rswaver.com/blog/youtube-loudness-standards)
- Normalisation only lowers loud content; quieter videos are left alone, not raised (as of 2026). — [APU Software](https://apu.software/youtube-audio-loudness-target/); [Loudmeter](https://www.loudmeter.net/youtube-loudness)
- "Stats for nerds" in the player shows the "content loudness" value, which tells you how much YouTube adjusted playback. — [Youlean](https://youlean.co/how-to-edit-a-video-to-achieve-good-audio-loudness-on-youtube/)
- Common targets are −14 to −16 LUFS integrated for speech and a true peak of −1 dBTP or lower. — [PureAudioInsight](https://pureaudioinsight.com/blogs/content-production/perfect-youtube-audio-levels-creators-technical-guide); [DeckReady](https://deckready.club/en/blog/youtube-loudness-standard-en)
- Advice on going hotter than −14 conflicts: one guide suggests −11 to −14 LUFS, while others note that YouTube turns anything above −14 down, so it gains nothing. — [Hollyland](https://store.hollyland.com/blogs/creator-hub/normalize-audio-on-youtube); [Envato](https://elements.envato.com/learn/normalize-audio-loudness-davinci-fairlight)

### Cited Findings — voice vs music bed
- Music should sit "between –18dB and –25dB under interview dialogue, roughly 10db to 20db lower than the voice." — [Syracuse NH Training – The Art of Sound Mixing](https://nhtraining.syr.edu/the-art-of-sound-mixing/)
- Dialogue should average about −12 to −10 dB (peaks below −6 dB), with music 18–25 dB under it. — [Pixflow](https://pixflow.net/blog/audio-mixing-premiere-pro/)
- Documentary or history narration: music 18–24 dB lower, and denser factual material may need a quieter bed (vendor blog with its own internal tests). — [Overseeros](https://www.overseeros.com/blog/background-music-volume-under-voiceover)
- "Trust intelligibility over numbers": lower the music until every word is understood without effort. — [Vidpros](https://vidpros.com/fix-background-music-too-loud-video/); [Cursa](https://cursa.app/en/page/premiere-pro-beginner-workflow-audio-basics-for-clear-dialogue-and-balanced-mix)
- WCAG 1.4.7 (AAA): background at least 20 dB below speech. — [WCAG summary](https://www.disabilityworld.org/toolkit/standards/wcag/1-4-7-low-or-no-background-audio/)

### Cited Findings — ffmpeg filter defaults (official docs)
- `sidechaincompress` defaults: level_in=1, mode=downward, threshold=0.125 (linear), ratio=2, attack=20 ms, release=250 ms, makeup=1, knee=2.82843, link=average, detection=rms, level_sc=1, mix=1. — [FFmpeg Filters documentation](https://ffmpeg.org/ffmpeg-filters.html)
- `acompressor` has the same defaults (threshold 0.125, ratio 2, attack 20 ms, release 250 ms, knee 2.82843, detection rms). Ratio range is 1–20 and threshold is linear, 0.00097563–1. — [FFmpeg Filters](https://ffmpeg.org/ffmpeg-filters.html)
- `loudnorm` defaults are EBU R128-style, not YouTube: I=−24.0, LRA=7.0, TP=−2.0, offset=0, linear=true, print_format=none. measured_I/LRA/TP/thresh are filled in for the second pass. — [FFmpeg Filters](https://ffmpeg.org/ffmpeg-filters.html)
- `deesser` options: i (intensity, 0–1, default 0), m (max ducking, default 0.5), f (frequency, default 0.5), s (output mode, default "o"). — [FFmpeg Filters](https://ffmpeg.org/ffmpeg-filters.html)
- `highpass` defaults to f=3000 Hz, poles=2, width 0.707 Q. Always set f explicitly for voice, for example 80 Hz. `equalizer` needs f, t/w and g; it has no gain default. — [FFmpeg Filters](https://ffmpeg.org/ffmpeg-filters.html)
- `afftdn` (FFT denoise) defaults: nr=12 dB, nf=−50 dB. `adeclick` exists for click removal. `afade` default curve is "tri". `acrossfade` takes d (duration) and c1/c2 curves, with overlap on by default. — [FFmpeg Filters](https://ffmpeg.org/ffmpeg-filters.html)
- `speechnorm` (speech-specific normaliser) defaults: p=0.95, e=2.0, c=2.0. `dynaudnorm` defaults: f=500 ms, g=31, p=0.95, m=10. — [FFmpeg Filters](https://ffmpeg.org/ffmpeg-filters.html)

### Cited Findings — measured ducking settings (blog tests on synthetic signals)
- DankDev's measured tests used a tone as "voice" and pink noise as "music", on ffmpeg 4.4.2. Default sidechaincompress ducked only 5.6 dB. threshold=0.05 gave 9.6 dB and threshold=0.02 gave 13.5 dB. ratio 4/8/20 gave 8.4/9.7/10.6 dB. The combination **threshold=0.05, ratio=8, attack=10, release=400 ducked 17.0 dB**. Between phrases the music recovered to within 2.3 dB. — [DankDev](https://www.dankdev.com/Blog/ffmpeg-duck-music-under-voice)
- How much ducking you get depends on voice level. With the same settings, a voice 6 dB quieter ducked only 11.8 dB, and one 12 dB quieter only 6.6 dB, so normalise the voice *before* ducking. — [DankDev](https://www.dankdev.com/Blog/ffmpeg-duck-music-under-voice)
- DankDev's verbatim recommended command:
  `ffmpeg -y -i voice.wav -i music.wav -filter_complex "[1:a][0:a]sidechaincompress=threshold=0.05:ratio=8:attack=10:release=400[ducked];[0:a][ducked]amix=inputs=2:duration=first:normalize=0[out]" -map "[out]" mix.wav`. Use `apad` on the key and `duration=longest` to keep music running past the end of the voice. — [DankDev](https://www.dankdev.com/Blog/ffmpeg-duck-music-under-voice)
- Alternative starting values: threshold=0.03, ratio=8, attack=20, release=500 gives "roughly 10 dB of ducking that recovers smoothly between sentences." Route as: asplit the voice, feed one copy as the *second* (key) input, then amix. — [FFmpegLab](https://www.ffmpeglab.com/articles/ffmpeg-sidechain-compression.html); [ffmpeg-micro](https://www.ffmpeg-micro.com/blog/fixed-music-volume-is-a-compromise-ffmpeg-audio-ducking-isn-t)
- Ratio 4–5 gives subtle ducking and 10+ is aggressive. If nothing ducks, the threshold is above the voice level: measure with `volumedetect` and set the threshold below the mean, or raise `level_sc`. — [salivity](https://salivity.github.io/ffmpeg/article/how-to-duck-audio-in-f-fmpeg-using-sidechaincompress); [FFmpegLab](https://www.ffmpeglab.com/articles/ffmpeg-sidechain-compression.html). Note: salivity says the default ratio is 4, but the official docs say 2.
- Two-pass loudnorm. Pass 1: `-af loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json -f null -`. Pass 2: feed back measured_I, measured_TP, measured_LRA, measured_thresh and offset with `linear=true`; single-pass cannot always stay linear. The Python package `ffmpeg-normalize` automates both passes in batch. — [DEV Community](https://dev.to/masonwritescode/two-pass-loudness-normalization-with-ffmpeg-loudnorm-the-right-way-1nm3); [32blog](https://32blog.com/en/ffmpeg/ffmpeg-audio-normalization-loudnorm); [PyPI ffmpeg-normalize](https://pypi.org/project/ffmpeg-normalize/1.20.2/)
- Check loudness with `ffmpeg -hide_banner -nostats -i file -af ebur128 -f null -`. — [DankDev](https://www.dankdev.com/Blog/ffmpeg-duck-music-under-voice)

### Inferences — recommended automated chain (my own recipes, built from the documented filter options above; tune by ear on real material)
1. **Voice clean and shape** (one stem):
   `highpass=f=80,afftdn=nr=10:nf=-50,equalizer=f=250:t=q:w=1:g=-2,equalizer=f=3500:t=q:w=1.2:g=2,deesser=i=0.4:m=0.5:f=0.5,acompressor=threshold=0.1:ratio=3:attack=5:release=120:makeup=2,loudnorm=I=-16:TP=-1.5:LRA=7`. This gives a rumble cut, a light mud cut around 250 Hz, a presence lift around 3–4 kHz, de-essing, about 3:1 compression, then normalisation, so the sidechain sees a consistent level.
2. **Music bed** pre-set to about −32 to −34 LUFS integrated, roughly 18–20 LU under a −14/−16 LUFS voice. Then duck under the voice for an extra 6–10 dB during speech:
   `[music][vkey]sidechaincompress=threshold=0.05:ratio=6:attack=15:release=450:knee=4[mduck]`. Optionally cut 2–5 kHz in the music bed (`equalizer=f=3000:t=q:w=1:g=-3`) so it does not mask speech.
3. **SFX** placed by timestamp with `adelay=<ms>|<ms>` per event, and each summed into an SFX bus with `amix=normalize=0`. Keep the SFX peaks a few dB under the voice peaks. Big "boom/hit" sounds go on section reveals only.
4. **Section transitions**: `acrossfade=d=1.5:c1=tri:c2=tri` between consecutive music cues, or `afade=t=out:st=<t>:d=2` plus `afade=t=in` for a deliberate dropout and re-entry.
5. **Final bus**: `amix=inputs=3:normalize=0`, then two-pass `loudnorm=I=-14:TP=-1:LRA=11:linear=true` (with the measured values), then verify with `ebur128`. A safety `alimiter` is optional; I did not retrieve its defaults in this session.
- Because ducking depends on input level (DankDev), the voice must be normalised before the sidechain step. Otherwise ducking depth will vary from video to video.

### Gaps
- No official YouTube Help page states −14 LUFS; this is consistently reported but empirical.
- The DankDev measurements are on synthetic signals, so the exact dB values will differ on real speech and music.
- I found no authoritative EQ or compression settings published by these channels; the EQ and compression values above are standard-practice starting points I assembled, not cited from a channel.
- `alimiter` and `amix` defaults were not in the portion of the ffmpeg docs I retrieved.

---

## 4. Free and YouTube-safe music and SFX sources (Content ID risk, licences, scale)

### Takeaway
The only source that is *contractually* safe from Content ID claims is YouTube's own Audio Library. YouTube says its downloads "won't be claimed by a rights holder", and it allows monetisation. Some Audio Library tracks need description credit. Pixabay allows commercial and monetised use without attribution, but some contributors register their tracks in Content ID, so claims do happen and must be disputed. Uppbeat's free tier is too small for scale (about 3 tracks a month, manual credit codes). Incompetech (Kevin MacLeod) requires attribution and has a history of false third-party claims. For SFX, the Sonniss GDC bundle (royalty-free, commercial, no attribution) and Freesound **CC0** sounds are safe. Freesound CC-BY needs credit, and CC-BY-NC must be excluded from a monetised channel.

### Cited Findings — music
- **YouTube Audio Library**: "you can monetize videos with music and sound effects from the Audio Library." "Copyright-safe music and sound effects downloaded from the Audio Library won't be claimed by a rights holder." Creative Commons tracks require credit in the description (filter "Attribution required" and copy the generated text); use the filter "Attribution not required" to avoid credits. New releases are added twice a month. Downloads are MP3 via YouTube Studio. YouTube says only Audio Library music is known to be copyright-safe. — [YouTube Help – Audio Library](https://support.google.com/youtube/answer/3376882)
- **Pixabay licence**: free use, no attribution required, modification allowed. You may not sell or distribute content "on a Standalone basis" (unchanged). — [Pixabay License Summary](https://pixabay.com/service/license-summary/)
- **Pixabay and Content ID**: the licence permits monetised YouTube use, but contributors or their distributors may register tracks in Content ID, and Pixabay has no direct Content ID integration to clear claims. Its licence certificate can be used as proof when disputing. Certificates exist for tracks registered with Content ID; for others, keep the download link, file name and licence summary. — [Pixabay FAQ](https://pixabay.com/service/faq/); [The Wave](https://thewavevideomarketing.com/blog/pixabay-content-license-music-youtube-monetization); [Play House](https://playhousesound.com/how-to-clear-a-youtube-content-id-claim-with-a-pixabay-license-certificate/)
- A Content ID claim is not a copyright strike; it affects monetisation, visibility or regional availability. — [The Wave](https://thewavevideomarketing.com/blog/pixabay-content-license-music-youtube-monetization); [Wikipedia – Content ID](https://en.wikipedia.org/wiki/Content_ID)
- User reviews on Trustpilot include complaints about claims on Pixabay music (anecdotal). — [Trustpilot](https://ie.trustpilot.com/review/pixabay.com)
- **Uppbeat free plan**: about 3 downloads a month (some sources say 3 at signup plus 1 a month), around 25% of the catalogue, no safelisting. You must paste a unique "Uppbeat Credit" code into each video description, and Claim Release is limited to 5 a month. Older reports of 10 a month look outdated. — [Hello Thematic – Thematic vs Uppbeat](https://hellothematic.com/thematic-vs-uppbeat/); [CheckThat.ai](https://checkthat.ai/brands/uppbeat/pricing); [AffiliateWeapons](https://affiliateweapons.com/affiliate-tools/uppbeat/); [TechCrunch (2021, outdated figures)](https://techcrunch.com/?p=2278099)
- **Incompetech (Kevin MacLeod)**: credit format "Title Kevin MacLeod (incompetech.com)". The licence version is inconsistent: the official Twitch FAQ says "Creative Commons 3.0: By Attribution", while third-party sites say CC BY 4.0. MacLeod says "it is becoming increasingly difficult to challenge all of the false claims people are filing with my music", and a July 2026 user report describes a third-party claim. — [Incompetech FAQ](https://incompetech.com/music/royalty-free/faq.html); [Incompetech Twitch FAQ](https://incompetech.com/music/royalty-free/twitchFAQ.html); [Incompetech – YouTube Content ID](https://incompetech.com/music/royalty-free/youtube-contentid.html); [Daily Dot](https://dailydot.com/?p=41888); [licenseorg.com](https://licenseorg.com/guide/music-audio/incompetech)
- Some CC artists register their music in Content ID, so contact the artist if claimed. — [Incompetech search result context / licenseorg](https://licenseorg.com/guide/music-audio/incompetech)
- **Paid comparison, for context**: Epidemic Sound is royalty-free with rights included; Musicbed is rights-managed, not royalty-free. — [Epidemic Sound blog](https://www.epidemicsound.com/blog/musicbed-vs-epidemic-sound/)

### Cited Findings — SFX
- **Freesound** offers three licences: CC0 (public domain), CC BY (attribution required) and CC BY-NC (no commercial use). Monetised YouTube counts as commercial, so CC BY-NC is out. — [Freesound FAQ](https://freesound.org/help/faq/); [Freesound forum](https://freesound.org/forum/legal-help-and-attribution-questions/39864/); [Designmodo](https://designmodo.com/free-music-sounds/). You can filter by CC0 tag: [Freesound CC0](https://freesound.org/browse/tags/cc0/)
- **Sonniss #GameAudioGDC Bundle Licence v2.0 (effective 27 Aug 2026)**: use "for personal and commercial projects without attribution"; "Games, films, videos, podcasts, apps and interactive projects all count"; it is an "UNLIMITED USER LICENSE" covering an unlimited number of projects. Prohibited: redistributing or supplying sounds as sound effects (even modified), packaging them in libraries or asset packs, and **using them to train AI**. Downloads fall under the licence version in force on the download date. — [Sonniss GDC Bundle Licence](https://sonniss.com/gdc-bundle-license/)
- The YouTube Audio Library also contains sound effects, under the same monetisation and no-claim assurance. — [YouTube Help – Audio Library](https://support.google.com/youtube/answer/3376882)

### Inferences
- For an automated system at scale, the safest music pipeline is to bulk-curate a local library from the **YouTube Audio Library**, "Attribution not required" filter first. Store each track's licence type and the credit text when attribution is needed, so description credits can be generated automatically. Downloading is manual and per track in Studio, so curation is a one-off human or browser step, not an API.
- Pixabay music can be a secondary pool, but log a licence record (URL, file name, date, certificate if any) per track and expect occasional claims. Excluding tracks that show a Content ID certificate badge is a reasonable precaution, though I did not verify that Pixabay shows such a badge.
- Uppbeat free and Incompetech do not fit unattended scale: Uppbeat for quota and manual codes, Incompetech for mandatory credit and false-claim history.
- The SFX library can be built from Sonniss GDC bundles plus Freesound CC0 (filter on the licence field) plus YouTube Audio Library SFX. Keep a per-file licence manifest. Do not feed Sonniss sounds into any AI training or fine-tuning.

### Gaps
- **Free Music Archive** and **Chosic**: my searches did not retrieve their licence pages. FMA tracks carry individual CC licences, often NC, which would bar monetised use, but this is unverified here. Treat both as "check per track" and not verified.
- YouTube Audio Library terms on use outside YouTube were not stated on the Help page.
- I did not retrieve Pixabay's full Terms of Service, only the licence summary; the AI-related clauses there were not checked.

---

## 5. Free, licence-safe AI music generation for monetised YouTube

### Takeaway
Most free AI music options are **not** safe for a monetised channel. Suno free-plan songs are personal and non-commercial only, with no retroactive licence if you upgrade later. Udio now restricts output to non-commercial use and has disabled downloads. MusicGen weights are CC-BY-NC 4.0, so non-commercial is the conservative reading. Stable Audio Open's commercial use is allowed under Stability's Community Licence only for organisations under $1M annual revenue, after registering with Stability. That makes it the one free, locally runnable option that can be licence-compliant for a small channel.

### Cited Findings
- **Suno**: free-plan songs "are only intended for personal, non-commercial use", and subscribing to Pro or Premier later "does not give you retroactive commercial use licensing for the songs made with a free plan". Suno keeps ownership of free-plan outputs. Paid subscribers may get commercial use rights but "generally are not considered the owner" after the revised terms that followed the Warner Music partnership. — [Suno Help – Does Suno own the music I make?](https://help.suno.com/en/articles/2416769); [Suno Help – Rights & Ownership](https://help.suno.com/en/categories/550145); [Music in Africa](https://musicinafrica.net/magazine/suno-adjusts-ai-music-ownership-terms-after-warner-music-partnership/)
- **Udio**: sources conflict. Newer ones say the terms last revised 12 Nov 2025 limit output to personal, non-commercial use, and that downloads have been disabled on all plans since 29 Oct 2025 after the UMG settlement (with a temporary 48-hour download window). — [Billboard](https://www.billboard.com/pro/udio-deal-backlash-ai-users-download-ai-songs-48-hours/); [Once.app](https://once.app/blog/ai-music-copyright-what-you-can-release); [Pract.is](https://pract.is/blog/ai-music-2026-suno-udio-copyright-licensing-guide). Contradicted by older guides claiming paid commercial rights: [MusicMake.ai](https://musicmake.ai/blog/udio-terms-of-service-commercial-use-2026).
- **MusicGen (Meta AudioCraft)**: code is MIT, model weights are CC-BY-NC 4.0. Guides say you cannot monetise MusicGen output on YouTube without a separate arrangement. Community commentary argues CC-NC may not reach outputs, but this is untested in court, so the conservative reading is non-commercial. — [Boppy – model licences](https://boppy.me/blog/open-source-ai-music-model-licenses); [Signal to Song](https://signaltosong.com/archive/meta-musicgen-audiocraft-2023/); [Hacker News discussion](https://news.ycombinator.com/item?id=36973045); [TopUseAI](https://www.topuseai.com/blog/free-ai-music-commercial-rights)
- **Stable Audio Open 1.0**: the model card points to stability.ai/license for commercial use. Stability's research post says it allows non-commercial use and commercial use for individuals or organisations with up to $1M annual revenue. The licence text requires registering with Stability AI for commercial purposes. Training data is all CC0, CC BY or CC Sampling+ licensed audio. Early 2024 coverage described a non-commercial-only licence, which has since changed. — [Hugging Face model card](https://huggingface.co/stabilityai/stable-audio-open-1.0); [LICENSE.md](https://huggingface.co/stabilityai/stable-audio-open-1.0/blob/main/LICENSE.md); [Stability research post](https://stability.ai/news-updates/stable-audio-open-research-paper); [VentureBeat 2024 (older terms)](https://venturebeat.com/ai/stability-ai-debuts-new-stable-audio-open-for-sound-design)
- Stability says the newer Stable Audio 3.0 Small-SFX, Small-Music and Medium variants are under the Stability AI Community Licence (free commercial use under $1M revenue). This is a vendor source, so check it against the licence text. — [Stability explainer](https://stability.ai/explainers/stable-audio-vs-competitors-licensing-export-rights-and-self-hosting-compared); [AI Video Bootcamp](https://aivideobootcamp.com/blog/stable-audio-3-complete-guide-2026/)

### Inferences
- If AI generation is used, Stable Audio Open or 3.0, run locally under the Community Licence after registration, is the only candidate found that is free *and* commercially licensed for a channel under $1M a year. It is best suited to SFX, textures, risers and short loops, which matches the stated "sound design" focus of Stable Audio Open.
- AI-generated tracks can still match Content ID if they resemble registered works. Keep generation logs (prompt, seed, model version, licence version, date) as provenance.
- Suno free, Udio and MusicGen should be excluded from a monetised pipeline.

### Gaps
- I could not read the full Stability AI Community Licence text in this session (revenue threshold mechanics, attribution, registration steps).
- No sources on whether YouTube treats AI music differently for monetisation, such as disclosure labels for synthetic content. I did not research this.
- ACE-Step, YuE and other open models' licences were not researched.

---

## 6. Choosing music automatically per section (mood tagging, tempo, beat-cutting, crossfades)

### Takeaway
Open-source music-analysis tools can tag mood and genre automatically. Essentia's TensorFlow models classify acoustic, aggressive, electronic, happy, party, relaxed and sad, plus genre and auto-tags. However, the MTG-trained **models are CC BY-NC-SA 4.0**; the library is AGPLv3. Using them inside a monetised business is a licence question: tag offline, or get a commercial licence. Crossfades and fades at chapter boundaries are straightforward in ffmpeg (`acrossfade`, `afade`).

### Cited Findings
- Essentia is an open-source C++/Python audio analysis library from MTG-UPF, licensed AGPLv3. — [Essentia TF models announcement](https://mtg.github.io/essentia-labs/news/tensorflow/2020/01/16/tensorflow-models-released); [arXiv 2003.07393](https://pdf.arxiv.org/pdf/2003.07393)
- "All the models created by the MTG are licensed under CC BY-NC-SA 4.0 and are also available under proprietary license upon request." — [Essentia models](https://essentia.upf.edu/models.html)
- Mood classifier heads (MusiCNN, VGGish) cover acoustic, aggressive, electronic, happy, party, relaxed and sad. An example model metadata file is mood_happy-msd-musicnn-1. Discogs-EffNet models provide genre and style tags. — [Essentia models](https://essentia.upf.edu/models.html); [mood_happy model JSON](https://essentia.upf.edu/models/classification-heads/mood_happy/mood_happy-msd-musicnn-1.json); [Essentia auto-tagging tutorial](https://essentia.upf.edu/tutorial_tensorflow_auto-tagging_classification_embeddings.html)
- `essentia-tensorflow` ships Linux-only wheels. A third-party MIT-licensed `essentia-autotagger` wraps the MTG models, which keep their own licence. — [PyPI essentia-autotagger](https://pypi.org/project/essentia-autotagger/)
- ffmpeg `acrossfade` (d, c1, c2, overlap on by default) and `afade` (t, st, d, curve) handle transitions. — [FFmpeg Filters](https://ffmpeg.org/ffmpeg-filters.html)

### Inferences
- Because the YouTube Audio Library already exposes genre and mood categories in Studio (I saw this in its filters but did not verify it in this session), the simplest licence-clean approach is to *store the library's own mood/genre labels* at download time. Essentia (NC models) is then unnecessary. If more tagging is needed, compute licence-neutral features yourself: BPM, energy (RMS), spectral brightness and key, using librosa (ISC licence; not verified in this session) or ffmpeg's `ebur128` and `astats`.
- Per-section selection logic. Map script sections to a mood vector: hook means tense or curious at mid-high energy; explanation means neutral or light at low-mid energy and low brightness so it does not mask voice; data reveal means rising or tense; conclusion means warm or resolved. Pick the track with the nearest mood and energy, and avoid reusing the same track within a video.
- Beat-aware cuts: detect beats (librosa beat tracking or onset detection), snap music start points and visual cuts at chapter boundaries to the nearest downbeat, and crossfade 1–2 s with `acrossfade`. For emphasis, use a 0.5–1.5 s music dropout (`afade` out) before a key line, then re-enter with a hit SFX. This is a standard film-scoring device; I did not cite it from these channels (see Section 1 gaps).
- SFX sync to motion graphics: the renderer already knows when each animated element appears. Emit an event list (time, type such as map_pin/paper/typewriter/ui_click/whoosh/riser/hit) and render it with `adelay` and `amix`. Start risers so they *end* at the transition frame (start = transition − riser length). Place whooshes so their peak aligns with the fastest motion frame.

### Gaps
- I did not retrieve librosa documentation in this session, so its licence and beat_track API details are not cited.
- No published method or tool for "mood-to-script-section" matching for YouTube explainers was found; the mapping above is my own design inference.
- No data on how often top channels change music cues (per minute or per chapter); this would have to be measured from their videos.
