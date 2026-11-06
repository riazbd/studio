# Which YouTube niche and format pays best for a fully automated faceless channel (state as of 7 November 2026)

Notes for the report writer. These extend `reports/ইউটিউব ফেসলেস চ্যানেল বিশ্লেষণ.md` ("the earlier report") and do not repeat it. Evidence labels used throughout:

- **[Measured]**: read from YouTube Studio or the API by the publisher.
- **[Disclosed]**: the owner's own revenue figure, with any third-party check named.
- **[Modelled]**: an estimate from a formula or tool.
- **[Vendor]**: a list published by a company selling tools, courses or dubbing. Weak evidence.
- **[Mine]**: my own arithmetic or judgement from the cited inputs.

Every "best faceless niches" list I saw is [Vendor]. YouTube publishes no official RPM-by-niche table, so every niche table is third-party ([autotube/ytmoneycalculator results via search](https://ytmoneycalculator.com/blog/average-youtube-rpm/)).

## Re-check of the earlier report's key numbers

### Takeaway
The earlier report's numbers transcribe correctly, but several carry more weight than they should. The biggest problem is Education & Science at $10.22, which sits oddly against AIR's own CPM and ad-load figures and should not be used as a planning number. Business & Finance at $2.01 rests on only 3 channels. The 28x Bangladesh gap is a CPM figure from June 2025.

### Cited Findings
**Confirmed unchanged**
- AIR long-form median $2.30, from 300 channels and 3,595 channel-months, May 2025 to May 2026. The page was last updated 1 Oct 2026 — [AIR monetization](https://air.io/en/air-data-findings/youtube-monetization-statistics-2026).
- All 10 rows of the TubeMind table match. It was published 12 Oct 2026, updated 2 Nov 2026, with data from 29 Oct 2026 — [TubeMind](https://tubemind.io/blog/faceless-youtube-channels).
- YPP entry changes on 1 Feb 2027 to 1,000 subs plus 8,000 qualified watch hours in 365 days or 20M qualified Shorts views in 90 days — [PPC Land](https://ppc.land/new-youtube-creators-face-8-000-hour-bar-for-ad-revenue-from-february-2027/).
- Shorts country RPMs and the Entertainment with/without-Shorts figures match — [AIR Shorts](https://air.io/en/air-data-findings/youtube-shorts-rpm-vs-long-form-how-much-do-shorts-earn-in-2026).

**Corrections and additions the earlier report lacks**
- **Sample bias:** AIR's samples are its own client channels with 10K to 50M subs, so they are not representative of all creators and exclude channels below 10K — [AIR monetization](https://air.io/en/air-data-findings/youtube-monetization-statistics-2026).
- **Channel counts are thinner than "under 10" suggests:** Business & Finance n=3, News n=3, Food n=6, Transport n=7. Education's count is not stated. Only Music (45) and Entertainment (40) are called stable — [AIR niche](https://air.io/en/air-data-findings/which-youtube-niche-makes-the-most-money-in-2026-ranked-by-real-rpm-and-cpm).
- **Named sub-niches:** AIR does not name geography, history, true crime or psychology, and does not say where they were filed — [AIR niche](https://air.io/en/air-data-findings/which-youtube-niche-makes-the-most-money-in-2026-ranked-by-real-rpm-and-cpm).
- **Shorts equivalence has widened:** the earlier report says 11,000–26,000 Shorts views per 1,000 long-form views. AIR now gives 11,000–34,000, with Crafting at about 34,000. Shorts take 0.03–8% of revenue across channels, "under 2%" for most — [AIR Shorts](https://air.io/en/air-data-findings/youtube-shorts-rpm-vs-long-form-how-much-do-shorts-earn-in-2026).
- **Country CPMs are old and are not RPM:** US $14.67 and Bangladesh $0.53 come from a June 2025 study of advertiser CPM, before YouTube's share and unmonetized views — [AIR monetization](https://air.io/en/air-data-findings/youtube-monetization-statistics-2026). FLAG: 17 months old.
- **"Qualified" is mostly explained:** the earlier report calls it undefined. YouTube's community post says these will be "referred to as qualified views and watch hours, previously valid public Shorts views and watch hours", which reads as a relabel. Neither document says what is excluded — [PPC Land](https://ppc.land/new-youtube-creators-face-8-000-hour-bar-for-ad-revenue-from-february-2027/).
- **New deadline:** creators must accept updated modules by 31 Jan 2027 or stop earning from those features on 1 Feb 2027 — [PPC Land](https://ppc.land/new-youtube-creators-face-8-000-hour-bar-for-ad-revenue-from-february-2027/).
- **The $88 first-month figure is weakly sourced:** it applies below 10K subs and links to a separate "six-month look", with no sample or definition on this page. It is outside the 10K–50M RPM sample — [AIR monetization](https://air.io/en/air-data-findings/youtube-monetization-statistics-2026).
- **AIR dating oddity:** the niche page is dated 1 Jul 2026 yet refers to September 2026 — [AIR niche](https://air.io/en/air-data-findings/which-youtube-niche-makes-the-most-money-in-2026-ranked-by-real-rpm-and-cpm).

### Inferences
- **[Mine] Education's $10.22 does not reconcile with AIR's own columns.** Multiplying Studio CPM × 55% × ad load × monetized rate gives these results:

  | Niche | Implied RPM | Reported RPM | Reported ÷ implied |
  |---|---|---|---|
  | Health & Sport | $1.19 | $1.23 | 1.03 |
  | News & Politics | $2.25 | $2.60 | 1.16 |
  | Food & Cooking | $1.91 | $2.25 | 1.18 |
  | Entertainment | $1.97 | $2.43 | 1.23 |
  | **Education & Science** | **$4.61** | **$10.22** | **2.22** |

  Multiplying medians is only approximate, and Premium revenue explains some excess. Even so, Education is the clear outlier. Inputs: [AIR niche](https://air.io/en/air-data-findings/which-youtube-niche-makes-the-most-money-in-2026-ranked-by-real-rpm-and-cpm).
- **[Mine] Education's other figures point the same way.** Its P25–P75 of $2.31–$19.50 is very wide. AIR's Shorts page also gives $18.23 and $14.97 for small and medium Education channels ([AIR Shorts](https://air.io/en/air-data-findings/what-is-youtube-shorts-rpm-in-your-niche-in-2026)), both above the pooled $10.22. Either a few high-RPM, US-heavy channels dominate, or the samples differ. Plan on **$3–6 RPM**, with $10+ as upside only.
- **[Mine] Measured vs modelled gap:** TubeMind's US-audience RPM is 6.7x AIR's measured figure for health ($8.23 vs $1.23) and 2.8x for cooking ($6.24 vs $2.25). Categories differ and AIR audiences are global, so treat TubeMind's RPM as a ceiling for a nearly all-US audience.
- **[Mine] Why vendor tables run high:** OutlierKit calls its CPM figures "planning estimates, not a survey" and models RPM as about half of gross CPM ([OutlierKit](https://outlierkit.com/resources/faceless-youtube-channels/)). That ignores coverage, since only 32–77% of views serve an ad, and its gross finance CPM of $15–45 compares with a measured Studio CPM of $4.84 (n=3).
- **[Mine] Zack D. Films revenue check:** the peak week of 1.39B views is about 6B views a month. At AIR's $0.07–$0.328 Shorts RPM that is about $0.4M–$2.0M a month, well below OutlierKit's $3.82M–$21.17M cited in the earlier report. Use neither as proof.

### Gaps
- AIR's Education channel count and country mix are unpublished, so I cannot confirm why its RPM is so high.

## Which niches have the best mix of measured RPM, demand, breakouts and automation fit?

### Takeaway
No niche scores well on all four, and none of the 12 has a clean measured RPM at the sub-niche level. Data-led geography and science explainers have the best mix of evidence. Finance has the highest claimed upside on the weakest measurement. Hindi and Urdu have the most views and low money. Kids, health, listicles and true crime each have a structural problem.

### Cited Findings
- AIR long-form measured RPM (median, P25–P75, share of views monetized where stated): Education & Science $10.22, $2.31–$19.50, 77%; Lifestyle $2.98, 61%; Entertainment $2.43, $0.88–$5.02, 55%; Gadgets & Tech $2.33, $0.70–$3.71, 34%; Music $2.28; Food $2.25, 54%; Gaming $2.05; Business & Finance $2.01, $0.73–$5.17 (n=3); Health & Sport $1.23, $0.72–$1.53, 44%; Kids & Teens $0.33, $0.16–$0.88, 32% — [AIR niche](https://air.io/en/air-data-findings/which-youtube-niche-makes-the-most-money-in-2026-ranked-by-real-rpm-and-cpm).
- Seasonality differs: Q4 lift is +60% for Business & Finance (n<10), +39% Food, +22% Kids, +13% Tech, +12% Health, +11% Education, +4% Entertainment. Median all-niche RPM is $1.56 in January and $2.35 in November — [AIR monetization](https://air.io/en/air-data-findings/youtube-monetization-statistics-2026).
- TubeMind "young breakout" means a faceless channel under 365 days old whose best video in the last 30 days hit at least 2x its average views. The "faceless" label is an estimate, and the index covers about 15,400 channels — [TubeMind](https://tubemind.io/blog/faceless-youtube-channels).
- vidIQ (12 Jun 2026) ranks personal finance S-tier at $15–22 estimated US CPM, applied AI B-tier at $8–25, and frugal living B-tier at $12–18, all possible without a presenter. It reviewed "hundreds" of channels under 100K subs, published no exact count, hand-selected breakout examples, and made no saturation finding — [vidIQ](https://vidiq.com/research/profitable-youtube-niches-small-channels/).
- Vendor-only ranges: finance $15–45 CPM, tech $8–22, history and true crime $5–12, space and science $5–12, travel and geography $3–10, top-10 lists $3–8, sleep $4–10, with no psychology figure and no sample sizes — [OutlierKit](https://outlierkit.com/resources/faceless-youtube-channels/). Geography RPM claims run $3–7, $4–10 and $5–12 across vendor pages, noting that mixed audiences dilute it ([search results, including Fluxnote, Virvid and Faceless.my](https://fluxnote.io/guides/highest-paying-youtube-niches-2026-rpm-cpm)).
- Outlier rate (videos at 10x channel average): "faceless automation" 3.1%, personal finance 16.7%. Sample not stated, and only 2 of 6 niches are shown — [OutlierKit](https://outlierkit.com/resources/faceless-youtube-channels/).
- True crime has a structural ad problem. Official guidelines put "a documentary on a recent homicide featuring descriptive language of the circumstances of death" in **limited ads**, while reports without graphic casualty descriptions get full ads. "Artistic, educational, documentary, or scientific representation of controversial issues" is also limited — [YouTube Help](https://support.google.com/youtube/answer/6162278).

### Inferences
**[Mine] Comparison matrix.** Breakout rate = young breakouts ÷ faceless channels in the niche. "Value per video" = TubeMind median views × RPM ÷ 1000, an upper bound that assumes a nearly all-US audience. These are figures for existing tracked channels, not new ones.

| Rank | Niche | Measured RPM (AIR, closest category) | Breakout rate | Median views | Value per video (TubeMind RPM) | Automation fit, no filming | Main problem |
|---|---|---|---|---|---|---|---|
| 1 | Geography, maps | None; Education possible but unconfirmed | **25.0%** (44/176) | 22,252 | $137 | **High**: code maps and data | Mixed-country audience lowers RPM |
| 2 | Finance, business explainers | $2.01 (n=3), P75 $5.17 | No data | No data | No data | **High**: charts | AI host persona banned; accuracy burden |
| 3 | Science explainers | $10.22 (see re-check) | No English data | No data | No data | Medium to high: physics and maths suit code; biology harder | Quality bar set by Kurzgesagt |
| 4 | Psychology | None | No data | No data | No data | Medium | No data at all; health persona risk |
| 5 | Tech, applied AI | $2.33, only 34% monetized | No data | No data | No data | Medium to high: screen capture | Fast obsolescence |
| 6 | History docs | None | **10.8%** (22/204) | 15,404 | $57 | Medium to high | Lowest breakout rate; AI flood |
| 7 | Sleep, ambient | Music proxy $2.28 | 17.8% (46/259) | 7,575 | $42 | **Very high** | 89% faceless; clone signature; reused-content rule |
| 8 | Hindi facts, mystery | None | 26.9% (46/171) | 35,344 | $203 at US RPM, **$24 at 0.12 factor** | High | Views are worth little |
| 9 | True crime, mystery | None; Entertainment proxy $2.43 | No data | No data | No data | Medium | Limited ads; fabrication precedent |
| 10 | Listicles | Entertainment proxy $2.43 | No data | No data | No data | High | Named template risk |
| 11 | Health | **$1.23** | 18.2% (37/203) | 12,417 | $102 at $8.23, **$15 at measured** | Medium | Lowest adult RPM; AI doctor ban |
| 12 | Kids | **$0.33** | No data | No data | No data | High | 3M views per $1,000; AI backlash |

- Also noted: Nature & Animals scores well on demand (21.2%, 20,149 views, $136) but relies on real footage, and its best length is 20–60 minutes. It fails the "no custom filming, low reused-content risk" test. Islamic reminders has a 24.8% breakout rate but only 7,489 median views, and I found no measured RPM.
- Animated fiction is not in the brief but is the operator's current project direction. Its closest measured proxy is Entertainment at $2.43, and YouTube's July 2026 wording names "templated storyline" and repeated characters in repeated situations (earlier report, Tubefilter). It should be held to the same test as the options above.
- The niche ranking above weighs evidence as well as upside. Finance would be first on upside alone.

### Gaps
- No source provides breakout counts for science, finance, tech, psychology, true crime, listicles or kids. TubeMind's other niche reports did not surface in search.
- One vendor page reportedly mentions a true-crime creator at $1.80 RPM with an 80% US audience. I could not trace it to a specific page, so it is not used.

## What visuals does success require, and can code, stock or AI compete?

### Takeaway
Script and data matter most in maps, finance, economics and maths-style science, and these are also the best fit for free, code-rendered visuals. No study measures visual style against revenue, so this rests on indirect evidence.

### Cited Findings
- YouTube says original perspective, organized narrative, educational value or added commentary keeps content monetizable, and AI is fine with "genuine creative input" (earlier report, [Dexerto](https://www.dexerto.com/youtube/youtube-cracks-down-on-unsatisfying-or-off-putting-videos-with-demonetization-3387786/)).
- A vendor ranking describes RealLifeLore's format as "maps, data viz + narration" ([Faceless.my via search, not opened](https://faceless.my/youtube/top-faceless-youtube-channels/)).
- Explainer channels such as Modern MBA and How Money Works average around 800–900K views per video (undated vendor snapshot, earlier report, [OutlierKit](https://outlierkit.com/resources/faceless-youtube-channels/)).
- Davis's operation uses TubeGen, Claude for scripts and visuals, and ElevenLabs for narration, at as little as $60 per six-hour video by his own account — [Fortune](https://fortune.com/2025/12/30/ai-slop-faceless-youtube-accounts-adavia-davis-user-generated-content/). FLAG: Dec 2025, before the July 2026 policy clarification.
- Generated video costs $24 per minute on Veo 3.1 at 1080p (Aug 2026, earlier report, [InVideo](https://invideo.io/blog/ai-video-model-pricing)).
- Human-animated Kurzgesagt was still wrongly penalized as AI slop in July 2026 (earlier report, [Kotaku](https://kotaku.com/youtube-mistakenly-penalizes-popular-science-channel-kurzgesagt-for-ai-generated-slop-2000722702)).

### Inferences
- **[Mine] Visual needs by niche:**

  | Niche | What success needs | Code | Stock | AI images/video | Verdict |
  |---|---|---|---|---|---|
  | Geography | Animated maps, overlays, data | **Strong** | Supplement | Rarely needed | Script and data win |
  | Finance, economics | Charts, timelines, documents | **Strong** | Some | Rarely needed | Script and data win |
  | Science | Diagrams, simulations, illustration | Strong for physics and maths | Weak | Useful, accuracy risk | Mixed |
  | Psychology | Metaphor illustration | Weak | Weak | Workable | Style drives clones |
  | History | Period imagery | Weak to medium | Limited | Workable, accuracy risk | Clone-prone |
  | True crime | Case documents, photos | Medium | Weak | Risky for real people | Rights and policy risk |
  | Tech | Screen capture, demos | Strong | Weak | Weak | Needs real product use |
  | Sleep | Calm visual loop | Strong | Strong | Strong | Visuals do not differentiate |
  | Nature | Real wildlife footage | Weak | Reused-content risk | Off-putting risk | Not footage-free |
  | Kids | Character animation | Medium | None | Backlash | Avoid |
  | Listicles | Many varied clips | Weak | Strong, generic | Workable | Most templated |

- **[Mine] The voice is the weak link.** With no own voice, AI narration is forced. The only direct evidence is AIR's three-channel AI-dub case, with 4–10x lower retention on dub tracks than human ones (earlier report). That concerns dubs, not original narration, and is a small sample, so it is a warning and not a measure.
- **[Mine] Code does not make a channel safe by itself.** A code-rendered pipeline risks looking templated if every video has the same structure, and channel-level patterns are the enforcement risk. Visual structure should vary by story.

### Gaps
- I found no measured link between visual style and retention or RPM.
- I found no independent test of current AI narration against human narration for original long-form content.

## Long-form vs Shorts vs both: where does the money come from, and what length earns best?

### Takeaway
For this operator the money is in long-form. Shorts are at most a discovery tool at 1–5 a month, and from 1 Feb 2027 a channel under 10M Shorts views per 90 days earns no Shorts revenue share. The 8-minute mid-roll rule is official, but I found no measured data showing which length above it pays best.

### Cited Findings
- Most niches earn $0.07–$0.20 on Shorts. By country: US $0.328, Australia $0.193, UK $0.166, Canada $0.165, Germany $0.163 — [AIR Shorts](https://air.io/en/air-data-findings/youtube-shorts-rpm-vs-long-form-how-much-do-shorts-earn-in-2026).
- Exceptions: Shorts are 41% of revenue for large Kids channels posting 21+ a month, and small Music channels need only about 1,100 Shorts views to match 1,000 long-form views — [AIR Shorts](https://air.io/en/air-data-findings/youtube-shorts-rpm-vs-long-form-how-much-do-shorts-earn-in-2026).
- Entertainment: long-form RPM was $4.58 in no-Shorts months and $1.84 in Shorts months. Channels mixing formats had Shorts at 26% of views but 1.5% of revenue, with monthly revenue of $559 vs $2,979 for pure long-form channels. Correlation is not proven causal — [AIR Shorts](https://air.io/en/air-data-findings/youtube-shorts-rpm-vs-long-form-how-much-do-shorts-earn-in-2026).
- Gaming showed only about −4% ($3.42 to $3.29). AIR's Education sample contained no Shorts channels, and its Education Shorts RPM is a hypothetical, not a measurement. Its suggested level is 1–5 Shorts a month — [AIR Shorts](https://air.io/en/air-data-findings/youtube-shorts-rpm-vs-long-form-how-much-do-shorts-earn-in-2026); [AIR niche Shorts](https://air.io/en/air-data-findings/what-is-youtube-shorts-rpm-in-your-niche-in-2026).
- Shorts floor from 1 Feb 2027: "In order to earn Shorts Rev Share in the upcoming month, you'll have to have had 10 million views over the last 90 days" — [PPC Land, quoting Amjad Hanif](https://ppc.land/youtube-vp-cites-a-few-cents-to-justify-10-million-shorts-view-floor/).
- Official mid-roll rule: "On monetized videos that are 8 minutes or longer, you can turn on ads during the middle of the video." Automatic slots are on by default, "ad slots are not guaranteed to serve ads", and mid-sentence slots are less likely to serve — [YouTube Help](https://support.google.com/youtube/answer/6175006).
- TubeMind's best length: 8–20 min for geography, cooking, Urdu facts and sports; 20–60 min for history, health, nature, Islamic and Hindi facts; 3 hours+ for sleep. The derivation is not explained — [TubeMind](https://tubemind.io/blog/faceless-youtube-channels).
- Length-to-RPM claims are unsupported vendor figures: 8–10 min at $12–15 and 18–22 min at $20–28 ([Fluxnote](https://fluxnote.io/guides/youtube-mid-roll-ads-minimum-video-length-2026)), far above AIR's measured $2.30 median. Other pages claim +30–40% or +50–100% lift from mid-rolls and do not agree.
- One unverified 2026 analysis shows adjusted reach of 1.26x at 12–20 min and 1.20x at 20–30 min, with no RPM — [WaveVision](https://www.wavevision.io/blog/does-video-length-affect-your-youtube-performance-what-the-data-shows).
- Livestreams: heavy streamers earn $5.67 per 1,000 live views and $4.59 on regular video, and live beat long-form in 5 of 10 segments. This is correlational, based on 127 monetizing channels — [AIR monetization](https://air.io/en/air-data-findings/youtube-monetization-statistics-2026).

### Inferences
- **[Mine] Scale of the Shorts floor:** 10M Shorts views in 90 days at $0.15 RPM is about $1,500, or $500 a month. A channel below that point earns $0 from Shorts ads. A long-form channel posting 1–5 Shorts a month will rarely reach it, so its Shorts should be judged only as trailers.
- **[Mine] Equivalent views:** 100K long-form views at $2.30 earn $230. Matching that at $0.15 takes about 1.5M Shorts views.
- **[Mine] Length recommendation:** aim for **10–14 minutes**, with occasional 18–25 minute flagship videos when the story supports it. This clears the 8-minute line, fits TubeMind's geography band, and limits scripting and render load. It is a judgement, because the measured length-to-RPM curve does not exist. Do not pad: viewers who leave before a slot never see the ad.
- **[Mine] Watch-hour effect:** the gate rewards average view duration. 8,000 hours takes about 80,000 views at 6 minutes AVD, 60,000 at 8 minutes, 24,000 at 20 minutes and 10,700 at 45 minutes. This is the one real advantage of long sleep content.
- **[Mine] The old-rules window is probably out of reach.** It is 86 days to 1 Feb 2027. Under old rules, 4,000 hours takes about 30,000–40,000 views at 6–8 minutes AVD, plus 1,000 subs. It is possible only with an early breakout, so plan around 8,000 hours and treat earlier entry as a bonus.
- **[Mine] Revenue targets at plausible RPMs:** $500 a month takes about 125,000 views at $4 RPM or 217,000 at $2.30. $2,000 a month takes about 500,000 at $4 or 870,000 at $2.30.

### Gaps
- There is no same-channel, matched-topic RPM comparison by video length, and no revenue-per-watch-hour data.
- Whether Shorts actually lower long-form RPM in Education or geography-type channels is unmeasured.
- The article does not say whether any existing partner is exempt from the Shorts floor, and I did not read the Help Center text directly.

## Are there concrete small or new automated faceless channels that really made money?

### Takeaway
Very few can be checked, and none is a verified new, fully automated, English, high-RPM channel of the kind proposed. The best-documented operator earned an implied RPM of about $0.67–$1.00 from high volume, not high value. The closest small example is a single vetted Flippa listing with missing fields.

### Cited Findings
| Case | Figures | Evidence class and reliability | Fit |
|---|---|---|---|
| **Adavia Davis** network; top earner "Boring History" ([Fortune, 30 Dec 2025](https://fortune.com/2025/12/30/ai-slop-faceless-youtube-accounts-adavia-davis-user-generated-content/)) | $40–60K a month claimed; costs about $6,500; 85–89% margin; about 2M views a day; five active channels | **[Disclosed], medium.** Fortune reviewed dashboards and recent AdSense payouts, but the article does not state that every figure was independently matched. Search summaries differ on this point. FLAG: older | Poor: not small; many channels are kids Minecraft, compilations, anime edits and Bollywood clips, with a staff team |
| **Devon Canup**: Across the Globe and Nutty History ([BecomeViral](https://becomeviral.com/blog/faceless-youtube-channel-guide-2026)) | $155,947 over Nov 2025–Mar 2026: $42,408, $43,671, $19,972, $17,747, $32,149; about 25–30 videos a month; March costs under $2,000 | **[Disclosed], low to medium.** Self-reported, unverified, and he sells a coaching program | Partial: names suggest geography and history, but niche is not stated; not new |
| **Flippa listing 12980427**: faceless history and education channel ([Flippa](https://flippa.com/12980427)) | 6,100 subs; 1 year old; 42 posts; $1,308 a month claimed profit; $20,000 asking; monetized 6–12 months | **[Disclosed], medium.** "Vetted Listing", with revenue among reviewed items by Flippa or broker. No views, revenue, RPM or audience data, undated, and the price is an ask not a sale. AI use unstated | **Best match in size** |
| 2,162-sub channel, $895 from 12 videos ([Fluxnote, second-hand](https://fluxnote.io/guides/how-much-do-faceless-youtube-channels-make-guide-2026)) | $895 total; period described inconsistently | **Very low.** Original Medium post not traced | Illustrates small scale only |
| RealLifeLore ([Faceless.my via search](https://faceless.my/youtube/top-faceless-youtube-channels/)) | $30–80K a month | **[Modelled], low.** Third-party estimate | Not new; shows format ceiling only |
| Kapwing's slop channels (earlier report) | Bandar Apna Dost about $4.25M a year | **[Modelled].** Social Blade estimates, not disclosed | Now policy-exposed |

- Davis calls his biggest mistake promoting TubeGen, which brought copycats into his niche. He estimates individuals have until around 2027 to profit meaningfully from AI long-form content, and says "true longevity is going to come within brands and real influencers with real faces" — [Fortune](https://fortune.com/2025/12/30/ai-slop-faceless-youtube-accounts-adavia-davis-user-generated-content/).

### Inferences
- **[Mine] Davis's implied RPM is low:** $40–60K on about 60M monthly views is **$0.67–$1.00**. That is much lower than niche tables suggest, and in line with a low-value, mixed portfolio. His audience mix is not published, so this is a rough figure.
- **[Mine] Canup's seasonality is much steeper than AIR's:** $43,671 in December fell to $17,747 in February, a 59% drop, or from about $1,456 to $710 per video. AIR's all-niche November-to-January swing is about 34%. Channel volatility and view changes may contribute, and budgets should assume a weak Q1.
- **[Mine] The Flippa ask is 1.27x annual profit**, above the 0.92x 2026 median sale multiple in the earlier report, so it is a seller's hope and not a valuation. Its 100% margin suggests owner costs are not counted.
- **[Mine] Survivorship applies to all of these.** They are the visible winners, with no count of the failures behind them.

### Gaps
- I found no verified disclosure from a channel that started after the July 2025 policy change and is fully automated, with no human team.
- Unread lead: [a Medium post claiming $253,584 from a faceless channel](https://medium.com/@Non_Conformist/i-made-over-253-584-from-youtube-in-2-years-heres-how-60fd6dbf55af) returned HTTP 403.
- A search summary mentioned an operator ("Morris") losing $250,000 a month after channels were shut down. It is not in Fortune and I could not trace it, so it is not used.
- Social Blade pages were not used directly. Its figures reach this file only through other publishers.

## Which niches are saturated with AI clones, and how can you tell from data?

### Takeaway
No public dataset directly counts new AI clones at near-zero views by topic, so the example test in the brief cannot be answered from published data. Indirect signals point to sleep and sleep-history as the clearest clone-pressure niches, with general history crowded and geography still open. The operator can run the direct test cheaply before committing.

### Cited Findings
- Sleep & Relaxing is 89% faceless with 7,575 median views. History has the lowest breakout count (22), and TubeMind calls it "crowded at the top." Urdu Pakistan Explained has 4 young breakouts from 33 faceless channels and 3,878 median views — [TubeMind](https://tubemind.io/blog/faceless-youtube-channels).
- 404 Media described a homepage filled with similar sleep-history channels, a 2.3M-view two-hour video, and one channel streaming 24/7. FLAG: 2025 — [404 Media](https://www.404media.co/ai-generated-boring-history-videos-are-flooding-youtube-and-drowning-out-real-history/).
- Human creators including History Time and The French Whisperer reportedly saw 50–60% view drops. Self-reported, via a secondary outlet, and not checked against platform data — [dev.ua](https://dev.ua/en/news/shi-vyhaduie-istoriiu-na-youtube-zhenerovani-video-vytisniaiut-spravzhni-znannia-1757324766).
- Davis attributes copycat crowding to promoting his tool — [Fortune](https://fortune.com/2025/12/30/ai-slop-faceless-youtube-accounts-adavia-davis-user-generated-content/).
- Political "news" slop is a growing category as of 2026 — [TNW](https://thenextweb.com/news/ai-slop-news-channels-youtube-blue-state-misinformation).
- Flippa's falling multiples and its statement that easily reproducible content lowers prices are a market signal (earlier report, [Flippa](https://flippa.com/blog/youtube-channel-multiples-what-channels-are-actually-selling-for-in-2026/)).

### Inferences
- **[Mine] A weak breakout definition inflates the counts.** A channel averaging 50 views qualifies with a 100-view video. Breakouts therefore show activity, not income, and should be read together with median views.
- **[Mine] Clone-pressure reading from TubeMind's data:**

  | Signal | Niches | Reading |
  |---|---|---|
  | Very high faceless share, low median views | Sleep (89%, 7,575) | Heavy clone pressure |
  | Low breakout rate, crowded | History (10.8%), Sports (11.8%), Urdu Pakistan (12.1%) | Hard entry |
  | High breakout rate, low median views | Islamic (24.8%, 7,489) | Active but low value |
  | High breakout rate, decent median views | **Geography (25.0%, 22,252)**, Nature (21.2%, 20,149), Hindi facts (26.9%, 35,344) | Room remains |

  This is one snapshot with no trend. It cannot show whether geography is filling up.
- **[Mine] Recommended direct test (not yet run; needs a YouTube Data API key):** for each candidate topic, collect channels created in the past 12 months and uploading within the past 90 days. Then calculate (a) the share with median views under 100, (b) the share with similar title and thumbnail patterns, and (c) the median views of the top decile. Many new channels with near-zero views and a thin top decile means clone saturation. Repeat monthly to get the trend that TubeMind's snapshot lacks.

### Gaps
- No time series of faceless channel entries per niche.
- No per-niche demonetization or inauthentic-content enforcement rate.
- No published count of near-zero-view AI channels by topic.

## Audience geography, and which languages are under-served with good RPM

### Takeaway
Audience location outweighs almost everything for this operator, since Bangladesh-based creation carries no RPM penalty. English for US, UK, Canada and Australia remains the base case. German is the best-supported second language, but "under-served with good RPM" is an open hypothesis with no real data behind it.

### Cited Findings
- Advertiser CPM: US $14.67, Australia $13.30, Switzerland $12.98, India $0.74, Pakistan and Bangladesh $0.53. FLAG: June 2025, CPM not RPM — [AIR monetization](https://air.io/en/air-data-findings/youtube-monetization-statistics-2026).
- Measured Shorts RPM has Germany ($0.163) level with the UK ($0.166) and Canada ($0.165), with the US about double at $0.328 — [AIR Shorts](https://air.io/en/air-data-findings/youtube-shorts-rpm-vs-long-form-how-much-do-shorts-earn-in-2026).
- TubeMind applies 0.12 × US RPM for mostly Indian views — [TubeMind](https://tubemind.io/blog/faceless-youtube-channels). AIR's India-to-US CPM ratio is 0.05. These differ in metric and date.
- CPM by language: German $3.86, French $2.87, Polish $1.45, Spanish $0.91, Portuguese $0.91, Filipino $0.78, Vietnamese $0.63, Indonesian $0.61, Hindi $0.53, Turkish $0.52. **Very weak:** these come from one creator's channel (2017–2023 views, source article from 2022), republished by a dubbing seller. It also says Russian views are not monetizable as of January 2026 — [BeMultilingual](https://www.bemultilingual.ca/blog/most-popular-languages-on-youtube-languages-with-the-highest-cpm-and-what).
- A curated RPM ranking (24 Aug 2026), described as "not live data", puts German 2nd, Japanese 3rd, French 4th, Korean 5th, Spanish 12th, Portuguese 13th, Arabic 18th, with Hindi outside the top 20 — [vidAI](https://vidai.help/p/best-languages-to-translate-youtube-videos-reach-vs-rpm).
- Language demand from TubeMind: Hindi Nature 66,303 median views (9/23 breakouts), Hindi Facts 38,229 (33/129), Hindi Health 33,402 (13/37), Urdu Facts 20,843 (12/67), Urdu Islamic 11,137 (12/34), Hindi Space & Science 11,677 (8/26) — [TubeMind](https://tubemind.io/blog/faceless-youtube-channels).
- Kapwing's slop counts show South Korea at 8.45B views and Spain at 20.22M subs, which argues against treating those markets as free of AI clones (Oct 2025, earlier report, [Kapwing](https://www.kapwing.com/blog/ai-slop-report-the-global-rise-of-low-quality-ai-videos/)).
- Other vendor pages give conflicting language figures, such as German RPM $3.04 vs $5.50–6.50 and Portuguese RPM $0.60–$1.50 ([LenosTube](https://www.lenostube.com/en/youtube-cpm-rpm-rates/), [Videodubbing](https://videodubbing.com/blog/post/youtube-rpm-earnings-per-1000-views-by-country-2026/), seen only as search summaries).

### Inferences
- **[Mine] Language tiers:**
  - **German, then French:** best second-language bet, and the only one with a measured hint. Add as multi-language audio on the same videos, not as a separate channel.
  - **Japanese, Korean:** decent ad rank, but high cultural and voice-quality bars, and Korea already has heavy slop.
  - **Spanish, Portuguese:** large reach but low value per view. Add later for reach only.
  - **Hindi, Urdu, Bangla:** the highest views and lowest value. Hindi Facts at $24 per video at the 0.12 factor compares with about $67–134 per video for geography at $3–6 RPM on equal assumptions of a mostly high-RPM audience, which a new channel may not achieve.
- **[Mine] Set a Tier-1 share target.** Geography and science attract global viewers. US, UK, Canada and Australia share is the main thing to track in Studio, and topic choice should favour subjects that interest these viewers, such as US states, Europe and Commonwealth angles.
- **[Mine] Dub quality decides this.** AI dubs can raise reach, but AIR's small case shows retention risk, so test on the top 3 videos first.

### Gaps
- No measured long-form RPM by language or by country from any 2026 dataset I could read. AIR's country data is 2025 CPM.
- The UK is absent from the AIR country CPM extract.
- No breakout data for German, French, Japanese or Korean, so "under-served" is unproven.

## Ranked recommendation: top 3 niche and format combinations, and what would change my mind

### Takeaway
First choice is an English, data-led geography and geopolitics explainer channel at 10–14 minutes, built with code-rendered maps and charts. Second is finance and economics explainers on a separate channel, once the pipeline has been proven. Third is physics and space science explainers, using the same engine. All three are long-form first and treat Shorts as trailers. Expect modest income at first: roughly 125,000 views a month at $4 RPM for $500.

### Cited Findings
- Geography has a 25.0% breakout rate from 44/176, 22,252 median views and an 8–20 minute best length — [TubeMind](https://tubemind.io/blog/faceless-youtube-channels).
- Finance has a vendor-claimed 16.7% outlier rate ([OutlierKit](https://outlierkit.com/resources/faceless-youtube-channels/)), measured $2.01 with P75 $5.17 (n=3) and +60% Q4 lift ([AIR niche](https://air.io/en/air-data-findings/which-youtube-niche-makes-the-most-money-in-2026-ranked-by-real-rpm-and-cpm)), and sponsorship at $30–50 per 1,000 views (earlier report, [1of10](https://www.1of10.com/blog/youtube-sponsorship-rates/)).
- YouTube's July 2026 policy names AI "financial podcast hosts" and AI "doctors" presented as real experts among its problem categories (earlier report, [TechCrunch](https://techcrunch.com/2026/07/20/youtube-clarifies-policies-around-ai-slop-and-upsetting-videos/)).
- Education & Science has the highest stated monetized view share at 77% and low seasonal swing at +11% — [AIR niche](https://air.io/en/air-data-findings/which-youtube-niche-makes-the-most-money-in-2026-ranked-by-real-rpm-and-cpm); [AIR monetization](https://air.io/en/air-data-findings/youtube-monetization-statistics-2026).
- Hindi Space & Science shows modest demand at 11,677 median views. There is no English equivalent in the data — [TubeMind](https://tubemind.io/blog/faceless-youtube-channels).

### Inferences
**[Mine] Ranking and reasoning:**

| Rank | Combination | Why | Planning RPM | Main risk |
|---|---|---|---|---|
| **1** | **Geography and geopolitics data explainers.** English, 10–14 min long-form, code-rendered maps and charts, 1–5 Shorts a month as trailers, topics chosen for US, UK, Canada and Australia viewers | Best demand and breakout evidence among footage-free niches; scripts and public data are the moat; visuals are free; original analysis fits YouTube's stated safe zone | $3–6 | Global audience lowers RPM; repetitive map template; AI voice |
| **2** | **Finance and economics explainers.** "How money and companies work" case studies, 10–20 min, code charts, no advice, no AI host persona. Separate channel from #1 | Highest upside per view; sponsorship route; strongest Q4 | $2–5 (measured median to P75); higher only if proven | Thinnest measured data (n=3); accuracy burden; slower trust without a face |
| **3** | **Physics, space and "how things work" science.** 10–14 min with code simulations, same engine | Highest measured niche, highest stated ad coverage, fairly stable through Q4 | $3–6, not $10 | No breakout data; high viewer quality bar; the $10.22 figure may not transfer |

- **Order of work:** build #1 only. Reuse its engine for #2 or #3 after it passes the checkpoint below. A multi-channel start would split a fixed budget and multiply policy exposure.
- **Not recommended even though it is popular:**
  - **Sleep history:** the proven money case and the watch-hour advantage are real, but it has the strongest clone signature, Davis himself calls the window closing, and it carries accuracy disputes. Keep it only as a later side experiment.
  - **Shorts-only:** $0.07–$0.20 RPM plus the 10M floor rules it out at this scale.
  - **Hindi or Urdu first:** this path has easier views but roughly a fifth to a third of the money per video.
  - **Health and Kids:** the lowest measured RPMs, and both are named risk areas.
- **Honest income picture:** the median existing faceless channel is not a forecast for a new one. At 8 videos a month and 22,252 views per video, $3–6 RPM yields about $530–$1,070 a month, and a new channel starts far below that and needs 8,000 hours first. AIR's concentration data (bottom 50% of monetized channels earn 4% of ad revenue) applies here.
- **Fully automated is not supported by evidence as a safe claim.** Davis, the best-documented operator, has salaried staff and about two hours a day of oversight. Automated production with a human or strong-LLM fact-check gate is the defensible version.

**What would change my mind (thresholds are my judgement):**
- **Flip #1 and #2** if a credible dataset shows finance with n≥30 and a median RPM of $5+ for faceless channels, or if own test RPM on finance is at least 1.5x geography after 10 videos each.
- **Drop #1** if the direct clone test finds most new geography channels under 100 median views with a thin top decile, or if TubeMind's next snapshots show its breakout rate falling under about 15%.
- **Pivot format or topic** if, after 30 videos (the range where successful channels reportedly gain momentum, earlier report), median views stay under about 1,000 and no video reaches 10x the channel average.
- **Lower planning RPM** if own Studio RPM stays under $2 after monetization, or Tier-1 viewers stay under about 40%. Raise it if Education-style $10+ appears in own data.
- **Reconsider AI narration** if retention tests show a clear deficit, or the channel is flagged for inauthentic content. The fallback is low-cost human narrators, which goes beyond the current budget.
- **Stop pursuing AdSense-first** if YouTube's "qualified" definition turns out to exclude meaningful traffic, or if enforcement starts hitting code-rendered explainers as a class.
- **Promote sleep content** only if a dataset shows a new, post-2026 AI sleep channel sustaining income with no reused-content or inauthentic action.

### Gaps
- All RPM planning ranges are inferences from proxy categories, because no measured RPM exists for geography, psychology, true crime, history or listicles as named niches.
- Compliance of AI voice and code visuals in monetization review has not been tested on a real new channel. Only a live test can settle this.
- Free-tier capacity for this pipeline was not assessed here and belongs to adjacent research.
