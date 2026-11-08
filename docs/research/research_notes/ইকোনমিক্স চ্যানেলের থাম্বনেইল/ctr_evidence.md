# Measured evidence on YouTube thumbnail click-through (faceless educational/explainer focus, as of Nov 2026)

Source-quality legend used below:
- **[OFFICIAL]** YouTube's own documentation or staff.
- **[LARGE-OBS]** Large observational dataset (correlational, not randomized). Often produced by a tool vendor.
- **[VENDOR]** Produced by a company selling thumbnail/analytics tools; methods partly or wholly undisclosed.
- **[ANECDOTE]** Single creator or single case.
- **[OPINION]** Expert guidance with no published data behind it.
- **[OLD]** Before 2024.

Overall caveat: I found **no peer-reviewed or public dataset that links YouTube thumbnails to real impression CTR**. All large "studies" measure *views relative to the channel's median* (an "outlier score"), not CTR. Views mix CTR, retention, topic, title, timing and channel. None of them randomizes the thumbnail. The only randomized evidence is YouTube's own Test & Compare, and YouTube publishes no aggregate results from it.

---

## 1. What YouTube's own statements and Test & Compare say, and what optimising for watch time share implies

### Takeaway
YouTube's native A/B tool (up to 3 thumbnails, titles, or title+thumbnail pairs) picks the variant with the highest **watch time share**, not the highest CTR. YouTube has published **no aggregate data** on which kinds of thumbnails win. Its guidance is procedural: test big differences, expect many inconclusive results, and remember that early viewers are your core audience. The watch-time rule penalises clickbait that wins clicks but loses viewers, so a "winner" is the thumbnail that sets accurate expectations *and* gets clicks.

### Cited Findings
- [OFFICIAL] The winner is the title or title+thumbnail combination "with the highest watch time". YouTube says it "optimize[s] tests for overall watch time over other metrics, like click-through-rate". It says third-party tools "often only optimize for click-through rate", which "may determine a different 'winner'", and that "deciding a 'winner' by watch time will best support creators' growth." — [YouTube Help: A/B test titles and thumbnails](https://support.google.com/youtube/answer/13861714?hl=en)
- [OFFICIAL] There are three outcomes: **Winner** (statistically significant on watch time share), **Performed Same**, and **Inconclusive** (the first-uploaded option stays). YouTube says no winner is normal when variants differ little or impressions are few, and that videos with more views are more likely to produce a winner. Tests run for a few days up to two weeks. Changing the title or thumbnail mid-test stops the test. Up to 3 variants. Desktop Studio only, and advanced features must be on. Not available for Shorts, Made for Kids, mature-rated, private or age-restricted videos. A small control group sees only the default. Thumbnails under 720p are downscaled to 480p. — [YouTube Help](https://support.google.com/youtube/answer/13861714?hl=en)
- [OFFICIAL] Title testing: you can choose "Title only, Thumbnail only, or Title and thumbnail" (up to 3 pairs). — [YouTube Help](https://support.google.com/youtube/answer/13861714?hl=en); [YouTube Help 16391400](https://support.google.com/youtube/answer/16391400?hl=en). Title testing was announced at Made on YouTube (September 2025) and rolled out widely in December 2025. — [Search Engine Journal](https://www.searchenginejournal.com/youtube-adds-title-a-b-testing-and-ask-studio-analytics/556232/); [SEJ global rollout](https://www.searchenginejournal.com/youtube-title-a-b-testing-rolls-out-globally-to-creators/562571/)
- [OFFICIAL] Rene Ritchie (YouTube Creator Liaison, 14 June 2024) on why watch time: watch time "includes both! You have to click to watch and you have to retain to build up time." Over-optimising for CTR risks clickbait that hurts retention. His tips: test immediately (core audience), then again 72+ hours in (broader, casual audience); start with big differences (layout, main image) before details like clothing colour or expression; expect inconclusive results on low-impression channels; judge over many videos; retest evergreen videos. **No beta statistics were published.** — [YouTube Blog, Rene's Top Five, 14 June 2024](https://blog.youtube/creator-and-artist-stories/renes-top-five-june-14-2024/)
- [OFFICIAL] Ritchie on title tests: pairs exist because "title text is often meant to complement the thumbnail", so not every combination works, and three pairs are more practical than nine combinations. Logged-in viewers see a consistent variant. The first 24–72 hours mostly reach regular viewers. Winners are chosen by watch time because CTR can favour clickbait. No statistics. — [Rene Ritchie, LinkedIn post (~late 2025)](https://www.linkedin.com/posts/reneritchie_did-you-know-that-you-can-now-ab-test-titles-activity-7380971030007386113-lr1g)
- [ANECDOTE] Narrow "winners" occur: one creator's write-up shows a **54.4% vs 45.6%** split labelled Winner. Conversely, a visible 60/40 split is not automatically a winner. — summarised via [Medium/Kairi AI](https://medium.com/kairi-ai/youtube-test-compare-measures-3-thumbnails-by-watch-time-share-e9ad7ee3d294) and [YouTube Help](https://support.google.com/youtube/answer/13861714?hl=en_ID) (secondary; I could not see the original screenshot)
- [ANECDOTE, OLD 2023] MrBeast said that after switching all thumbnails to **closed-mouth** expressions, watch time rose on every video. He posted screenshots of YouTube's "winner" badges on closed-mouth variants **but no watch-time numbers**. MKBHD and others suggested open-mouth versions may get more clicks but lose viewers sooner. That is a hypothesis, not data. — [Benzinga](https://benzinga.com/z/34302425); [Creative Bloq](https://www.creativebloq.com/news/youtube-thumbnails)
- [VENDOR critique, probably wrong] Go Blue Media argues watch time share hides click differences. Its *hypothetical* example has 22% vs 4% CTR yet "about 50% each" watch time share. — [Go Blue Media](https://www.gobluemedia.com/blog/youtubes-thumbnail-testing/). See the inference below for why this is likely a misreading.
- [VENDOR, not real T&C data] ThumbnailPeak's analysis of 1,696 comparisons (Aug–Oct 2026) comes from its **AI scoring tool, not YouTube results**. About half of the AI verdicts were a "slight win or tie", and about 1 in 20 was decisive. This says nothing about real viewer behaviour. — [ThumbnailPeak](https://thumbnailpeak.com/blog/youtube-thumbnail-ab-testing)

### Inferences
- Impressions are split across variants, so watch time share per variant ≈ (impressions × CTR × watch time per view). A variant with higher CTR *and* the same retention should win clearly. The Go Blue Media hypothetical (22% vs 4% CTR, equal watch time share at equal AVD) is mathematically inconsistent unless impressions were very unequal. This is my reasoning. YouTube does not publish the exact formula.
- What this implies for a faceless explainer channel: (a) T&C rewards honest packaging. A thumbnail that over-promises can lose even with higher CTR. (b) "Performed Same" or "Inconclusive" is the expected result on small channels with few impressions. The tool tells a new channel little until its videos get thousands of impressions, so variants should differ a lot (concept or layout, not font colour). (c) Tests in the first 24–72 hours mostly reflect subscribers, not the cold Browse/Suggested audience.
- CTR shown in Studio and the T&C verdict can disagree. Third-party CTR-only testers (TubeBuddy and similar) answer a different question.

### Gaps
- YouTube has published no aggregate T&C results: no win rates, typical effect sizes, or which design traits win. I also found no Creator Insider video with such data.
- A widely repeated claim that "a YouTube pilot found creators who tested on 10+ videos saw a ~6% median CTR improvement" appears only second-hand on vendor blogs. I could not trace it to a YouTube source, so it is unverified.
- No public collection of many creators' T&C results exists. Creator posts are single tests with screenshots.

---

## 2. Published tests and large studies on specific design factors

### Takeaway
The three largest recent datasets disagree on almost every design factor, and all of them are correlational and measure views, not CTR. The most careful one, Eden (2,960 coded thumbnails drawn from 507k videos, with a breakout-vs-underperformer comparison), found **almost no difference** in faces, brightness, contrast, saturation, warm colour, or text/title overlap between breakouts and underperformers. Small leans: overlaid text (+3.4 points), 4–6 words (+4.1 points), drawn graphics such as arrows and circles (+3.7 points). 1of10 (300k+ videos) found faces neutral overall, text associated with **−19% views**, and brighter/cyan thumbnails doing better. vidIQ (500 breakouts) found faces and high contrast common but had **no control group**. Conclusion: no single design trait has a robust, measured effect across YouTube. The effects are niche-dependent and small next to topic/idea.

### Cited Findings

**Eden study (Aug 2026) [LARGE-OBS, VENDOR], the only one with a comparison group**
- Corpus: 507,478 long-form videos from 8,691 channels (Aug 2025–Aug 2026). Coded sample: 1,486 breakout (≥2× channel baseline) vs 1,474 underperformer thumbnails. Features came from a vision model with hand spot-checks. Brightness, contrast and saturation were computed from pixels. The authors treat gaps under about 2.5 points as noise. **No CTR data.** — [Eden](https://eden.so/blog/what-makes-a-good-youtube-thumbnail/)
- Faces: any face **84.2% vs 82.2%**; exactly one face 55.6 vs 54.1; face fills over half the frame 15.8 vs 14.9; eye contact 32.4 vs 29.2; neutral/serious 51.1 vs 47.4; smiling 21.2 vs 23.4; shocked 8.5 vs 7.7. None of these clearly exceeds noise. — [Eden](https://eden.so/blog/what-makes-a-good-youtube-thumbnail/)
- Text: any overlaid text 86.6 vs 83.2 (no text 13.4 vs 16.8); 1–3 words 26.4 vs 25.6; **4–6 words 30.6 vs 26.5**; 7+ words 29.6 vs 31.1; all caps 62.3 vs 59.7. Average text is about 7 words. — [Eden](https://eden.so/blog/what-makes-a-good-youtube-thumbnail/)
- Title relationship: text repeats the title verbatim **6.3 vs 6.8**; text shares no words with the title **39.2 vs 39.1**. No difference. — [Eden](https://eden.so/blog/what-makes-a-good-youtube-thumbnail/)
- Pixel measures (0–100): brightness 40.9 vs 40.5; contrast 23.5 vs 23.1; saturation 35.2 vs 34.7; warm-colour share 31.1 vs 30.5. All are essentially equal. — [Eden](https://eden.so/blog/what-makes-a-good-youtube-thumbnail/)
- Graphics: drawn-on arrows, circles and outlines combined **41.8 vs 38.1**. Screenshots 2.6 vs 3.8. Background types were similar (about 52% photo, 24% collage, 8% illustration). — [Eden](https://eden.so/blog/what-makes-a-good-youtube-thumbnail/)

**1of10 "What makes a video go viral in 2025" (published Feb 2026) [LARGE-OBS, VENDOR]**
- 300,000+ "high-performing" 2025 videos, 62.6B views, about 52,000 channels. Metric: outlier score (views ÷ channel median). Face, colour and brightness measurement is not described. No per-finding sample sizes and no significance tests. — [1of10](https://1of10.com/blog/what-actually-makes-a-youtube-video-go-viral-in-2025)
- Faces: "similar" performance overall. Multiple faces beat a single face. Faces meaningfully help only channels with **200K+ subscribers**. Faces help in lifestyle/vlogs, finance and beauty, and hurt in health & fitness and movies & TV. **Education is not broken out.** — [1of10](https://1of10.com/blog/what-actually-makes-a-youtube-video-go-viral-in-2025); coverage: [Search Engine Journal, 22 Dec 2025](https://www.searchenginejournal.com/do-faces-help-youtube-thumbnails-heres-what-the-data-says/563944/) (says finance is better with faces, business worse, no effect sizes). One X summary quotes "Finance/make money: face = +36% median views". — [Nate Curtiss on X](https://x.com/natecurtiss_yt/status/2002796928048771483)
- Text: 84% of thumbnails include text. Thumbnails with text get **about 19% fewer views**. The best setup is no text, or under 10 characters covering under 7% of the image. — [1of10](https://1of10.com/blog/what-actually-makes-a-youtube-video-go-viral-in-2025)
- Colour and brightness: cyan-dominant thumbnails get **about 36% more views** than average (cyan, green and yellow/orange are best). Views rise with brightness, peaking at brightness scores of 100–110. Dark thumbnails underperform. — [1of10](https://1of10.com/blog/what-actually-makes-a-youtube-video-go-viral-in-2025)
- Context: the debate started when vidIQ claimed (3 Dec 2025, no data) that a face "is probably killing your views". 1of10 replied with this dataset. — [SEJ](https://www.searchenginejournal.com/do-faces-help-youtube-thumbnails-heres-what-the-data-says/563944/)

**vidIQ "500 Breakout Thumbnails" (June–July 2026) [OBS, VENDOR, no control group]**
- 500 breakout videos (≥18× channel typical views; median 50×), 30 niches, published in the month to 30 June 2026. Long-form, channels with 10k+ subscribers, 50k+ views, at most 2 per channel. — [vidIQ Research](https://vidiq.com/research/youtube-thumbnail-study/)
- Human face: **69%** of all 500, 75% of the top 100, 80% of the top 50. High contrast: 56% / 50% / 46%. Face or high contrast: 89% / 88% / 92%. Exaggerated expression: only **5–6%**. — [vidIQ](https://vidiq.com/research/youtube-thumbnail-study/)
- Text: 72% used overlay text, median 5 words. Word count: none 28%, 1–3 words 24%, 4–5 words 17%, 6–7 words 13%, 8–9 words 7%, 10+ words 12%. About 52% used ≤3 words. — [vidIQ](https://vidiq.com/research/youtube-thumbnail-study/)
- No niche breakdown, no colours, arrows or brightness, and no coding rules or inter-rater checks published. Only breakouts were sampled, so it cannot show traits are *more* common in breakouts than in normal videos. — [vidIQ](https://vidiq.com/research/youtube-thumbnail-study/)

**Faceless-specific test [VENDOR, unverified]**
- Virvid blog: 240 thumbnails from 60 faceless channels (20 each in psychology/facts, true crime/horror, finance/business), Jan–Mar 2026. CTR measured at 48 hours. Pure AI 3.2% average CTR, AI plus manual optimisation 7.8%, pure manual 8.7%. High contrast 9.2% vs medium 5.8% vs low 2.9%. Strong-emotion face 8.9%, neutral 5.2%, no face 4.8%. **No impressions reported, no statistical tests, and the publisher sells an AI thumbnail tool.** — [Virvid](https://virvid.ai/blog/ai-thumbnails-faceless-channels-ctr-test-2026)
- What faceless channels use instead, per the same vendor (no CTR figures): stock faces with strong expressions (claimed +34% vs AI faces), stylised or cartoon faces (claimed 7–9%), visual metaphors, partial reveals, and unexplained before/after pairs. — [Virvid](https://virvid.ai/blog/ai-thumbnails-faceless-channels-ctr-test-2026)

**Emotion and faces, other evidence**
- [OBS, VENDOR, 2024] Kapwing with NeoMam used AI emotion-coding on top creators' thumbnails. Surprise and happiness each appeared in about 27%, and sad/disgust under 2%. Mark Rober (science/education) was entirely happy or calm. **No performance metrics.** — [Tubefilter, Oct 2024](https://www.tubefilter.com/2024/10/24/emotion-in-thumbnails-ai-study-kapwing/amp/)
- [OLD 2016, OFFICIAL Netflix] Netflix's artwork tests: faces with complex emotions beat stoic or neutral ones, and images with **more than three people** caused "a significant drop" in engagement. No effect sizes were published. — [Netflix, "The Power of a Picture"](https://about.netflix.com/en/news/the-power-of-a-picture)
- [UNVERIFIED] Blog figures such as "faces 6.8% vs 4.1% CTR (1,000 thumbnails)", "emotional faces +42.3% (TubeBuddy, 1.2M videos)" and "faces 2.3× CTR (Creator Insider)" circulate on vendor blogs with no traceable primary source. — e.g. [futuristicmarketingservices](https://futuristicmarketingservices.com/Blogs/graphic-designing/youtube-thumbnail-ctr/); [thumbnailcreator](https://www.thumbnailcreator.com/blog/youtube-thumbnails-impact-algorithm-discovery). Do not use them.

**Academic**
- I found no arXiv or peer-reviewed dataset pairing YouTube thumbnails with CTR. Existing datasets label clickbait or misleading thumbnails, not clicks: YTClickbait21K (about 21k videos, 40 channels) — [arXiv 2606.14780](https://arxiv.org/pdf/2606.14780); a misleading-thumbnail set of 2,843 videos across 8 countries — [arXiv 2607.23739](https://arxiv.org/pdf/2607.23739). A 2016 Yahoo paper on thumbnail selection used editor labels and listed CTR A/B tests as future work. — [arXiv 1609.01388](https://arxiv.org/pdf/1609.01388) [OLD]
- A ResearchGate paper on brand channels links thumbnail colourfulness and colour contrast to views via regression (venue unverified, brand channels only). — [ResearchGate](https://www.researchgate.net/publication/372177248_Visual_Attributes_of_Thumbnails_in_Predicting_YouTube_Brand_Channel_Views_in_the_Marketing_Digitalization_Era)

**Expert guidance [OPINION]**
- Paddy Galloway: fewer than 5 words, 3 or fewer "focus areas", pass the "glance test", and check that the title and thumbnail "compliment each other or contradict/repeat". — [Paddy Galloway on X](https://x.com/PaddyG96/status/1811083499044044951); [Colin & Samir](https://www.colinandsamir.com/resources/the-new-rules-of-youtube-from-paddy-galloway)
- 1of10's 2026 trends post claims less text and face-forward framing "in almost every category" (finance included), with educational content still needing text. It shows **no numbers** and promotes its generator. — [1of10 trends 2026](https://1of10.com/blog/youtube-thumbnail-trends-2026/)

### Inferences
- **Faces:** The two comparison datasets (Eden and 1of10) agree that faces make little difference overall. vidIQ's rising face share in the top tiers (69→80%) hints at a dose-response but has no baseline. Since faces sit in 82–84% of thumbnails in both breakout and underperformer groups (Eden), a face is a platform norm, not a differentiator. That makes a faceless channel's lack of a face less of a handicap than folklore claims, especially in education and for channels under 200k subscribers (1of10).
- **Text:** The evidence conflicts. 1of10 associates text with −19% views. Eden finds no-text slightly *more* common among underperformers, and 4–6 words slightly more common among breakouts. vidIQ breakouts lean toward short text (median 5, 52% ≤3 words). For explainer/economics topics, where the subject must be readable, short text (about 3–5 words) is consistent with all three.
- **Brightness, contrast, saturation:** 1of10 says brighter is better. Eden's pixel-level measures show no gap. A direction (brighter, not dark) is plausible but unproven.
- **Arrows and circles:** The only measured figure is a small positive lean (41.8 vs 38.1, Eden), near the noise threshold.
- **Number of elements:** No measured YouTube data. Netflix's ">3 people → drop" (2016) and Galloway's "≤3 focus areas" (opinion) point the same way.
- **Curiosity gap:** No measured thumbnail-level data found.

### Gaps
- No randomized study of any single design factor on CTR exists in public.
- No education- or explainer-specific breakdown in any large dataset (1of10, vidIQ and Eden all omit it or only list the niche).
- No measured data on text size, font, colour saturation as a separate variable, curiosity gap, or what faceless channels use (objects, maps, charts, illustrated characters) beyond one unverified vendor blog.

---

## 3. Typical CTR ranges for new channels and educational content, and how much a better thumbnail moves them

### Takeaway
YouTube's only official benchmark: half of all channels and videos have impressions CTR **between 2% and 10%**. New channels and videos with under 100 views vary even more, and CTR naturally falls as a video gets broad Home-feed impressions. Vendor figures put education/how-to at about **4.5–5.8%** average, with no disclosed samples. How much a better thumbnail moves CTR has **no reliable aggregate figure**. The available numbers are anecdotes or vendor claims.

### Cited Findings
- [OFFICIAL] "Half of all channels and videos on YouTube have an impressions CTR that can range between 2% and 10%." New videos or channels (under about a week old), or videos with under 100 views, "can see an even wider range". "If a video gets a lot of impressions (such as if it appears on the Home Page), it's natural for the CTR to be lower." External and end-screen impressions are not counted. High CTR with low average view duration can signal clickbait, which is "less likely to get recommended". — [YouTube Help: Impressions & CTR FAQ](https://support.google.com/youtube/answer/7628154?hl=en)
- [VENDOR] Education & Tutorials organic CTR about **4.5%** (Gaming 8.5%). Channel size moves CTR more than niche. — [Focus Digital 2025](https://focus-digital.co/average-youtube-ctr-organic-paid-benchmarks-2025/). Education/How-To about **5.8%** average, typical 4–8%. — [TubeCore](https://tubecore.xpanddigital.io/blog/youtube-ctr-benchmarks-by-niche). Neither discloses its sample.
- [ANECDOTE, OPINION] Paddy Galloway described a creator who improved an old video's thumbnail by about **30–40% (CTR)** and saw the video "snowball" to about **40× more views per day**. One case, not a controlled test. — [Creator Science podcast](https://creatorscience.com/podcast/paddy-galloway-2/) (via search summary)
- [VENDOR, unverified] Faceless-channel average CTR of 3.2% (pure AI thumbnails) vs 8.7% (manually designed). — [Virvid](https://virvid.ai/blog/ai-thumbnails-faceless-channels-ctr-test-2026). Secondhand claims that "tech/education channels with clean designs see 7–11% vs 4–6% for cluttered" and "a psychology channel went from 4.9% to 7% CTR" are attributed to vidIQ, but I could not find the original. — (search-snippet aggregators only)
- [OBS] Packaging is not the only driver of performance. In Eden's 507k corpus, breakout rates rise with video length (under 5 min 26.9% → over 40 min 41.1%). — [Eden](https://eden.so/blog/what-makes-a-good-youtube-thumbnail/). 1of10 reports educational videos peak at about 20–22 minutes and entertainment earns about 44% more median views than education. — [1of10](https://1of10.com/blog/what-actually-makes-a-youtube-video-go-viral-in-2025)

### Inferences
- For a new faceless economics/explainer channel, realistic early CTR sits somewhere in YouTube's 2–10% band. Values will swing widely on the first videos (under 100 views). A falling CTR as impressions grow is expected and not a thumbnail failure.
- Because CTR falls as reach widens, comparing CTR across videos with very different impression counts or traffic sources is misleading. Compare like with like, or use T&C on the same video.
- In general A/B testing (not thumbnails), only about 17–36% of tests produce a significant winner, and median winning lifts are about 6–8%. — [Visionary Marketing, 2,408 tests](https://visionary-marketing.co.uk/blog/ab-testing-statistics-2026); [Analytics-Toolkit, 1,001 tests](https://blog.analytics-toolkit.com/2022/what-can-be-learned-from-1001-a-b-tests/). These are website A/B tests, cited only as a prior: most thumbnail tests should be expected to be inconclusive or small. That fits YouTube's own warning that no-winner results are normal.

### Gaps
- No public, sourced distribution of CTR for educational or faceless channels.
- No published distribution of CTR lift from thumbnail changes (from T&C or third-party testers) with sample sizes.

---

## 4. What works at mobile size (about 168–360 px wide, dark/light mode, timestamp bottom-right)

### Takeaway
I found **no measured study** (academic or platform) of thumbnail legibility or CTR at phone sizes. Every specific number (letter height, % of frame, word limits) is a rule of thumb from vendor blogs. The only hard platform fact is that YouTube downscales thumbnails under 720p to 480p in tests. The indirect evidence (vidIQ breakouts lean to ≤3–5 words; Galloway's glance test) is consistent with short, large text.

### Cited Findings
- [OFFICIAL] Thumbnails below 720p are downscaled to 480p (in A/B testing). — [YouTube Help](https://support.google.com/youtube/answer/13861714?hl=en)
- [VENDOR/OPINION] Rules of thumb: preview at 320×180, or a "stamp test" at 120–160 px wide. Capital letters about 16–20 actual pixels tall on a phone, or text at least 15–20% of thumbnail height. Text beyond about 5–6 words becomes hard to read. Heavy sans fonts (Impact, Montserrat Bold, Bebas Neue, Anton). A 3:1 contrast minimum, which is borrowed from WCAG large-text guidance, not a thumbnail study. — [creaticalc](https://creaticalc.com/blog/youtube-thumbnail-mobile-readability); [TubeCore](https://tubecore.xpanddigital.io/blog/youtube-thumbnail-text-guide); [autonolab](https://blog.autonolab.com/blog/2025-09-22-typography-in-thumbnails-text-that-converts/)
- [VENDOR, unverified] "Illegible text cuts CTR by 10–25%". No method given. — [TubeCore](https://tubecore.xpanddigital.io/blog/youtube-thumbnail-text-guide)
- [VENDOR, unsourced] 1of10 asserts thumbnails are often seen at "120 pixels wide" and that YouTube traffic is "majority mobile" (no figure). — [1of10 trends 2026](https://1of10.com/blog/youtube-thumbnail-trends-2026/)
- [OPINION] Galloway: viewers give a thumbnail "milliseconds", so it must pass the "glance test". — [Paddy Galloway on X](https://x.com/PaddyG96/status/1811083499044044951)
- [OBS] Correlational support for short text: 52% of vidIQ's 500 breakouts used ≤3 words (median 5 among those with text). — [vidIQ](https://vidiq.com/research/youtube-thumbnail-study/). Eden: 4–6 words slightly over-represented in breakouts (30.6 vs 26.5). — [Eden](https://eden.so/blog/what-makes-a-good-youtube-thumbnail/)

### Inferences
- With no measured evidence, the defensible practice is to render every candidate at the real sizes it will appear (about 168, 246 and 360 px wide), on both dark (#0f0f0f) and white backgrounds, with a mock timestamp box bottom-right, and reject any whose key text or subject is unreadable or covered. This is a process recommendation, not a finding.
- 1of10's "under 10 characters, under 7% of image" and vidIQ's "≤3 words" both point to very short text. For economics explainers, a single number or 2–3 word phrase is consistent with all the data.

### Gaps
- No study of dark vs light mode effects on thumbnail CTR.
- No measured data on how often the timestamp overlay obscures key elements, or the CTR cost of that.
- No eye-tracking or legibility study specific to YouTube feeds at phone size found for 2024–2026.

---

## 5. What top creators and packaging experts say, and what data backs it

### Takeaway
Expert advice is mostly unbacked by published data. Where vendors (vidIQ, 1of10, Eden, TubeBuddy) have published data, it is correlational, uses outlier views rather than CTR, and often contradicts their own marketing claims (e.g. vidIQ's "your face is killing your views" vs. its own 69–80% face share in breakouts). MrBeast's team treats CTR as a primary metric, but its published "evidence" consists of screenshots of winner badges without numbers.

### Cited Findings
- [LEAKED DOC, 2024, authenticity unconfirmed] "How to succeed in MrBeast production" (36 pages) names CTR, AVD and AVP as the key metrics: "CTR is what dictates what we do for videos." The thumbnail/title concept comes before the video is written. — [Simon Willison](https://simonwillison.net/2024/Sep/15/how-to-succeed-in-mrbeast-production/); [Creator Handbook](https://www.creatorhandbook.net/leaked-document-allegedly-reveals-mrbeasts-secrets-to-youtube-success-the-key-takeaways/)
- [ANECDOTE, OLD 2023] MrBeast's closed-mouth thumbnails won his A/B tests by watch time (screenshots, no figures). — [Benzinga](https://benzinga.com/z/34302425)
- [OPINION + one anecdote] Paddy Galloway: fewer than 5 words, 3 or fewer focus areas, glance test, title and thumbnail should complement, not repeat or contradict. Anecdote of a 30–40% thumbnail improvement leading to 40× views per day. His 2023 study of 3.3B views across 33 channels and 5,400 Shorts was about Shorts retention (viewed-vs-swiped 70–90% for top performers), **not thumbnails**. — [Paddy on X (thumbnail tips)](https://x.com/PaddyG96/status/1811083499044044951); [Paddy on X (Shorts study)](https://x.com/PaddyG96/status/1646898356419981315); [Creator Science](https://creatorscience.com/podcast/paddy-galloway-2/)
- [VENDOR data] vidIQ: 500 breakouts, face 69–80%, high contrast 46–56%, exaggerated expression only 5–6%, median 5 words. — [vidIQ](https://vidiq.com/research/youtube-thumbnail-study/)
- [VENDOR data] 1of10: faces neutral overall and help only at 200K+ subscribers; text −19% views; cyan +36%; brighter is better. Titles: 5 words best, ≤30 characters about +60% views, numbers in titles −11%, negative sentiment +22% vs positive. — [1of10](https://1of10.com/blog/what-actually-makes-a-youtube-video-go-viral-in-2025)
- [VENDOR data] Eden: no meaningful face, colour or brightness gap. **Longer titles associated with higher breakout rate** (under 30 characters 26.1% → over 75 characters 35.9%). This **contradicts** 1of10's "≤30 characters = +60% views". — [Eden](https://eden.so/blog/what-makes-a-good-youtube-thumbnail/) vs [1of10](https://1of10.com/blog/what-actually-makes-a-youtube-video-go-viral-in-2025)
- [OPINION] Jake Thomas (Creator Hooks) focuses on title psychology and outlier title formats. I found **no published thumbnail dataset** from him. — [Netinfluencer interview](https://www.netinfluencer.com/creator-hooks-jake-thomas-code-on-clickable-youtube-titles/)
- [UNVERIFIED] TubeBuddy's "1.2M videos, emotional faces +42.3%" appears only on secondhand blogs. — (no primary source found)

### Inferences
- Where vendors disagree (text, brightness, title length), the honest reading is that these traits have small or niche-specific effects, swamped by idea and topic. The decisive lever is the *concept* the thumbnail communicates, which none of these datasets code.
- MrBeast-scale advice (extreme framing, shocked faces) is tuned for entertainment at huge scale. Eden finds shocked faces in breakouts twice as often on 100k+ subscriber channels (11.7%) as below (5.6%), and vidIQ finds exaggerated expressions in only 5–6% of breakouts. Neither supports copying that style for a small education channel.

### Gaps
- No published Paddy Galloway thumbnail A/B dataset.
- No TubeBuddy primary research post on thumbnails found for 2024–2026.
- No Creator Hooks quantitative thumbnail findings found.

---

## 6. Does the title–thumbnail pairing matter more than the thumbnail alone?

### Takeaway
YouTube's own design signals that pairing matters: it lets you test title+thumbnail *pairs* because title text "is often meant to complement the thumbnail". But there is **no published measurement** of how much more the pair matters than the thumbnail alone. The one large observational measure, Eden, found **no difference** between breakouts and underperformers in whether thumbnail text repeats the title (6.3% vs 6.8%) or shares no words with it (39.2% vs 39.1%). The "never repeat the title" rule is expert opinion, not a measured result.

### Cited Findings
- [OFFICIAL] Pairs exist because "title text is often meant to complement the thumbnail", so not every combination works well. Up to 3 pairs per test. — [Rene Ritchie, LinkedIn](https://www.linkedin.com/posts/reneritchie_did-you-know-that-you-can-now-ab-test-titles-activity-7380971030007386113-lr1g); [YouTube Help](https://support.google.com/youtube/answer/13861714?hl=en)
- [LARGE-OBS] Thumbnail text repeats the title verbatim 6.3% (breakouts) vs 6.8% (underperformers). Shares no words with the title 39.2% vs 39.1%. Eden notes titles and thumbnails "are chosen together and cannot be cleanly separated". — [Eden](https://eden.so/blog/what-makes-a-good-youtube-thumbnail/)
- [VENDOR, qualitative] 1of10: long titles compete with the thumbnail, while short titles leave room for it. No number attached. — [1of10](https://1of10.com/blog/what-actually-makes-a-youtube-video-go-viral-in-2025)
- [OPINION] Galloway: "view the title and thumbnail as one, do they compliment each other or contradict/repeat?" — [Paddy on X](https://x.com/PaddyG96/status/1811083499044044951). Tubics lists repeating the title word-for-word as a common mistake. — [Tubics](https://www.tubics.com/blog/The-Tension-Trinity)
- [VENDOR, anecdotal] One testing-tool blog claims that changing only the title, with the thumbnail fixed, gave about 30% higher CTR. Other blogs claim thumbnail changes usually move CTR more than title changes. Neither has a traceable dataset. — [titles.video](https://titles.video/youtube-title-vs-thumbnail); [Artiphik](https://artiphik.com/blog/why-thumbnails-matter-more-than-titles)

### Inferences
- The strongest usable evidence is structural: YouTube evaluates the *package* (title+thumbnail) by watch time. A pair that makes a clear, honest promise should win in T&C regardless of the split between title and thumbnail.
- Since verbatim repetition is rare (about 6–7%) and shows no penalty in observational data, the case against repetition rests on opinion and the logic of using limited space for new information. It is a reasonable default, not a proven effect.
- For faceless economics explainers, a practical testable design is: the title states the question or claim, and the thumbnail shows one concrete visual (a number, chart shape or object) plus ≤3 words that add information the title lacks. Test pairs in T&C rather than thumbnails alone.

### Gaps
- No public data quantifying title-vs-thumbnail contribution to CTR or watch time.
- YouTube has published no aggregate results from title or pair tests since the December 2025 rollout.
