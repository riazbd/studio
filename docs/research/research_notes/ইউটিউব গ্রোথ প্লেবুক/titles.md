# YouTube Titles for Economics/Business Explainers: What Gets Clicked (evidence as of 9 Nov 2026)

Method note on the primary data used throughout (read this first):
- On 9 Nov 2026 I pulled public data for 29 channels without signing in. The RSS feed (`https://www.youtube.com/feeds/videos.xml?channel_id=ID`) gave the latest 15 uploads with exact view counts. Each channel's `/videos` tab, which lists long-form uploads only, gave the latest 30 long-form uploads with rounded view counts and ages. I fetched each `/videos` tab four times. I flagged Shorts in the RSS data by checking whether `youtube.com/shorts/ID` returned HTTP 200: 90 of 418 RSS items were Shorts (303 = long-form).
- Analysis set: 26 channels with at least 8 long-form videos, 747 long-form videos. "Mature" means at least 10 days old: 708 videos. For each video, ratio = views ÷ median views of that channel's latest 30 long-form uploads. Breakout = ratio ≥ 2.0 (126 videos), typical = 0.5–1.5 (403), low = under 0.5 (104). The "core econ/business" subset leaves out Financial Flash (grocery listicles), Fortune & Fall (median 1.2K, too small), Old Money Dynasty (history), Urban Atlas (geography) and The B1M (construction). That subset has 591 mature videos and 89 breakouts.
- Age confound check: in the core subset, breakouts and the rest both have a median age of 120 days, so breakouts are not just older videos.
- Limits: this is observational, not randomised. 30 videos per channel is a small window. The page view counts are rounded (for example "2.2M"). I ran about 11 template tests, so a single |z|≈2 result could be chance. Treat it as directional unless other sources agree.
- Raw data (scratchpad): `C:\Users\nurud\AppData\Local\Temp\claude\c01059e68126d11d\f3aeb7b4-e72c-41c3-88d2-fd761f333f6f\scratchpad\data\rows.json` (every video with its ratio and features), `...\data\analysis.txt` (full printout), `...\data\rss2.json`, `...\data\vids1.json`–`vids3.json`. Scripts are in `...\scratchpad\scripts\`.

## 1. Measured evidence on title features and performance (length, numbers, questions, why/how, curiosity vs clarity, emotion, caps, brackets, first person, negativity, specificity, dates), with sample sizes and vendor bias

### Takeaway
Question-mark titles underperform. This is the most consistent signal in the data: my 26-channel sample shows it, Returbe's 63K-video study shows it, and vidIQ's 4M-video study shows it. Length, numbers, "Why/How" openers and caps make little measurable difference inside this niche. What breakouts share is a confident statement about a specific subject, often with "you/your", a superlative, or a "state change" verb ("is breaking", "has landed", "is in trouble"). Every large study comes from a tool vendor and is correlational. None is peer-reviewed, and none controls for topic.

### Cited Findings
**Primary data (my 26-channel scrape, 708 mature long-form videos; feature share among breakouts vs typical; z = two-proportion test, breakouts vs everything else):** [channel pages, e.g. How Money Works /videos](https://www.youtube.com/channel/UCkCGANrihzExmu9QiqZpPlQ/videos), [RSS feed format](https://www.youtube.com/feeds/videos.xml?channel_id=UCkCGANrihzExmu9QiqZpPlQ)
- **Question mark:** in 6% of breakouts (7/126) vs 16% of the rest (91/582), z = −2.97. In the core econ subset it is 7% vs 16%, z = −2.31. The median ratio for question titles is 0.95 vs 1.03 for non-question titles. Question titles are just as common among low performers (18%) as among typical uploads (16%). — [primary data](https://www.youtube.com/channel/UCZ4AMrDcNrfy3X6nsU8-rPg/videos)
- **"You/your" in the title:** 14% of breakouts vs 6% of the rest, z = +3.20, median ratio 1.27 (n = 53). In the core subset it is 10% vs 6%, z = +1.45, not significant. Examples: "Why Rolex Won't Sell You Their Most Expensive Watches" (4.7x), "They're Lying to You About Nuclear Energy" (3.4x), "Musk's Boring Company Is Even Dumber Than You Think" (2.3x). — [primary data](https://www.youtube.com/channel/UCuCkxoKLYO_EQ2GeFtbM_bw/videos)
- **Superlatives (most/biggest/only/every/first/worst):** 14% of breakouts vs 8% of the rest, z = +2.42. In the core subset it is 9% vs 5%, z = +1.52. — primary data
- **"Why…" opener:** 14% of breakouts vs 15% of the rest (z = −0.19), median ratio 0.95. **"How…" opener:** 11% vs 13% (z = −0.64). Neither one helps or hurts. They are simply the niche's default grammar, used in 15% and 13% of all titles. — primary data
- **Numbers or $:** 9% of breakouts vs 11% of the rest (z = −0.64). In the core subset 6% vs 10%. No lift. — primary data
- **Ellipsis "…":** 8% vs 10%, no lift. **ALL-CAPS word** (acronyms such as AI/US/EU removed): 10% vs 9%, no lift. Brackets: 6% vs 2%, but only 29 titles have them. First person (I/We/My): 4% vs 4%, n = 27. Years or dates in the title: 1% (only about 6 titles), too rare to judge. — primary data
- **Negative or crisis words** (collapse, crisis, fail, broke, scam, decline, f*cked, trouble…): 24% of breakouts vs 33% of typical uploads vs 22% of low performers, median ratio 1.05 vs 1.00. Negativity is the niche's baseline register, not something that sets breakouts apart. — primary data
- **Length:** the median breakout is 44 characters (IQR 34–51) vs 40 for typical uploads (IQR 33–50) and 42 overall. Median ratio by length bucket: <30 chars 1.05, 30–40 0.98, 40–50 1.00, 50–60 1.04, 60–70 1.30 (n = 39), 70+ 1.09 (n = 19). Breakout rate: 19%, 13%, 21%, 18%, 23%, 26%. The longest buckets are small. In the core subset the median is 42 characters for breakouts and 40 for the rest, and the median is 7 words for both. — primary data

**Third-party studies:**
- **Returbe (vendor; post by founder Logan Veny, 2 Nov 2026):** 63,480 long-form videos from 3,232 English channels (1K–1M subscribers), last 180 days. Outlier = ≥3x the channel median (11.1% of videos). Share of 3x outliers by feature: "has no idea" 22.0% (n = 109); starts with "Why" 14.7% (n = 1,346); never/nobody/no one 14.7% (n = 1,110); one word in quotes 14.4%; starts with a number 12.8% (vs 10.6% for a number anywhere); colon 12.7%; secret/hidden/truth/really 12.6%; $ 12.0%; you/your 11.7%; vs 11.1%; question mark 9.6%; "how to" 9.7% (0.71x channel's usual); ellipsis 9.3%; exclamation 9.2%; whole title in caps 9.0%; hashtag 8.0%. Same-channel comparisons: quoted word 15.1% vs 11.8% (129 channels); question 8.7% vs statement 9.3%; exclamation 8.9% vs 10.1%. — [Returbe](https://returbe.com/blog/youtube-titles-that-get-views)
- **Returbe on length:** across all videos, under 20 characters gave a 6.1% outlier rate and 81–100 characters gave 13.6%. Same-channel comparison across 241 channels: 10.7% for both short and long titles, so the length effect is mostly a niche effect. By niche (<40 / 41–70 / >70 chars): **Business & e-commerce 11.3% / 9.8% / 9.5%** (shorter is slightly better); History & documentary 10.1% / 16.0% / 22.0%; News & politics 10.7% / 14.1% / 16.9%; Tech & AI 10.0% / 11.1% / 9.0%. No significance tests are reported, and niche, size and thumbnail are not controlled. — [Returbe](https://returbe.com/blog/youtube-titles-that-get-views)
- **vidIQ (vendor; "Research, July 2026"):** more than 4 million videos uploaded in 2026, performance relative to the average video. Frames: "caught on camera" >4x; "turning X into Y" >3x; "nobody/no one knows" >2.5x; "inside X" 2.5x; banned/forbidden/illegal >2x; do not/stop/never ~2x; "how X did a surprising thing" ~2x; specific superlative >1.5x; "X days/hours/years" ~1.5x. **Question endings 0.82x.** "I was wrong" confessions <0.5x. Plain how-to 1.07x. vidIQ says the study is observational, gives no niche adjustment or controlled regression, and does not publish cell counts. — [vidIQ](https://vidiq.com/research/youtube-title-formulas-study/)
- **OverseerOS (vendor; Aug 2026), 942 breakout titles from 137 channels (≥5x baseline):** median breakout length is 55 characters overall and 62 for long-form (IQR 45–77). Long-form medians by channel size: 1M+ subscribers 53, under 100K 63. Channel-normalised, the median breakout is 1.00x its channel's usual title length, and 62% fall within ±20% of the channel norm. Long-form median length barely rises with outlier strength (3x: 60, 10x: 63, 20x: 66.5). Breakouts only, with no control group. — [OverseerOS title length](https://www.overseeros.com/blog/best-youtube-title-length)
- A 28,947-video study by ytgrowth.io reportedly found no length effect once a number or question is in the title, and found question titles trending slightly worse. I could not open the page (HTTP 403), so this comes from a search snippet only. — [ytgrowth.io](https://ytgrowth.io/blog/youtube-title-length)
- **Academic:** a study of 16,215 YouTube "video covers" (Lingnan University) reportedly found that strong sentiment in thumbnails raises views, while strong sentiment in titles or captions lowers them, and that positive titles outperform negative ones. I saw only a search summary, not the paper. — [Lingnan Scholars](https://scholars.ln.edu.hk/en/publications/clicks-for-money-predicting-video-views-through-a-sentiment-analy/). A corpus study (ZHAW) found that most clickbait features of news headlines also appear in YouTube titles. — [ZHAW](https://digitalcollection.zhaw.ch/handle/11475/26320). I found no peer-reviewed paper with CTR data on title features.
- **Practitioner view (Jake Thomas, Creator Hooks):** the best titles provoke curiosity without misleading. He names curiosity, fear and desire as the three drivers, and says to write the title before filming. — [Vidpros interview summary](https://vidpros.com/insiders/jake-thomas-youtube-title-strategy/), [Passionfroot](https://www.passionfroot.me/creators-on-air/how-to-write-youtube-titles-to-get-more-views-with-jake-thomas)

### Inferences
- Three independent datasets agree that question titles underperform: my niche sample (−10 pp among breakouts), Returbe's same-channel comparison (8.7% vs 9.3%) and vidIQ (0.82x). Rule: by default, turn a question into a declarative claim ("Is the Dollar on the Way Out?" → "The Dollar Is Quietly Losing Its Grip"). Allow a question only when it carries a strong stake ("Can Meta Actually Survive This?" 2.2x, "WTF Is Happening To The Car Market?" 2.7x).
- Length is not a lever in business/econ. Returbe's business niche leans slightly short, and my breakouts sit at a median of 42–44 characters. Rule: aim for 35–60 characters and hard-cap at about 70. Put the subject in the first 3–5 words, because mobile truncates long titles.
- vidIQ's top frames ("caught on camera", "inside X") are dominated by entertainment niches. For econ/business, the frames that transfer are "nobody/no one…", "banned/illegal", "how X did a surprising thing", specific superlatives and warnings ("Don't…/Stop…"). All are vendor claims and should be treated as A/B hypotheses, not laws.
- "Why/How" openers are neutral because the whole niche uses them. The words after the opener decide the outcome: a surprising object plus an unexpected verb ("Why Almost Every Airline Has Sued This One Website") beats a flat topic label ("Why Texas Wins", 0.57x).

### Gaps
- No public dataset gives CTR (as opposed to views) by title feature for this niche. CTR is private to each channel.
- My primary sample is about 30 videos per channel. Specificity (named company/country/person) was only estimated by hand: about 60% of the 89 core breakouts name a specific entity. I did not compute that share for non-breakouts, so I cannot report a lift.
- I found no 2024–2026 TubeBuddy or 1of10 title study with published methods. 1of10's blog pages are product marketing (it defines an outlier as 10–100x the channel average) and publish no title-feature statistics. — [1of10 blog](https://1of10.com/blog/1of10-review/)

## 2. Title Test & Compare: how it works and what creators report

### Takeaway
Title testing is live. YouTube's Help page lists up to 3 titles, thumbnails or title+thumbnail pairs, judged by watch-time share rather than CTR. My scrape caught big faceless business channels running it right now: the same video showed different titles on different fetches. Creator reports are anecdotal and split. Many get "Performed Same" or "Inconclusive", and some report 5–20% gains.

### Cited Findings
- YouTube Help: you can test titles only, thumbnails only, or both, with up to 3 variants. The winner is the option with the highest **watch-time share**; YouTube says it optimises for watch time over CTR. Tests finish within 2 weeks. Desktop Studio only, Advanced Features required, long-form only (no Shorts or Premieres). Verdicts are Winner (statistically significant), Performed Same, or Inconclusive (the first-uploaded variant becomes the default). A small control group sees only the default. Editing the title mid-test stops the test. YouTube advises testing older videos first and making variants meaningfully different. — [YouTube Help](https://support.google.com/youtube/answer/13861714)
- Rollout: title testing started with a small share of creators in mid-2025 and was reported as rolling out globally in Dec 2025. Sources differ on the exact dates. — [Social Media Today](https://www.socialmediatoday.com/news/youtube-adds-title-testing-youtube-studio/753015/), [Search Engine Journal](https://www.searchenginejournal.com/youtube-title-a-b-testing-rolls-out-globally-to-creators/562571/), [TubeFilter Jul 2025](https://www.tubefilter.com/2025/07/16/youtube-feature-test-and-compare-titles-thumbnails/amp/)
- **Primary observation (9 Nov 2026):** across 4 fetches of each `/videos` page plus the RSS feed, 10 videos on 8 channels showed more than one title. The recent ones look like live tests; the old ones look like retitles. — [Asianometry](https://www.youtube.com/channel/UC1LpsuAUaKoMzzJSEt5WImw/videos), [ColdFusion](https://www.youtube.com/channel/UC4QZ_LsYcvcq7qOsOhpAX4A/videos), [Fortune & Fall](https://www.youtube.com/channel/UCDVhAmEXRKrJLTsKSAF-hBQ/videos), [Maxinomics](https://www.youtube.com/channel/UCUEmaeh13ai1ivT5wzz5Lhg/videos), [The B1M](https://www.youtube.com/channel/UC6n8I1UDTKP1IWjQMg6_TwA/videos), [Urban Atlas](https://www.youtube.com/channel/UCKIwJ734FQFP2nWBxvNx_YQ/videos), [Micro](https://www.youtube.com/channel/UCJVXj8BvHykEklEeKjFwaXQ/videos), [Modern MBA](https://www.youtube.com/channel/UCbzVRTkX3bzNZuBd9In4XyA/videos)
  - ColdFusion (6 days old): "Why Apple Seems Confused" vs "Why is Apple Rushing to Launch Everything?"
  - Maxinomics (1 day old): "The Real Reason America Keeps Going to War" vs "They'll Never Let Anyone Else Have This Power"
  - Fortune & Fall (7 days old, 3 variants): "Porsche's Newest Car The Mission S Has a Mission" / "Porsche's €3.1 Billion EV Mistake — And the Fight to Save Its Soul" / "The Car That's Supposed to Save Porsche"
  - Fortune & Fall (9 hours old): "What Actually Happened to the Stanley Cup?" vs "Why Everyone Bought a Stanley, and Why They Stopped"
  - The B1M (5 days and 9 days old): "London's New Supertall Skyscraper is Coming" vs "The Problem with Building One London"; "Hong Kong Is Building an $8BN Groundscraper" vs "Why Hong Kong Is Laying a Skyscraper on its Side"
  - Asianometry (6 days old): "The Rise of GLM and China's Zhipu AI" vs "Zhipu AI: China's Enterprise AI Champion"
  - Urban Atlas (4 hours old): "Is This Really the World's Worst Capital City?" vs "The Worst Capital City in the World?"
  - Older retitles of low performers: Micro (1 year old, 0.1x) "Citibank Accidentally Created $81 Trillion... Then Deleted It" vs "How is Money 'Deleted'"; Modern MBA (8 months old, 0.6x) "Why AI Apps Can't Make Money" vs "Why Only Nvidia Makes Money From AI"
- Creator anecdotes: one creator said their last 4 long-form videos split about 33% per title "almost exactly the same" despite very different titles. Another reported a title-test winner with views and view time up 5–20%. These are reddit posts (via a mirror), so anecdotal. — [Reddit mirror (Dec 2025)](https://reddit.sentinel-team.org/posts/1pkv72o/snapshots/2025-12-12T21%3A11%3A32.535999Z), [Reddit mirror (2026)](https://reddit.sentinel-team.org/posts/1r246d3/snapshots/2026-02-11T21%3A01%3A11.086592Z)
- A vendor blog's "20–50% CTR gain" claim for split tests is unverified. — [gyre.pro](https://gyre.pro/blog/youtubes-new-title-ab-testing-tool-everything-creators-need-to-know)
- Guides recommend testing different angles (keyword title vs emotional hook vs curiosity gap), not rewordings. Because the judge is watch time, the winner can differ from what a CTR-only tool would pick. — [OutlierKit](https://outlierkit.com/resources/youtube-ab-testing-3-variants-guide-2026/), [YouTube Help 16391400](https://support.google.com/youtube/answer/16391400?hl=en)

### Inferences
- The variants big channels test differ by **angle**, not by wording: subject-forward/factual vs stake/mystery ("Porsche's €3.1B EV Mistake" vs "The Car That's Supposed to Save Porsche"; "Hong Kong Is Building an $8BN Groundscraper" vs "Why Hong Kong Is Laying a Skyscraper on its Side"). An automated system should generate 3 structurally different titles per video (for example, (a) named entity + concrete number, (b) "Why/How" + surprising verb, (c) state-change statement) and run Test & Compare on every long-form upload.
- Watch-time-share judging punishes titles that over-promise, because clicks that bounce lower watch time. That is a built-in guard against clickbait.
- A small channel will often get "Inconclusive" because it has too few impressions. Learnings should be pooled across many videos (a log of which structure won) rather than trusted one test at a time.

### Gaps
- No public aggregate of Test & Compare outcomes exists: neither the share of Winner vs Performed Same results nor the typical effect size. No big econ/business creator I found has published their title-test results.
- I could not confirm which of the observed variants actually won.

## 3. Pattern library: breakout titles from faceless econ/business channels, and structure frequencies among breakouts vs typical uploads

### Takeaway
Of the 89 core-niche breakouts (≥2x channel median), the commonest structure is a **declarative state-change claim about a named subject** ("X Is Breaking", "X Has Landed", "X Is in Trouble"), at about 30%. Next come "Why [surprising fact]" (about 18%) and "How [actor] [strong verb] [object]" story titles (about 16%). Then "The [Adj] [Noun] of X" labels, truth/hidden-info frames, and vs/decline series formats. Questions are rare among breakouts. The "The [Adj] X…/The X Problem/Crisis" frame was over-represented across all channels (15% vs 8%, z = +2.45), but not significantly in the core subset (11% vs 8%).

### Cited Findings
Channel medians (latest 30 long-form uploads, 9 Nov 2026; source: each channel's `/videos` page):

| Channel | Channel ID | Median views |
|---|---|---|
| How Money Works | UCkCGANrihzExmu9QiqZpPlQ | 820,000 |
| Economics Explained | UCZ4AMrDcNrfy3X6nsU8-rPg | 574,500 |
| PolyMatter | UCgNg3vwj3xt7QOrcIDaHdFg | 285,500 |
| Money & Macro | UCCKpicnIwBP3VPxBAZWDeNA | 231,500 |
| Modern MBA | UCbzVRTkX3bzNZuBd9In4XyA | 262,500 |
| Company Man | UCQMyhrt92_8XM0KgZH6VnRg | 160,000 |
| Logically Answered | UCZRoNJu1OszFqABP8AuJIuw | 211,000 |
| Casual Finance | UCrNfRFWnLC3tCy1TnyhVQ7g | 628,000 |
| Wendover Productions | UC9RM-iSvTu1uPJb8X5yp3EQ | 1,050,000 |
| Half as Interesting | UCuCkxoKLYO_EQ2GeFtbM_bw | 379,500 |
| Business Casual (dormant since 2022) | UC_E4px0RST-qFwXLJWBav8Q | 412,000 |
| Micro | UCJVXj8BvHykEklEeKjFwaXQ | 311,500 |
| Maxinomics | UCUEmaeh13ai1ivT5wzz5Lhg | 1,200,000 |
| Mark Tilbury Economics | UCNIoLiHvnuKTKoJuLQUS--A | 300,500 (16 videos) |
| Business Explains The World | UCDEs0NoYs8QTTA6YLBrsqGg | 470,500 |
| Wall Street Millennial | UCUyH4QfXX-5NOT0bULqG6lQ | 158,500 |
| MagnatesMedia | UCE4Gn00XZbpWvGUfIslT-tA | 820,000 |
| ColdFusion | UC4QZ_LsYcvcq7qOsOhpAX4A | 948,500 |
| TLDR Business | UCEVRlkXYhvrtfdqRNvydl3w | 190,500 |
| Moon | UCmFeOdJI3IXgTBDzqBLD8qg | 592,500 |
| Asianometry | UC1LpsuAUaKoMzzJSEt5WImw | 221,000 |
| The B1M | UC6n8I1UDTKP1IWjQMg6_TwA | 1,300,000 |
| Urban Atlas | UCKIwJ734FQFP2nWBxvNx_YQ | 88,000 |
| Old Money Dynasty | UCufvVan2COV7M3FX5dPdlHA | 11,000 |
| Financial Flash | UCO8Q2qjHt0mA6FYw6FG2fRA | 29,500 |
— Source URL pattern: `https://www.youtube.com/channel/<ID>/videos`, e.g. [Economics Explained](https://www.youtube.com/channel/UCZ4AMrDcNrfy3X6nsU8-rPg/videos), [PolyMatter](https://www.youtube.com/channel/UCgNg3vwj3xt7QOrcIDaHdFg/videos), [Money & Macro](https://www.youtube.com/channel/UCCKpicnIwBP3VPxBAZWDeNA/videos), [Modern MBA](https://www.youtube.com/channel/UCbzVRTkX3bzNZuBd9In4XyA/videos), [Company Man](https://www.youtube.com/channel/UCQMyhrt92_8XM0KgZH6VnRg/videos), [Logically Answered](https://www.youtube.com/channel/UCZRoNJu1OszFqABP8AuJIuw/videos), [Casual Finance](https://www.youtube.com/channel/UCrNfRFWnLC3tCy1TnyhVQ7g/videos), [Wendover](https://www.youtube.com/channel/UC9RM-iSvTu1uPJb8X5yp3EQ/videos), [Half as Interesting](https://www.youtube.com/channel/UCuCkxoKLYO_EQ2GeFtbM_bw/videos), [Business Casual](https://www.youtube.com/channel/UC_E4px0RST-qFwXLJWBav8Q/videos), [Wall Street Millennial](https://www.youtube.com/channel/UCUyH4QfXX-5NOT0bULqG6lQ/videos), [MagnatesMedia](https://www.youtube.com/channel/UCE4Gn00XZbpWvGUfIslT-tA/videos), [TLDR Business](https://www.youtube.com/channel/UCEVRlkXYhvrtfdqRNvydl3w/videos), [Moon](https://www.youtube.com/channel/UCmFeOdJI3IXgTBDzqBLD8qg/videos), [Mark Tilbury Economics](https://www.youtube.com/channel/UCNIoLiHvnuKTKoJuLQUS--A/videos), [Business Explains The World](https://www.youtube.com/channel/UCDEs0NoYs8QTTA6YLBrsqGg/videos)

**Pattern library: 89 core-niche breakouts (ratio to channel median, views rounded, age), grouped by structure (my manual classification):**

A. **Declarative state-change / verdict about a named subject** ("X Is [Breaking/In Trouble/F*cked/Running Out]", "X Has Landed", "X May Have Just Solved Y"). 30 titles, the largest group.
- The New American Housing Crisis Has Landed — Casual Finance 3.8x (2.4M, 1mo)
- The World's Safest Market Is Breaking — Casual Finance 2.9x (1.8M)
- The SpaceX IPO... It's Worse Than You Think — Casual Finance 2.7x (1.7M)
- The Stock Market Is Being Used as a Dumping Ground — Casual Finance 2.2x
- America Is Walking Into Something It Can't Stop — Casual Finance 2.2x
- To Save the Economy... We're About to Break It — Casual Finance 2.4x
- Brace For Impact. — Casual Finance 3.2x (2.0M, 7mo)
- OpenAI is Suddenly in Trouble — ColdFusion 2.3x (2.2M)
- Australia May Have Just Solved The Housing Crisis — Economics Explained 3.0x (1.7M)
- Finally a Country Is Taxing Its Billionaires — Economics Explained 2.4x (1.4M)
- Economics Is A Junk Science — Economics Explained 2.1x (1.2M)
- 50% Of AI Data Centers Have Quietly Been Cancelled Or "Delayed" — How Money Works 2.1x (1.7M)
- The Carvana Situation Gets Worse... — Logically Answered 2.7x (580K)
- The Fiverr Situation Gets Worse... — Logically Answered 2.1x (440K)
- Small businesses are obsessed with AI slop... — Logically Answered 2.9x (613K)
- Every Bond Market In The World Is Breaking — Mark Tilbury Economics 3.3x (982K)
- This is What 'Always' Happens Before a Market Crash — Mark Tilbury Economics 2.1x
- China Found Something Better Than Oil — Maxinomics 5.9x (7.1M, 1mo)
- America Will Be the Last Superpower, Here's Why — Maxinomics 3.7x (4.4M)
- Adobe Is Completely F*cked. — Moon 3.2x (1.9M)
- Apple Is Now Completely F*cked — Moon 2.0x
- Miami Is Everything Wrong With Society — Moon 3.2x
- George Orwell Tried To Warn You — Moon 2.7x
- Russia is Running Out of People — PolyMatter 3.4x (963K)
- BlackBerry is back… and they're not selling phones — TLDR Business 2.8x (539K)
- China Will Create A Historic Memory Glut — Wall Street Millennial 3.0x (472K)
- Musk's Boring Company Is Even Dumber Than You Think — Wall Street Millennial 2.3x
- Tesla Mocks Roadster Pay Pigs With Clown Car Performance — Wall Street Millennial 2.1x
- America's Carrier Fleet Has Become (almost) Impossible To Maintain — Micro 2.3x
- Your Favorite YouTube Channel is (Probably) Owned By Private Equity — Micro 5.8x (1.8M)

B. **"Why [surprising fact]"**. About 16 titles.
- Why Only Three Countries Bother Building Ships Anymore — Micro 10.6x (3.3M)
- Why Do Asian Mega-Corporations Do... Everything? — Micro 3.0x
- Why Almost Every Airline Has Sued This One Website — Half as Interesting 6.6x (2.5M)
- Why Rolex Won't Sell You Their Most Expensive Watches — Half as Interesting 4.7x (1.8M)
- Why It's Illegal to Call a Drug "Stroebenazoline" — Half as Interesting 2.5x
- Why A National Debt Default Now Looks Genuinely Possible... (sort of) — How Money Works 3.7x (3.0M)
- Why The U.S. Economy Has Not Collapsed Yet — Mark Tilbury Economics 4.7x (1.4M)
- Why Buffets Suddenly Disappeared — Modern MBA 3.2x (835K)
- Why Self-Checkout Failed to Replace Cashiers — Modern MBA 2.7x
- Why Texas BBQ Joints Rarely Survive — Modern MBA 2.7x
- Why Smashburgers Are Everywhere — Modern MBA 2.4x
- Why BuzzFeed & VICE Went Extinct — Modern MBA 2.0x
- Why There Are No Flights Between India and China — PolyMatter 3.2x
- Why This Toxic Lake Is Suddenly Worth Trillions — Business Explains The World 4.0x (1.9M)
- Here's Why China Is Killing The Global Recycling Industry — Business Casual 6.8x (2.8M)
- Why I'm Suing YouTube. — Business Casual 5.6x (channel-event outlier)

C. **"How [actor] [strong verb] [object]" story / mechanism**. About 15 titles.
- How A Single Costco Changes Its Local Economy — Micro 10.0x (3.1M)
- How A Single Hedge Fund Killed Chipotle — Modern MBA 2.3x
- How Microsoft Wasted $113 Billion on Xbox — Modern MBA 2.5x
- How Pizzerias Really Make Money — Modern MBA 2.5x
- How China Killed Hong Kong's Economy — PolyMatter 2.1x
- How the Channel Tunnel Works — Wendover 2.2x (2.3M)
- How Planes Fly Without Air Traffic Control — Half as Interesting 2.6x
- How America's Farms Became Inferior To Europe's — Business Explains The World 2.3x
- How We Still Have Any Trees Left — Business Explains The World 2.6x
- $1 Billion To Forgotten: How Dollar Shave Club Lost Everything — Logically Answered 6.6x (1.4M)
- J.P. Morgan Documentary: How One Man Financed America — Business Casual 12.9x (5.3M)
- How Andrew Carnegie Became The Richest Man In The World — Business Casual 9.7x (4.0M)
- How Ford Built America - The Man Behind The Automobile — Business Casual 2.9x
- How Amazon Pays $0.00 In Taxes (Yes, Legally) — Business Casual 2.3x
- From Challenger to Winner: The Rise of Revolut — TLDR Business 2.3x

D. **"The [Adj] [Noun] (of X)" label / "The X Crisis"**. About 10 titles.
- The Crumbling Business of Marijuana — Modern MBA 6.5x (1.7M)
- The College Enrollment Crisis — PolyMatter 3.3x
- America's Birth Rate "Crisis" — PolyMatter 2.1x
- The Worlds Most Complicated Video Game Has A Wealth Inequality Problem — Micro 9.3x (2.9M)
- The Debt-Fueled Collapse of China's Top Machine Tool Maker — Asianometry 2.4x
- Rockefeller: The World's First Billionaire — MagnatesMedia 9.4x (7.7M)
- The $47 Billion Cult — MagnatesMedia 2.4x
- The Simple Question Socialism Couldn't Answer — Maxinomics 2.6x
- The Rebirth Of Microsoft: The Rise and Rise of Satya Nadella — Business Casual 3.4x
- America's Forgotten Titan: George Westinghouse — Business Casual 2.2x

E. **Truth / hidden-info / "they"**. About 7 titles.
- The CRAZY Truth About McDonald's — MagnatesMedia 3.5x (2.9M)
- The INSANE Truth About IKEA — MagnatesMedia 2.8x
- The Untold TRUTH Of Nintendo — MagnatesMedia 2.2x
- They're Lying to You About Nuclear Energy — Maxinomics 3.4x (4.1M)
- What They're Not Telling You About Data Centers — Maxinomics 2.0x
- Here's Who Really Caused the Great Recession — Business Casual 3.6x
- What 'Made In America' ACTUALLY Looks Like — Business Explains The World 2.1x

F. **Questions**. 5 titles.
- WTF Is Happening To The Car Market? — How Money Works 2.7x (2.2M)
- Can Meta Actually Survive This? — How Money Works 2.2x
- What happens when you stop taxing billionaires? — Money & Macro 2.3x
- Is the Dollar finally on the way out? — Money & Macro 2.1x
- What Xi Jinping Fears More than America — PolyMatter 2.6x (question-shaped, no "?")

G. **Series formats (vs / decline)**. Company Man.
- Gatorade vs. Powerade 3.9x; Sega vs. Nintendo 2.3x; The Decline of Fazoli's...What Happened? 2.3x

H. **First-person stunt / report**. Business Explains The World.
- I Visited Abandoned Oil Rigs — and Found Something Terrifying Underwater 11.3x (5.3M); We Sent Our CEO To Dubai's Supercar Junkyards 3.2x

Adjacent-niche breakouts (not counted in the core 89, but useful patterns): "WTF Happened to Labubu?" (Fortune & Fall, 2.1M on a 1.2K median); "The $20 Billion Retail Empire Destroyed By One Bad Idea: J.C. Penney" (Old Money Dynasty 23.7x); "Why You Wouldn't Last a Week in The Breakers in 1895" (7.9x); "The Rise and Fall of Starbucks | Why America Is Turning Away From Starbucks" (Financial Flash 91.5x); "The World's Biggest Airport is About to Land" (B1M 3.5x); "The Horrors of The Silk Road" (Urban Atlas 25x). — [Fortune & Fall](https://www.youtube.com/channel/UCDVhAmEXRKrJLTsKSAF-hBQ/videos), [Old Money Dynasty](https://www.youtube.com/channel/UCufvVan2COV7M3FX5dPdlHA/videos), [Financial Flash](https://www.youtube.com/channel/UCO8Q2qjHt0mA6FYw6FG2fRA/videos)

**Typical or low performers, for contrast** (ratio under 0.6): "Why Texas Wins" (Wendover 0.57x), "Why the job market is collapsing" (Mark Tilbury 0.06x), "China's Plan to End the US Dollar" (0.23x), "How Boomers STOLE Gen Z's Future" (0.19x), "Iran's crumbling economy" (Money & Macro 0.53x), "How Europe Became 'Un-Investable'" (Micro 0.58x), "The Panama Canal Is Dying... (Kinda)" (Micro 0.56x), "Movie Theaters Are Just Airlines With Popcorn" (Modern MBA 0.54x), "Why Only Nvidia Makes Money From AI" (Modern MBA 0.51x), "How Tonga Made $100 Million Renting Space in Outer Space" (Half as Interesting 0.37x), "The Nuke That Almost Erased the US East Coast" (ColdFusion 0.16x). — primary data (RSS feeds, e.g. [Mark Tilbury RSS](https://www.youtube.com/feeds/videos.xml?channel_id=UCNIoLiHvnuKTKoJuLQUS--A))

**Regex-based structure frequencies (all 708 mature videos; breakouts vs the rest):**
- "The [Adj] X of Y / The X Problem/Crisis/Collapse/Business/Rise/Fall/Truth": 15% vs 8%, z = +2.45, median ratio 1.27 (n = 66). Core subset: 11% vs 8%, z = +0.95.
- "X Is/Are [collapsing/breaking/f*cked/trouble/running out/worse/back]": 6% vs 4% (z = +1.30), median ratio 1.20 (n = 30). Core subset: 8% vs 4%, z = +1.40.
- Truth/real reason/secret/untold/lying: 6% vs 4% (z = +1.30), median ratio 1.07.
- Rise and fall / decline / what happened: 3% vs 4%; core subset 1% vs 4%. Not a breakout driver, except as a channel's series format.
- X vs Y: 2% vs 1% (n = 6, too few to judge).
- Why: 14% vs 15%; How: 11% vs 13%; Question: 6% vs 16% (z = −2.97). — primary data

### Inferences
- The breakout titles in this niche do three things together: (1) **name a concrete subject people already care about** (Costco, Rolex, OpenAI, Russia, China, the stock market, "your favourite YouTube channel"); (2) **attach an unexpected verb or state** (killed, wasted, quietly cancelled, is breaking, has landed, found something better than oil); (3) **leave one gap** (why, how, or "what that means for you"). Flat topic labels ("Iran's crumbling economy", "Why Texas Wins") have only a subject, and they cluster in the low tier.
- "Single" or "one" plus a big effect is a repeat winner: "How A Single Costco…" 10x, "How A Single Hedge Fund Killed Chipotle" 2.3x, "…This One Website" 6.6x, "Destroyed By One Bad Idea" 23.7x. Small cause, large consequence is a strong curiosity engine for econ.
- Mild hedges in parentheses or after an ellipsis ("(sort of)", "(almost)", "(Probably)", "Or 'Delayed'") show up in several breakouts (How Money Works 3.7x, Micro 2.3x and 5.8x). They make an extreme claim honest without losing the stake. That is useful for staying on the right side of clickbait rules.
- Formats in this niche are channel-specific. Company Man's "vs" and "Decline of…What Happened?", MagnatesMedia's "The [CAPS] Truth About X" and Logically Answered's "The X Situation Gets Worse…" are house series, and their breakouts come from topic choice within the series. An automated channel should pick 2–3 house templates and keep them consistent, then vary the subject.

### Gaps
- My breakout definition (≥2x the median of the latest 30 uploads) differs from 1of10's (10–100x average) and Returbe's (≥3x median). With only 30 videos per channel, all-time top videos are not captured, because YouTube's "Popular" sort was not reachable without the internal API.
- The structure classification was done by hand by one coder (me), with no inter-rater check.
- RSS gave only 15 items, and for Urban Atlas, Maxinomics, How They Make Billions, Asianometry and Business Explains The World most of those were Shorts, so I used the `/videos` tab instead. How They Make Billions had only 2 long-form videos and was excluded.

## 4. How titles and thumbnails divide the work (should thumbnail text repeat the title?)

### Takeaway
Practitioners agree that the thumbnail should **add** something the title does not say: a visual stake, a number, or a two-to-four-word tension phrase. It should not repeat the title. One measured sample (OverseerOS, 217 text-bearing thumbnails on million-view videos) found that only about 25% mostly or exactly repeat the title, and 46% are fully complementary. No study links repetition to CTR.

### Cited Findings
- Paddy Galloway (Jul 2024): view the title and thumbnail as one unit and check whether they complement, contradict or repeat each other. Pass the "glance test", and keep thumbnail text under about 5 words. — [Paddy Galloway on X](https://x.com/PaddyG96/status/1811083499044044951)
- OverseerOS (vendor, Aug 2026): 16,152 long-form videos with ≥1M views; OCR sample of 300 (202 channels), 298 processed. No reliable text: 25.2%. Among the 217 classifiable thumbnails: exact title match 4.1%, mostly repeats (≥80% of terms in the title) 21.2%, mixed overlap plus new words 28.6%, fully complementary 46.1%; 76% contain at least one new meaningful term. There is no performance comparison or control group, and the margin of error is about ±5.7 pp. — [OverseerOS thumbnail-text study](https://www.overseeros.com/blog/youtube-thumbnail-text-vs-title-study)
- Vendor guides frame the title as the promise and the thumbnail as the visual tension, with thumbnail text adding a "why" to the title's "what". — [OverseerOS click promise](https://www.overseeros.com/blog/youtube-click-promise), [OverseerOS alignment](https://www.overseeros.com/blog/youtube-title-thumbnail-hook-alignment), [Vmake](https://vmake.ai/blog/common-youtube-thumbnail-mistakes)
- An academic summary (16,215 covers) reportedly found that strong sentiment helps in thumbnails but hurts in titles. That would support emotional thumbnails paired with calmer, factual titles. I saw the summary only. — [Lingnan Scholars](https://scholars.ln.edu.hk/en/publications/clicks-for-money-predicting-video-views-through-a-sentiment-analy/)
- Test & Compare can test title+thumbnail **pairs**, so pairing itself can be measured. — [YouTube Help](https://support.google.com/youtube/answer/13861714)

### Inferences
- Rule for the automated system: the title carries the **subject + claim** in words (searchable, specific). The thumbnail carries the **stake** visually (the object, a chart arrow, a map, a price), plus at most 0–4 words that are not in the title, such as a number, a single verdict word like "BROKE", or a contrast like "$4 vs $40". Reject pairs where more than about 50% of the thumbnail's meaningful words appear in the title.
- Emotion goes on the image; specificity goes in the title. That matches the reported sentiment asymmetry and the register of the breakout titles (confident, mostly not shouty: only 10% contain an all-caps word).

### Gaps
- I found no study with CTR data comparing repeating vs complementary thumbnail text. I did not OCR the thumbnails of my 89 breakouts. That can be checked later with each video's `i.ytimg.com/vi/ID/maxresdefault.jpg`.

## 5. Clickbait limits: YouTube's misleading-title enforcement, and the line between curiosity and misleading in this niche

### Takeaway
YouTube enforces against **"egregious clickbait"**: a title or thumbnail that promises something the video does not deliver, especially for news and current events. Enforcement began in India in Dec 2024 with removals and no strikes at first, and was said to be extending to more countries. Curiosity gaps are fine as long as the video pays them off. For econ, the risk area is "breaking news" claims (a default, a crash, a resignation, a ban) that the video does not substantiate.

### Cited Findings
- Google India blog (18 Dec 2024): "Egregious clickbait occurs when the video's title or thumbnail includes promises or claims" that the video doesn't fulfil, especially for breaking news or current events. Examples: the title "the president resigned!" on a video that never covers a resignation, and a "top political news" thumbnail on a video with no news. YouTube "will start by removing content that violates this policy without issuing a strike", with enforcement focused on new uploads, rolling out in India first. — [Google India blog](https://blog.google/intl/en-in/products/platforms/strengthening-enforcement-against-egregious-clickbait-on-youtube/)
- A YouTube spokesperson (Jack Malon) told The Verge that enforcement would extend to more countries in the coming months. Critics noted that the line between "egregious" and milder clickbait is not defined, and that the appeals process is unclear. — [MediaNama](https://www.medianama.com/2024/12/223-youtube-to-begin-crackdown-on-egregious-clickbait-india/), [Fast Company](https://www.fastcompany.com/91252550/youtube-has-a-new-plan-to-combat-clickbait)
- Test & Compare picks winners by watch-time share, not CTR, explicitly to favour "high-quality engagement". Titles that win clicks but lose viewers do not win the test. — [YouTube Help](https://support.google.com/youtube/answer/13861714)
- Jake Thomas: provoke curiosity without misleading, and write the title before the script so the video delivers the promise. — [Vidpros](https://vidpros.com/insiders/jake-thomas-youtube-title-strategy/)
- vidIQ: "I was wrong" confession titles score below 0.5x and question endings 0.82x. Its strongest frames are concrete promises ("inside X", "turning X into Y"), not vague teases. — [vidIQ](https://vidiq.com/research/youtube-title-formulas-study/)

### Inferences
- Practical line for econ/business titles:
  - OK: "Why A National Debt Default Now Looks Genuinely Possible... (sort of)" — the claim is hedged and the video argues it.
  - OK: "50% Of AI Data Centers Have Quietly Been Cancelled" — only if the 50% figure is sourced in the video.
  - Risky: "The US Just Defaulted" or "The Fed Just Banned Cash" when nothing like that happened. That is a factual current-event claim, which is exactly YouTube's example category.
  - Risky: "Brace For Impact." works for Casual Finance (3.2x), but the vagueness is only safe because nothing factual is claimed.
- Automated-system rules: (1) every number or factual claim in a title must appear in the script with a source; (2) no "just happened / breaking / confirmed" verbs unless a dated source in the script supports them; (3) prefer hedges ("may have", "(almost)", "looks possible") over false certainty; (4) the first 30 seconds of the video must address the title's claim directly.

### Gaps
- I could not confirm whether egregious-clickbait enforcement has formally expanded beyond India as of Nov 2026. I found no 2025–2026 YouTube Help page that confirms a global rollout.
- There is no public data on how many videos were removed, or whether any finance or econ channel was hit.

## 6. Title language for search vs browse: should a title contain the search keyword?

### Takeaway
For this niche, the evidence leans toward **browse-first titles that still contain the core entity**. Million-view titles increasingly leave out exact topic words: 2025–26 videos contain at least one topic word 53% of the time, down from 63% before 2020. Yet about 45% still name a topic entity, usually in the first five words. My breakout library fits this: most breakouts name the entity (Costco, OpenAI, Russia, the stock market) but wrap it in a claim instead of a keyword phrase. No public study connects title keywords to traffic source.

### Cited Findings
- OverseerOS (vendor, Aug 2026), 3,073 English long-form videos with ≥1M views from 821 channels: only 0.9% contained the full machine-extracted topic phrase, 44.6% contained at least one topic entity, and 58.2% at least one meaningful topic word; median topic-word coverage was 25%. Of titles containing an entity, 67.6% had it in the first five words. By era: pre-2020, 51.8% entity / 62.6% any word; 2025–26, 39.4% entity / 53.1% any word (46.9% had zero topic words). Caveats: the topic phrase is generated by AI from the transcript, not a real search query; traffic sources are unknown; the sample is million-view videos only. — [OverseerOS keyword study](https://www.overseeros.com/blog/youtube-title-keywords-study)
- Traffic-share estimates from vendors vary: search is 5–20% of views on established long-form channels by one account and 15–40% by another; browse plus suggested is about 60–75%. These are unsourced vendor figures. — [learn.tubeai.app](https://learn.tubeai.app/blog/youtube-seo-metadata-optimization/youtube-traffic-sources-browse-search-suggested), [Tim Peakman](https://www.timpeakman.com/blog/youtube-traffic-sources-explained-search-vs-browse), [Veefly](https://veefly.com/blog/youtube-marketing/youtube-traffic-sources/)
- Practitioner guidance: search viewers arrive with a query, so match the query with the key phrase near the start. Browse viewers have no plan, so curiosity in the title and thumbnail does more work. — [Tim Peakman](https://www.timpeakman.com/blog/youtube-traffic-sources-explained-search-vs-browse), [Alan Spicer](https://alanspicer.com/youtube-browse-features-get-videos-youtube-homepage/)
- Returbe: "How to" titles reached 9.7% outliers, only 0.71x their channel's usual views. The plain searchable how-to form underperforms on views. — [Returbe](https://returbe.com/blog/youtube-titles-that-get-views). vidIQ: plain how-to with no twist scored 1.07x. — [vidIQ](https://vidiq.com/research/youtube-title-formulas-study/)
- A study of fisheries channels found that keyword optimisation in titles mattered for discoverability while most structural attributes did not (academic, narrow niche, search summary only). — [UCSC repository](https://dl.ucsc.cmb.ac.lk/jspui/handle/123456789/4852?mode=full)
- Primary data: the searchable-style "How the Channel Tunnel Works" (Wendover 2.2x, 2.3M) and "How Pizzerias Really Make Money" (Modern MBA 2.5x) are breakouts. Searchable explainer phrasing can win when the subject has evergreen search demand. — [Wendover](https://www.youtube.com/channel/UC9RM-iSvTu1uPJb8X5yp3EQ/videos), [Modern MBA](https://www.youtube.com/channel/UCbzVRTkX3bzNZuBd9In4XyA/videos)

### Inferences
- Hybrid rule: put the **entity** (company/country/asset/policy name) that a searcher would type in the first 3–5 words, and make the rest a browse claim. For example: "Costco's $1.50 Hot Dog Is a Loss Leader That Prints Money", not "How Costco Makes Money: Business Model Explained".
- For evergreen "how does X work" topics, a near-search title ("How the Channel Tunnel Works", "How Pizzerias Really Make Money") is fine, and adding one intensifier ("Really", "Actually") keeps browse appeal. For news-driven topics (AI bubble, debt, housing), use a browse-first state-change claim, because search demand for the exact phrase does not exist yet.
- Test & Compare can settle this per channel: run a search-phrased variant against a browse-phrased variant, and log which wins by topic type.

### Gaps
- No public dataset links title wording to traffic-source mix (search vs browse vs suggested). That data exists only inside each channel's Studio analytics, so the hybrid rule above is inferred, not measured.
- No source gave a measured search-traffic share specifically for econ/business explainer channels.
