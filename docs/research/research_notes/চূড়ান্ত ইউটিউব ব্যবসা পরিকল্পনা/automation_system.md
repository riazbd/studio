# Automating a YouTube Business End to End With No Hardcoded Topics (as of 7 November 2026)

Research note: well over the usual tool-call budget because the scope was wide. Official pages were read through a summarising fetch tool, so exact wording should be re-read before it is written into code. Everything marked "Inference" is my own reasoning or arithmetic, not a sourced fact.

**Four findings overturn common assumptions and the project's own notes:**
1. **Uploads from unaudited projects can be public.** The private lock was removed on 2 November 2026. The project's note that "until it passes, API uploads lock private" is out of date.
2. **`search.list` now costs 1 unit, not 100,** but it has its own bucket of 100 calls a day. `videos.insert` is the same: 1 unit, 100 calls a day.
3. **Reddit is closed to new API users** (reported: new requests ended 31 October 2026, RSS ends 13 November 2026). It should not be in the design.
4. **Free Gemini image generation does not exist on the API, and free Search grounding is limited to the 2.5 Flash family.** `gemini-2.5-flash` is due to shut down on 1 December 2026, which leaves `gemini-2.5-flash-lite`.

---

## Topic discovery from data

### Takeaway
A free outlier and gap engine is well within quota: a weekly census of 300 channels costs about 1,000 of the 70,000 units available per week. The real limit is policy. Outlier scores count as "derived metrics", which the Developer Policies bar by default and allow only through an accepted Analytics & Reporting use case. Public view counts also changed definition in August 2026, so older baselines can't be compared directly.

### Cited Findings

**Quotas (official)**
- Default allocation: 100 `search.list` calls, 100 `videos.insert` calls, and 10,000 units a day for everything else combined — [Quota and audits guide](https://developers.google.com/youtube/v3/guides/quota_and_compliance_audits); reset at midnight Pacific — [Quota costs](https://developers.google.com/youtube/v3/determine_quota_cost).
- `search.list`: "a quota cost of 1 unit in the Search Queries quota bucket", 100 calls a day, `maxResults` 0 to 50, channel-filtered searches capped at 500 videos — [search.list docs](https://developers.google.com/youtube/v3/docs/search/list).
- `videos.list`, `channels.list`, `playlistItems.list` and `commentThreads.list` cost 1 unit; `thumbnails.set` and `captions.list` cost 50 — [Quota costs](https://developers.google.com/youtube/v3/determine_quota_cost).
- New on 3 June 2026: `videos.batchGetStats` costs 1 unit in its own bucket, with 10,000 units a day by default — [Data API revision history](https://developers.google.com/youtube/v3/revision_history). It returns ID, upload time, view/like/comment counts and duration, with no authentication for public videos. The maximum IDs per call is not stated — [batchGetStats docs](https://developers.google.com/youtube/v3/docs/videos/batchGetStats).
- The bucket system began on 1 June 2026 — [Data API revision history](https://developers.google.com/youtube/v3/revision_history).
- One API client must use exactly one API project (III.D.1.c), so multiplying projects to multiply quota is not a compliant route — [Developer Policies](https://developers.google.com/youtube/terms/developer-policies).

**What the Terms allow for competitor analysis (official)**
- III.E.4.h bars using API Data "to create new or derived data or metrics" and replacing API data with independently calculated data — [Developer Policies](https://developers.google.com/youtube/terms/developer-policies).
- III.E.2 limits aggregation to channels under the same content owner, and bars combining data across different content owners and using API data to gain insight into YouTube's own business — [Developer Policies](https://developers.google.com/youtube/terms/developer-policies).
- Since May/June 2026 there is an opt-in exception. Custom scores built from "independently calculated averages, sums, or ratios of API Data" and view-growth leaderboards are allowed if they add analytical value and are distinguishable from API data — [Derived metrics policy](https://developers.google.com/youtube/terms/derived-metrics-policy).
- Section L applies to audited developers with analytics use cases who applied through the quota form from 1 June 2026 — [Developer Policies](https://developers.google.com/youtube/terms/developer-policies); [Terms revision history](https://developers.google.com/youtube/terms/revision-history). Acceptance means selecting "Section 5: Use Cases, API Integration, and Feature Implementation" then "Analytics & Reporting". Violations can bring quota reduction or termination — [Derived metrics policy](https://developers.google.com/youtube/terms/derived-metrics-policy).
- Storage: statistics fetched without user authorization may be kept 30 days at most (III.E.4.b) — [Developer Policies](https://developers.google.com/youtube/terms/developer-policies). With the use case accepted, statistics and derived metrics may be kept 36 months, while titles, descriptions, creator names and comment text stay on the 30-day rule — [Derived metrics policy](https://developers.google.com/youtube/terms/derived-metrics-policy).
- Whether purely internal scoring needs acceptance is not addressed — [Derived metrics policy](https://developers.google.com/youtube/terms/derived-metrics-policy).

**Outlier method**
- vidIQ: a video's views against the channel's average "within a similar timeframe"; a 1,000-view channel with a 10,000-view video scores 10x. Brackets are under 2x, 2-5x, 5-10x and over 10x. The window is undefined. It also filters by views per hour — [vidIQ help](https://support.vidiq.com/en/articles/9660010-outliers).
- 1of10: Outlier Score compares a video's views with the channel's median views — [Search Engine Journal](https://www.searchenginejournal.com/do-faces-help-youtube-thumbnails-heres-what-the-data-says/563944/).
- ViewStats: previous ten videos at a comparable point in time according to one comparison, last nine uploads according to another, so the window is unsettled. Both comparisons are from a competing vendor — [OutlierKit 1of10 vs ViewStats](https://outlierkit.com/resources/1of10-vs-viewstats/); [OutlierKit vidIQ vs ViewStats](https://outlierkit.com/resources/vidiq-vs-viewstats/).
- Morningfame is a keyword and growth-tip coach and does not work at the outlier layer, per a competitor's comparison — [OutlierKit vs Morningfame](https://outlierkit.com/resources/outlierkit-vs-morningfame/).
- Best published method: focal views divided by an age-matched, format-matched median of the channel's own uploads, excluding the focal video. Under 5 comparables is exploratory, 5-9 low confidence, 10-19 moderate, 20-30 high. Tiny channels produce large multipliers from small denominators, one outlier proves nothing about repeatability, and confidence rises when similar demand appears on at least three channels. The page publishes no measured outlier rates — [OverseerOS benchmark](https://www.overseeros.com/blog/youtube-outlier-benchmark-report).

**Open-source equivalents (GitHub stats read 7 November 2026)**
- [Forward-Future/outlier-tracker](https://github.com/Forward-Future/outlier-tracker) (6 stars, pushed 3 November 2026): current views divided by the median of the newest 30 same-format uploads at least 2 days old, minimum 3. It notes the Data API has no historical daily views, so each install collects its own observations. This is the clearest method to copy.
- [shkuratovdesigner/yuben-app](https://github.com/shkuratovdesigner/yuben-app) (19 stars, MIT, pushed 1 November 2026): views divided by subscribers, dropping videos under 1.5 likes per 1,000 views as likely paid traffic. Its useful rule: the LLM supplies narrative only, and every ID and number comes from deterministic code.
- [slaavass/youtube-outlier-finder](https://github.com/slaavass/youtube-outlier-finder) (6 stars): median views divided by subscribers, Shorts only. [mutube](https://pypi.org/project/mutube/) is an early CLI whose author warns of bugs.
- None of these is mature — all have 19 stars or fewer.

**Google Trends**
- The official API is still alpha and accepting tester applications. It offers a rolling 5 years, daily to yearly intervals, country and sub-region data, and consistently scaled values rather than 0-100. No quotas are published — [Google Trends API](https://developers.google.com/search/apis/trends).
- pytrends is described as dead by a third-party author; I read only the title and summary, not a maintainer statement — [DEV Community](https://dev.to/esteban_ortega/pytrends-is-dead-heres-how-to-get-google-trends-data-in-2026-1a18).

**Wikipedia demand signal**
- New 2026 global limits: 10 requests a minute for bare-IP clients, 200 a minute for bots with a compliant User-Agent, 200 to 2,000 when authenticated, "subject to experimentation and change". The page doesn't say whether pageview endpoints are covered — [Wikimedia rate limits](https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits).
- Older guidance cites 100 requests a second for pageviews, but that comes from a bug report and users report 429s below it. I saw this only in a search summary of Phabricator tickets, so the exact ticket is uncertain — [T219857](https://phabricator.wikimedia.org/T219857); [T418997](https://phabricator.wikimedia.org/T418997).

**Reddit**
- Reported timeline from Reddit's 30 September 2026 posts: new public API requests stopped 31 October 2026, RSS ends 13 November 2026, access for unregistered apps starts closing 12 January 2027, and public API closes March 2027. Replacements are Devvit (TypeScript apps inside Reddit) or commercial agreements — [PPC Land](https://ppc.land/reddit-to-halt-public-data-api-access-in-march-2027-as-14-000-apps-register/); [TechRepublic](https://www.techrepublic.com/article/news-reddit-rss-public-api-shutdown/).

**View-count definition change**
- 27 August 2026: public views count "the moment a video begins to play", including autoplay and hover. Engaged views (past the first frame or a click) remain the basis for monetization, CTR and average view duration — [Analytics revision history](https://developers.google.com/youtube/analytics/revision_history). No effective date is given — [Data API revision history](https://developers.google.com/youtube/v3/revision_history).

### Inferences
- **Quota is not the limit.** A weekly census of 300 channels costs about 1,000 units: 6 for `channels.list`, 300-600 for `playlistItems.list`, about 300 for `videos.list`, against 70,000 units a week. Four daily velocity snapshots of 2,000 videos add about 160 units a day. `search.list` allows 700 calls a week, or up to 35,000 results, but returns no statistics, so stats need a follow-up.
- **The Reddit slot is best filled by YouTube search itself, Wikipedia pageviews, and Trends if the alpha application succeeds.**
- **Gap score (my design, not a validated formula).** Cluster titles by embedding, then: `Gap = Demand x Repeatability x Freshness gap x Fit - Clone penalty`.
  - Demand: median age-normalised views per day of the top results, plus the Wikipedia pageview trend.
  - Repeatability: number of distinct channels with an outlier of at least 3x on the cluster, requiring at least 3.
  - Freshness gap: share of top results older than 24 months, or from channels with weak baselines.
  - Clone penalty: near-duplicate titles published in the last 90 days.
- **Baselines should be format-matched and age-matched, and should only compare windows after the August 2026 change.** The change could inflate long-form public counts unevenly. Velocity needs my own snapshots, because the API gives no history.
- **Use the median, not the mean:** one earlier viral video distorts a mean (OverseerOS flags this).

### Gaps
- How 1of10 and vidIQ collect their data, and whether they hold the new derived-metrics acceptance: not public.
- Nexlev's method: no reliable source found.
- Effective date of the view-count change: not stated.
- Maximum IDs per `videos.batchGetStats` call: not stated.
- Google has not published how the audit treats internal-only scoring.
- `videos.list` with `chart=mostPopular` is a likely trending signal and 50 IDs per `videos.list` call is the long-standing limit; both come from my memory of the docs and were not re-read.
- Reddit's original posts and Responsible Builder Policy could not be read (403); the timeline is from press coverage.

---

## Scripts with verified facts

### Takeaway
LLM verification cuts errors but doesn't eliminate them. The strongest design is to retrieve evidence first and write only from it, then extract atomic claims, check numbers, dates and names deterministically, and show the owner what remains. Expect about a third to a half of unchecked long scripts to contain at least one refuted claim. Free Search grounding exists only on the 2.5 Flash family, and only Flash-Lite has no announced shutdown date.

### Cited Findings

**How well verification performs**
- 1,440 research memos from four agents, 77,272 claims, each checked against official source bundles: 1.17-1.77% of claims refuted and 5.19-10.57% unverified, yet 36.94-41.11% of memos contained at least one refuted claim. Claim extraction had correct boundaries in 96% of a 500-record audit; human review confirmed 94% of 200 refuted labels. The authors stress this checks consistency within the source set, not objective truth — [arXiv 2611.04375](https://arxiv.org/html/2611.04375).
- VeriFastScore human review of 401 claims: 8.5% verification error, about 76% of those false positives (about 6.5% of all labels wrongly marked Supported). False positives came from partial matches and topical overlap, especially similar entities at different times or places. Claims were omitted in about 29% of instances, half from the final sentences, and about 10% of extracted claims were unverifiable because names or dates were missing. VeriScore needs about 60 calls for a 23-claim response — [arXiv 2505.16973](https://arxiv.org/html/2505.16973v2).
- SAFE agreed with crowdsourced humans on 72% of about 16,000 facts and won 76% of a sample of 100 disagreements, at over 20 times lower cost than humans — [arXiv 2403.18802](https://arxiv.org/abs/2403.18802v3).
- On benchmark datasets, SAFE and FIRE with GPT-4o score F1 from 0.39 to 0.77 depending on dataset and label, and the proposed PCC method gains up to 5 points on FELM-WK. Published tables show lower scores on the False label in several datasets — [arXiv 2601.02574](https://www.arxiv.org/pdf/2601.02574).
- Static benchmarks overstate performance: error rises after a model's knowledge cutoff — [VeriTaS, arXiv 2601.08611](https://arxiv.org/html/2601.08611v1).

**Deep research and citations**
- Deep research agents had the highest reference hallucination rates among the systems tested in one preprint, which also cites DRACO's best system at 65% citation quality and 68% factual accuracy — [arXiv 2604.03173](https://arxiv.org/html/2604.03173v1).
- A medical viewpoint reports about 47-50% of references with fake authors or titles for two products, and about 95% identifiable and about 70% fully correct for OpenAI's — [JMIR 2026](https://www.jmir.org/2026/1/e88195).
- A one-sentence prompt change raised citation recall by 5% and precision by 3-7% with no quality loss — [arXiv 2608.24306](https://arxiv.org/abs/2608.24306).

**Free tiers (official unless flagged)**

| Service | Confirmed | Status |
|---|---|---|
| Gemini 2.5 Flash / Flash-Lite Search grounding | Free, up to 500 RPD, shared across both | [Pricing](https://aistudio.google.com/docs/pricing) |
| Gemini 3 and newer Search grounding | Not on Free tier for most models; 5,000 free a month is the paid column; 3.8 Live models show "Supported" | [Pricing](https://aistudio.google.com/docs/pricing) |
| `gemini-2.5-flash` | Earliest shutdown 1 December 2026; routes to `gemini-3.5-flash-lite`, which has no free grounding | [Deprecations](https://aistudio.google.com/docs/deprecations) |
| `gemini-2.5-flash-lite` | No shutdown date announced | [Deprecations](https://aistudio.google.com/docs/deprecations) |
| Gemini 3.8 Flash, 3.6 Flash | Free; **5 RPM, 250K TPM, 20 RPD (third party, not on Google's docs)** | [Pricing](https://aistudio.google.com/docs/pricing); [ScriptByAI](https://www.scriptbyai.com/gemini-api-free-tier-limits/) |
| Gemini 3.5 and 3.1 Flash-Lite | Free; **10 RPM, 250K TPM, 500 RPD (third party)** | same |
| Gemini 4 Argon, 3.1 Pro Preview | No free tier | [Pricing](https://aistudio.google.com/docs/pricing) |
| Gemini Embedding, Gemma 4 | Free; limits not found | [Pricing](https://aistudio.google.com/docs/pricing) |
| Cloudflare Workers AI | 10,000 neurons a day free; DeepSeek V4, Kimi k2.6/k2.7-code and GLM 5.2/5.3 need a paid method | [Cloudflare pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/) |
| Groq (Developer plan base limits; free tier not confirmed) | `gpt-oss-120b` and `qwen3.8-27b`: 30 RPM, 1K RPD, 8K TPM, 200K TPD. Whisper: 20 RPM, 2K RPD, 28,800 audio seconds a day | [Groq limits](https://console.groq.com/docs/rate-limits) |
| OpenRouter free models | **20 RPM; 50 a day under $10 of lifetime purchases, 1,000 at or above (secondary; official numbers not visible)** | [TrueFoundry](https://www.truefoundry.com/de/blog/openrouter-rate-limits-your-free-tier-depends-on-what-youve-already-paid); [OpenRouter docs](https://openrouter.ai/docs/api/reference/limits) |

- Google publishes per-model free limits only in AI Studio, and limits apply per project, not per key — [Rate limits](https://aistudio.google.com/docs/rate-limits). A developer complaint confirms the 20 RPD figure in practice — [Google AI forum](https://discuss.ai.google.dev/t/gemini-3-8-flash-free-tier-20-rpd-is-too-limited-for-practical-evaluation/180609).
- Grounded answers return `url_citation` annotations with `url`, `title`, `start_index` and `end_index`, so each answer span maps to a source. Search-suggestion use is governed by the Terms of Service, which I did not read — [Google Search tool](https://aistudio.google.com/docs/google-search).

**Open-source retrieval limits**
- Wikipedia and related APIs: 200 requests a minute for compliant bots — [Wikimedia rate limits](https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits). A search summary of Wikimedia guidance also recommends at most 3 concurrent requests; I did not see that on the page read.

**Inference: Cloudflare cost for one script (20K input + 7K output tokens):** `gemma-4-26b` 373 neurons, `glm-4.7-flash` 365, `gpt-oss-120b` 1,114, `llama-3.3-70b` 1,967, `qwen3.8-27b` 2,855.

### Inferences
- **Expected error load.** At 1.5% refuted per claim, a 40-claim script has about a 45% chance of at least one refuted claim and a 30-claim script about 36%. That matches the memo study's roughly 40%. Those rates come from finance memos and may differ in other topics.
- **Verification pipeline, targeting the observed failures:**
  1. Build an evidence pack before writing (Wikipedia, Wikidata, government data), each passage with an ID.
  2. Write only from the pack, tagging sentences with evidence IDs.
  3. Extract claims per sentence and count them, so the 29% omission problem, concentrated at the end, is caught.
  4. Check numbers, dates, places and names by code against the cited passage. This targets the "similar entity at a different time or place" false positive.
  5. Verify with a different model family from the writer, using Search grounding only for claims not settled by the pack.
  6. Re-check any claim changed by a rewrite.
- **Which claims stop the pipeline (my judgment, informed by the failure patterns and YouTube's policy):**
  - **Hard stop:** any refuted claim that remains after one rewrite; any unsupported claim in the title, thumbnail or first 30 seconds; a central thesis that rests on one source; a number, date or attribution that fails the code check; factual claims about living people or crimes; health, legal, financial or political advice (see the persona rule in the human-step section).
  - **Rewrite or cut automatically:** unverified side details. Softening a claim is not verification, so cutting is the safer default.
  - **Show the owner, don't stop:** superlatives ("largest", "first"), contested history, and claims supported by a single source.
- **Don't use deep-research agents as an authority.** Treat their output as leads and only accept claims traced to a retrieved passage.
- **Free grounding could disappear.** Design retrieval so that Wikipedia, Wikidata and government sources carry the load, with grounding as an optional extra.

### Gaps
- No study measures LLM fact-checking on YouTube scripts; figures are transferred from finance memos and benchmark sets.
- The verified-label audit in the memo paper had unfilled placeholders, so the miss rate (false "verified") is unknown, and I can't state a catch rate for this pipeline.
- Gemini free RPD could not be verified on an official page; the owner's AI Studio rate-limit page holds the true figures.
- I found no evidence that a different model family as verifier beats same-model checking; it is a reasoned choice.
- Wikidata Query Service limits: the manual page returned 404, so they are unverified. Data Commons and government API limits were not researched.
- Groq's web-search models and limits: not on the page read.

---

## Script craft that retains viewers

### Takeaway
There is almost no causal public evidence for specific hooks, open loops or pacing rules on YouTube. The one real YouTube experiment found a trade-off: conversational language holds the start, while academic language holds the middle. A draft score should start as a lint for checkable faults and be replaced by a model fitted to the channel's own retention curves.

### Cited Findings

**Stronger evidence**
- Mirror-channel YouTube experiment on one topic, with the same material at two formality levels: conversational content reached a broader audience and had significantly better relative retention at time ratios 0.02-0.07 (p 0.011-0.033), while the academic channel was significantly better from about 0.23 to 0.7. Views were bought through Google Ads, one topic only — [arXiv 2511.16497](https://arxiv.org/pdf/2511.16497).
- 5.3 million YouTube videos: engagement metrics are stable while views are unstable and driven by external promotion, and cold-start context, topic and channel explain most engagement variance (R² = 0.77). This is observational, from 2016 — [Wu, Rizoiu & Xie, arXiv 1709.02541](https://arxiv.org/abs/1709.02541).
- TV dialogue features (emotional tone, cognitive complexity, narrative structure) from about 25,000 episodes have been used to forecast viewership — [arXiv 2506.00076](https://arxiv.org/abs/2506.00076); [Springer 2025](https://link.springer.com/article/10.1057/s41270-025-00435-1). I read only summaries, and the target is TV.

**Practitioner claims and their evidence level** (the Humble & Brag rows were seen through search summaries, not a full read)

| Claim | Evidence |
|---|---|
| First 30 seconds show the steepest drop | Practitioner observation; "Intro" retention is a Studio metric — [vidIQ](https://vidiq.com/blog/post/increase-audience-retention-youtube/). No causal study found |
| Restructured openings add 15-20 points at 30 seconds | One creator, no control — [Humble & Brag](https://humbleandbrag.com/blog/youtube-audience-retention-benchmarks) |
| Average retention about 23.7%, only 16.8% of videos past 50% | Vendor-cited "study"; authors and method unverified — [Humble & Brag](https://humbleandbrag.com/blog/youtube-audience-retention-benchmarks) |
| Interesting content at minutes 1, 3 and 6; CTR, AVD and AVP as key metrics | Alleged MrBeast handbook; two ex-producers reportedly confirm it, summaries differ on AVP, and it describes huge-budget entertainment — [Tubefilter](https://www.tubefilter.com/2024/09/17/mrbeast-internal-production-guide-leaked-key-points/amp/); [Passionfruit](https://passionfru.it/newsletter/archive/a-leaked-handbook-on-youtubes-biggest-star) |
| Open loops raise retention | **No YouTube-specific evidence found** |

- `audienceWatchRatio`, `relativeRetentionPerformance`, `startedWatching` and `stoppedWatching` are available by elapsed-time ratio for a single video — [Channel reports](https://developers.google.com/youtube/analytics/channel_reports). `relativeRetentionPerformance` compares with similar-length videos, with 0.5 as the midpoint — [Metrics](https://developers.google.com/youtube/analytics/metrics); [arXiv 2511.16497](https://arxiv.org/pdf/2511.16497).

### Inferences
- **Stage 1, lint (checkable, not predictive).** Check that the opening delivers the title's promise within about 15 seconds, no greeting or channel talk, no unsupported claim, one fact per sentence, spoken-language readability, no repeated sentence patterns from earlier videos, and a stated reason to continue at each section change. These are practitioner rules and must be labelled as such.
- **Tone is a variable, not a rule.** The formality experiment suggests testing a conversational open with a denser middle.
- **Stage 2, own-data model.** Word timings already exist in this project, so each retention dip can be mapped to a specific sentence. Each video yields many labelled segments, far more data than one per video. Fit features such as sentence type, information density and pace to `relativeRetentionPerformance`, and replace lint weights with fitted ones after about 30 videos.
- **An LLM "engagement score" must not gate videos until it is shown to predict retention here.** Validate by rank correlation against real curves first.

### Gaps
- No peer-reviewed test of hooks, open loops or pacing on YouTube was found.
- No evidence was found that LLM ratings of scripts predict retention.
- Benchmarks by niche from reliable sources: not found. I did not read the full text of the TV studies.

---

## Thumbnails and titles

### Takeaway
YouTube's native test covers titles and thumbnails and picks a winner by watch time, but I found no API for it, and it runs only on desktop Studio. Public CTR benchmarks are unreliable. The only free generators I can confirm are Cloudflare's FLUX models, so text should be drawn by code. Randomised evidence on titles comes from news headlines, not YouTube.

### Cited Findings

**Native test (official)**
- Desktop Studio only, advanced features required, up to 3 titles and/or thumbnails. Not available for Shorts, scheduled lives, Premieres until converted, made-for-kids, mature or private videos. Results: Winner, Performed Same or Inconclusive, decided by watch time, not CTR. Usually a few days, up to two weeks. The winner is applied automatically; with no clear winner the first option stays — [YouTube Help](https://support.google.com/youtube/answer/13861714).
- The help page mentions no API, and the 2026 Data API history lists no such method (only the first 100,000 characters of the history were read, which covers all 2026 entries) — [YouTube Help](https://support.google.com/youtube/answer/13861714); [Data API revision history](https://developers.google.com/youtube/v3/revision_history).
- Third-party tools swap thumbnails with `thumbnails.set`, which is a workaround and not the native test — [Vidanalyze](https://vidanalyze.com/news/youtube-ab-testing-for-titles-thumbnails-2026-guide).
- `thumbnails.set` now accepts up to 50MB (14 September 2026) and Shorts thumbnails after processing (3 November 2026) — [Data API revision history](https://developers.google.com/youtube/v3/revision_history).

**CTR benchmarks**
- No authoritative 2026 study was found. Blogs conflict (seen through search summaries, so the page-to-figure mapping is approximate): under-1,000-subscriber channels are put at anywhere from 1-3% to 8-20%, and established channels at 1.5-8%. The widely repeated "half of channels are between 2% and 10%" is attributed to YouTube but I could not verify it — [ytgrowth](https://ytgrowth.io/blog/youtube-ctr); [Focus Digital](https://focus-digital.co/average-youtube-ctr-organic-paid-benchmarks-2026/); [TubeAnalytics](https://www.tubeanalytics.net/es/blog/good-ctr-small-channels-2026).

**What strong packaging looks like**
- Randomised: 22,743 Upworthy headline A/B tests found each extra negative word raised CTR by about 2.3% for an average-length headline, positive words lowered it, and sadness helped. This is a Registered Report on news, not YouTube — [Nature Human Behaviour](https://www.nature.com/articles/s41562-023-01538-4).
- 300,000+ viral 2025 videos (1of10): faces performed about the same as no faces overall, modest lift above an unnamed subscriber threshold, finance better and business worse, multiple faces best. Reported secondhand, successful videos only — [Search Engine Journal](https://www.searchenginejournal.com/do-faces-help-youtube-thumbnails-heres-what-the-data-says/563944/).
- vidIQ coded 500 breakout videos: 69% used a face, 56% high contrast, 72% used overlay text with a median of five words, 28% no text, 5% exaggerated expression. No control group, one month — [vidIQ Research](https://vidiq.com/research/youtube-thumbnail-study/).

**Models**
- No Gemini image model is free on the API (Nano Banana 2.1, 3.1 Flash Image, 3 Pro Image and 2.5 Flash Image all "Not available") — [Pricing](https://aistudio.google.com/docs/pricing).
- Cloudflare prices: `flux-1-schnell` 4.80 per 512 tile plus 9.60 per step; `flux-2-klein-4b` 26.05 per output tile; `flux-2-klein-9b` 1,363.64 for the first MP; `flux-2-dev` 37.50 per output tile per step; `lucid-origin` 636 per tile plus 12 per step — [Cloudflare pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/).
- General comparisons name Ideogram and Nano Banana Pro for text and FLUX.2 for open-weight photorealism, but none tested thumbnails, and accuracy figures trace partly to vendors — [Dupple](https://dupple.com/learn/best-ai-image-generators); [Atlas Cloud](https://www.atlascloud.ai/blog/best-ai-image-generation-models-2026).

### Inferences
- **Free image capacity (assuming a 1280x720 image is 6 tiles).** `flux-2-klein-4b` costs about 156 neurons, which matches the 150 recorded in this project's earlier spec for a 6-tile image. That is 57 images a day at a 9,000-neuron safety cap, or about 400 a week. `flux-1-schnell` (4 steps) costs about 67 neurons, or 133 a day. `klein-9b` allows about 6 a day and is too expensive for candidates, and `flux-2-dev` at 20 steps costs about 4,500 per image.
- **Draw text and layout by code,** not with the model. This gives exact spelling and repeatable branding, and avoids the unverified free text models.
- **Automatic pipeline:** generate 8-12 candidates, compare with the outliers in the cluster, reject on legibility at 168x94 pixels by code and vision model, and shortlist 3. A vision model's pick is a filter, not a CTR prediction.
- **Three ways to test.**
  - Native test: the only randomised option, and it measures watch time, but it needs one Studio action per video.
  - API switchback: alternate thumbnails in blocks with `thumbnails.set` (50 units) and read CTR from reach reports. It is fully automatic but confounded by time and video age, and I would treat it as weak evidence.
  - Studio browser automation: I would not build this; it adds fragility and account risk for one click's saving.
- **Recommendation:** run the native test on each eligible public video through a 30-second owner click tied to the approval, and use the switchback only if the owner declines that step.
- **Titles:** test emotional and specific wording, without letting negativity become misleading, because the promise is checked by the fact gate. News results may not transfer.

### Gaps
- No public API for the native test was confirmed; absence from docs is not proof it will never exist.
- Whether creators can see per-variant impressions or CTR: a creator complaint only, unconfirmed.
- Impression minimums: YouTube publishes none, and third-party numbers (1,000+ per variant) are unverified.
- No head-to-head test of models for thumbnails, and no CTR-predictor model with public validation, was found.
- Ideogram's and others' free limits were not verified.

---

## The feedback loop

### Takeaway
All needed signals exist for the owner's own channel under an OAuth read-only scope, including CTR per video and traffic source through the Reporting API, plus per-video retention through the Analytics API. Competitor CTR and retention are not available. Reporting jobs backfill only 30 days, so they should be created now, before more of the channel's data ages out. With about 3 videos a week, topic-level conclusions take months, so the first signals to trust are within-video retention, not view counts.

### Cited Findings
- Retention report: requires a single `video` ID per request, `elapsedVideoTimeRatio` dimension, metrics `audienceWatchRatio`, `relativeRetentionPerformance`, `startedWatching`, `stoppedWatching`, `totalSegmentImpressions`. Filters are `audienceType`, `subscribedStatus`, `youtubeProduct` — [Channel reports](https://developers.google.com/youtube/analytics/channel_reports).
- Traffic source report: `insightTrafficSourceType` with optional `video` filter; `engagedViews`, `views`, `estimatedMinutesWatched`. Requests error if videos × days exceeds 50,000 — [Channel reports](https://developers.google.com/youtube/analytics/channel_reports).
- Impressions and CTR: added to the Reporting API on 15 January 2026 as `channel_reach_basic_a1` (date, channel, video) and `channel_reach_combined_a1` (also traffic source, detail, OS, device), with `video_thumbnail_impressions` and `video_thumbnail_impressions_ctr` — [Analytics revision history](https://developers.google.com/youtube/analytics/revision_history); [Reporting channel reports](https://developers.google.com/youtube/reporting/v1/reports/channel_reports). The Targeted Queries metrics page did not list these metrics — [Metrics](https://developers.google.com/youtube/analytics/metrics).
- Reporting jobs: reports stay downloadable for 60 days, historical ones 30; a new job backfills 30 days and retrieval can begin within 48 hours — [Reporting API](https://developers.google.com/youtube/reporting/v1/reports).
- Scope: `yt-analytics.readonly` for non-monetary data — [Channel reports](https://developers.google.com/youtube/analytics/channel_reports). Revenue metrics need `yt-analytics-monetary.readonly` and YPP; non-monetized channels get HTTP 403 — [Analytics revision history](https://developers.google.com/youtube/analytics/revision_history).
- Freshness: processing delay of 48-72 hours, with `videos.list` recommended for real-time statistics — [Analytics revision history](https://developers.google.com/youtube/analytics/revision_history).
- Definition: engaged views underlie monetization, CTR and average view duration — [Analytics revision history](https://developers.google.com/youtube/analytics/revision_history).
- Own-channel data can be stored beyond 30 days if authorization is reconfirmed every 30 days (III.E.4.b) — [Developer Policies](https://developers.google.com/youtube/terms/developer-policies).
- "Public data discovers the anomaly. Private analytics diagnoses your own result." — [OverseerOS](https://www.overseeros.com/blog/youtube-outlier-benchmark-report).
- Engagement is stable and views are not, per 5.3 million videos — [arXiv 1709.02541](https://arxiv.org/abs/1709.02541).

### Inferences
**How much data before a signal is trustworthy (my arithmetic: 80% power, 5% significance)**

| Question | Needed | At 3 videos a week |
|---|---|---|
| CTR 5% vs 7% | about 1,900 impressions per variant | one video, once it has reach |
| CTR 5% vs 6% | about 7,500 per variant | one video with reach |
| CTR 5% vs 5.5% | about 30,000 per variant | larger channels only |
| Format A vs B, large effect (1 SD between videos) | 16 videos per arm | about 11 weeks |
| Format A vs B, medium effect (0.5 SD) | 63 videos per arm | about 42 weeks |
| Baseline for own channel's outliers | at least 10 comparable videos, 20 for high confidence (OverseerOS) | 4-7 weeks |

**Trust order, highest first:**
1. Within-video retention dips, mapped to sentences.
2. `relativeRetentionPerformance` by section.
3. CTR per video by traffic source at 7 and 28 days, only above an impression floor.
4. Topic and format comparisons by median, once sample sizes are met.
5. Views, last, because they are noisy and now include autoplay starts.

**How to feed it back:**
- **Topic score:** the channel's actual results adjust cluster priors. Use a bandit (Thompson sampling) so most slots go to high-score clusters, with about 20% kept for exploration.
- **Scripts:** the sentence-level dip model replaces lint weights.
- **Packaging:** winners and losers update the prompt library.
- **Guardrail:** optimise on watch time and engaged views, not CTR alone, because the native test does too and clickbait hurts retention (the latter is reasoning, not a sourced finding).

### Gaps
- Analytics API quota was not on the page portion read.
- Between-video variance for a new channel is unknown, so the SD-based row is a planning figure.
- Whether low-traffic videos have suppressed retention data: not confirmed.
- No published evidence on how many videos a new channel needs before signals stabilise.

---

## Comparable automated systems and honest case studies

### Takeaway
Open-source projects automate production, not the business: they start from a user-supplied topic and I saw no analytics feedback loop in what I read. I found no first-hand report of real revenue from any of them. The best-verified earnings case relies on a private pipeline, while YouTube's January 2026 removals and the inauthentic-content policy are the clearest documented failure mode.

### Cited Findings

**Projects (GitHub API, 7 November 2026)**

| Repo | Stars | Last push | Note |
|---|---|---|---|
| [harry0703/MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) | 140,250 | 6 Nov 2026 | "Generate HD short videos from a topic or keyword"; one-click upload to TikTok, Instagram and Shorts is listed |
| [FujiwaraChoki/MoneyPrinterV2](https://github.com/FujiwaraChoki/MoneyPrinterV2) | 32,337 | 15 Sep 2026 | "Automate the process of making money online" |
| [RayVentura/ShortGPT](https://github.com/RayVentura/ShortGPT) | 8,118 | 10 Feb 2025 | "Experimental"; no push for 21 months |
| [SaarD00/AI-Youtube-Shorts-Generator](https://github.com/SaarD00/AI-Youtube-Shorts-Generator) | 270 | 13 Oct 2026 | "Trending topics" into Shorts with Gemini and Edge-TTS |

- A 2026 review calls MoneyPrinterTurbo a real, maintained orchestrator but "not an automatic money button". LLM, voice, stock-footage, compute and account-risk costs remain, and swapping a keyword in a fixed template is a business risk because YouTube judges the whole channel — [Wavect review](https://wavect.io/zh/blog/moneyprinterturbo-review-2026/). Its README admits default music taken from YouTube videos — [README](https://github.com/harry0703/MoneyPrinterTurbo).

**Earnings cases (all weak unless noted)**
- Adavia Davis: $40,000-$60,000 a month from sleep and history channels, on a proprietary pipeline built with a partner; said to be verified by Fortune against AdSense records. I read this only through secondary pages, not Fortune itself — [Jobs After AI](https://www.jobsafterai.com/ai-youtube-channels-real-earnings-failure-rates/); [AI Video Bootcamp](https://aivideobootcamp.com/blog/how-to-make-money-faceless-youtube-ai/).
- Rahul Gaur: $1,400 on tools, a week of daily uploads, three subscribers. Not independently verified — [Jobs After AI](https://www.jobsafterai.com/ai-youtube-channels-real-earnings-failure-rates/).
- A 588,000-subscriber Bible story channel reportedly lost about $30,000 a month in early 2026 for "inauthentic and mass-produced content". Unnamed and unsourced — [Jobs After AI](https://www.jobsafterai.com/ai-youtube-channels-real-earnings-failure-rates/).

**Failure at platform level**
- Kapwing reported YouTube removed 16 of its top 100 AI slop channels by January 2026, 11 deleted and 5 emptied; about 35 million subscribers, 4.7 billion lifetime views and about $9.8 million in estimated annual revenue. YouTube attributed terminations to spam policies, and not every listed channel was penalised — [Kapwing](https://www.kapwing.com/blog/ai-slop-report-the-global-rise-of-low-quality-ai-videos/); [Net Influencer](https://www.netinfluencer.com/youtube-removes-major-ai-slop-channels-with-combined-9-8m-in-estimated-annual-revenue/); [Digital Camera World](https://www.digitalcameraworld.com/tech/artificial-intelligence/youtube-gets-tough-on-ai-slop-ruining-the-party-for-million-dollar-brain-rot-video-channels).

### Inferences
- **Star counts measure interest in the idea, not results.** The gap between 140,000 stars and no credible earnings report is itself a signal.
- **These repos cover the cheap part.** The value in this design lies in topic selection, verification, packaging and feedback, none of which they appear to provide.
- **The design must avoid looking templated.** Format choice needs to vary by topic and evidence, not just keyword swaps.

### Gaps
- I found no first-person, fully disclosed revenue report for a fully automated channel.
- A search summary said income claims mostly come from people selling courses or tools, but I could not tie that line to one page. Most pages I saw were indeed vendor sites, which fits.
- Some snippet-level figures (a $312 batch, a $12.20 experiment, a three-channel $15,000 test, "Boring History" at $170,000) could not be tied reliably to a read page, or came from vendors, so they are excluded from findings.
- The Hollywood Reporter piece on faceless creators was behind a redirect I could not read: [link](https://www.hollywoodreporter.com/business/digital/faceless-creators-youtube-ai-damage-1236617586/).
- I did not audit the repos' code; "no feedback loop" rests on descriptions and README searches.
- GitHub issues for actual channel outcomes were not reviewed.

---

## Which steps need a human, and where the approval goes

### Takeaway
Evidence supports one human gate at the end, after the private upload and before public release. By then taste, residual factual risk and policy risk can all be judged at once, and YouTube's own pre-publication checks have had time to run. Topic choice, research, writing and first-pass QA don't need a person.

### Cited Findings
- YouTube evaluates monetization on the channel as a whole. Reviewers may focus on main theme, most-viewed and newest videos, largest watch-time share, metadata and the About section — [Monetization policies](https://support.google.com/youtube/answer/1311392).
- Not monetizable: content "mass-produced, generic, repetitive, or manipulative"; "image slideshows, templated storylines, or scrolling text with minimal or no narrative"; AI content "made with generic or unoriginal templates giving the impression of mass production". Using AI to edit scripts is given as allowed use. AI personas presenting as experts on health, legal, finance or politics cannot monetize — [Monetization policies](https://support.google.com/youtube/answer/1311392).
- Videos undergoing checks, including private videos, may get an additional review possibly by a human; some decisions take up to 24 hours — [Monetization policies](https://support.google.com/youtube/answer/1311392).
- Automated verifiers leave about 6.5% false "Supported" labels in one audit, and about 6% of "refuted" labels were not confirmed by humans in another — [arXiv 2505.16973](https://arxiv.org/html/2505.16973v2); [arXiv 2611.04375](https://arxiv.org/html/2611.04375).
- The private lock was removed on 2 November 2026; if no status is given, uploads default to public — [Data API revision history](https://developers.google.com/youtube/v3/revision_history). The pipeline must therefore always set `private` explicitly.
- Project rule: "The owner's ear and eye decide taste, not machine scores"; a failed check holds a video back ([studio/docs/ARCHITECTURE.md](C:\projects\idea\studio\docs\ARCHITECTURE.md) rule 5).

### Inferences
| Step | Human? | Why |
|---|---|---|
| Topic discovery, scoring | No | Data decides; owner sees the reason on the approval card |
| Research, writing | No | Done by the pipeline with sources |
| Fact checks | No, except residual items | Machine error rates mean the owner sees only the flagged list |
| Thumbnails, titles | Shortlist by machine | Owner's eye sees 3 at approval |
| **Final approval** | **Yes, one gate** | Taste, residual facts, policy feel |
| Native A/B test start | One click, optional | No API found |
| API audit update, OAuth re-consent | Rare, owner only | Google requires it |

- **Approval card:** topic score and why, watchable video, flagged claims with source links, 3 packaging options, and policy check. Target under 5 minutes.
- **One-tap actions:** Approve, Reject with a reason, or Reject and rewrite. Reasons feed a taste model, so rejections teach the system.
- **Do not approve at the topic stage.** That recreates hand-picking, which the owner rejected, and it can't judge the final video. The cost is that a rejected video wastes free compute, which is cheap.
- **Later relaxation:** only after sustained zero corrections, say 30 videos, might low-risk videos auto-publish. The evidence above is not strong enough to set this threshold firmly.

### Gaps
- No controlled evidence compares human gates at different stages in automated channels; this is reasoned from error rates and policy.
- YouTube does not publish how much human input satisfies the inauthentic-content policy.
- Whether `status.containsSyntheticMedia` is required for each format was not re-read (from memory of the docs). Check it during build.

---

## Upload automation and the audit

### Takeaway
Since 2 November 2026 no audit is needed to publish through the API, and 100 uploads a day exceeds any need. The audit now matters for extra quota and for the derived-metrics permission and longer storage. Timing is unpublished, and reports range up to months.

### Cited Findings
- 2 November 2026: videos from unverified API projects "are no longer restricted to private viewing mode", reversing the July 2020 rule — [Data API revision history](https://developers.google.com/youtube/v3/revision_history); confirmed on [videos.insert](https://developers.google.com/youtube/v3/docs/videos/insert).
- `videos.insert`: 1 unit in the Video Uploads bucket, 100 calls a day. The `uploadLimitExceeded` error still exists for a per-user cap whose size isn't stated — [videos.insert](https://developers.google.com/youtube/v3/docs/videos/insert). Before June 2026, an upload cost about 1,600 units and then about 100 (4 December 2025) — [Data API revision history](https://developers.google.com/youtube/v3/revision_history).
- Audit: required for more than the default quota; a form starts it, then a team member responds "as soon as possible". No timeline, and failed audits can be appealed. An audit passed in the last 12 months allows a further extension request without a new audit — [Quota and audits guide](https://developers.google.com/youtube/v3/guides/quota_and_compliance_audits). If the approved use case changes, it must be resubmitted (III.D.3) — [Developer Policies](https://developers.google.com/youtube/terms/developer-policies).
- Reported waits: one team reports over four weeks of silence after remediation — [Google forum](https://discuss.google.dev/t/youtube-api-compliance-review-silent-for-4-weeks-after-remediation-4-unanswered-follow-ups-pii-removed-by-staff/388185); a third-party guide reports long, variable waits, lower-than-requested grants and months without reply — [AdaptlyPost](https://adaptlypost.com/blog/youtube-api-quota-extension).

### Inferences
- **The audit update for project 161307747454 is still worth sending, but for a new reason.** It should describe the current system and select "Analytics & Reporting" so outlier scoring and longer stat storage are clearly permitted.
- **Without passing,** the system still runs: public uploads, default quotas, and own-channel analytics. Competitor statistics must be purged or refreshed within 30 days and titles likewise. The one risk (stated once): running competitor scores before acceptance could, under the policy's language, bring quota reduction or API termination, and internal-only use isn't addressed. Separating the scoring job from the upload path limits how much breaks if that happens, though both use the same project.
- **Check the upload path on the real channel.** The "not restricted" change is five days old. Test one private-to-public cycle.

### Gaps
- Whether the 2 November change has reached every project immediately: not confirmed in practice.
- The per-channel upload cap behind `uploadLimitExceeded`: not stated.
- No official statistics on audit duration.

---

## Recommended system design

### Takeaway
Run a 10-step weekly loop on free services. Quotas allow about 7 long videos a week, limited by narration and the Gemini writer, but plan for **3 long-form videos a week for the first 12 weeks** so learning and quality set the pace rather than volume. The owner's only recurring job is one approval per video (plus one optional click to start the native test).

### Cited Findings
Limits are as cited in the sections above. Two further inputs:
- Gemini 3.8 Flash TTS: a third-party table reports 3 RPM and 10K input TPM on the free tier; developers report 100 RPD on Tier 1; an earlier TTS model was reported at 10 RPD free. **The free daily limit is unverified** — [Google AI forum on 100 RPD](https://discuss.ai.google.dev/t/gemini-3-8-flash-tts-api-enforces-100-rpd-despite-ai-studio-showing-10k-rpd/187223); [Google AI forum on free TTS limits](https://discuss.ai.google.dev/t/gemini-lies-about-free-tier-quota-limits-sudden-resource-exhausted-blockers-on-tts-models/177531). `gemini-3.1-flash-tts-preview` and `gemini-2.5-flash-preview-tts` shut down 17 November 2026 — [Deprecations](https://aistudio.google.com/docs/deprecations).
- YouTube staff are reported to say posting frequency has "virtually no relationship" to views (from this project's earlier growth note, citing [PPC Land](https://ppc.land/subscribers-skip-90-of-uploads-in-their-feed-youtube-director-says/); not re-read here).

### Inferences

**Pipeline (all per-week capacities are my arithmetic from the limits above)**

| # | Step | Free service | Limit | Need per video or run | Weekly capacity |
|---|---|---|---|---|---|
| 1 | **Census:** track channels, compute age- and format-matched median outliers, velocity snapshots | YouTube Data API (`playlistItems`, `videos.list`, `batchGetStats`) on the VPS, low priority | 10,000 units/day; batchGetStats separately 10,000 | about 1,000 units per week for 300 channels | Over 300 channels; quota well clear |
| 2 | **Expansion:** find new channels and clusters from search and related terms | `search.list` | 100 calls/day | 100-200 calls | 700 calls, up to 35,000 results |
| 3 | **Demand:** Wikipedia pageview trends, Trends if admitted | Wikimedia API (compliant UA, 3 concurrent or fewer); Trends alpha (apply) | 200 req/min (coverage of pageviews unconfirmed) | a few thousand | Ample |
| 4 | **Gap score:** cluster titles, score, apply topic policy filter, pick the next slots with the bandit | Gemini Embedding or `glm-4.7-flash`; code | Embedding limit unverified | Cheap | Ample; **no person involved** |
| 5 | **Evidence pack:** Wikipedia, Wikidata and government sources first; grounded search for gaps | Wikimedia; `gemini-2.5-flash-lite` grounding | 500 grounded RPD (shared) | about 15 grounded queries | about 230 videos (3,500 queries) |
| 6 | **Script:** outline, draft from evidence, critique and rewrite, hook and title variants, lint | Gemini 3.8 Flash, 3.6 Flash; fallback Cloudflare `gemma-4-26b` or `gpt-oss-120b` | 20 RPD each (third party) | about 10 calls | 14 videos on 3.8 alone, 28 if the 3.6 limit is separate |
| 7 | **Verify:** extract per sentence, check numbers and names by code, cross-check with another model | 3.5 Flash-Lite (extraction); Groq `gpt-oss-120b` or Cloudflare (verification) | 500 RPD (third party); Groq 200K TPD, 8K TPM | about 30 Flash-Lite and 12 Groq calls at about 2K tokens | about 58 videos, limited by Groq |
| 8 | **Voice and render:** narration, word timing, picture, mastering | `gemini-3.8-flash-tts`; Groq Whisper (28,800 s/day) for timing if needed; Kaggle GPU (30 h/week per project notes), PC for heavy render; Modal only for what is already there | TTS RPD unverified, reportedly 3 RPM | 6-10 TTS calls per 10 minutes | **about 7 videos if the limit is 10 RPD. This is the likely bottleneck; measure it.** |
| 9 | **Packaging:** 8-12 images, text drawn by code, legibility filter, shortlist 3 | Cloudflare `flux-2-klein-4b`; vision check with 3.5 Flash-Lite | 57 images/day at the 9,000-neuron cap | 12 images | 33 videos if images are used only here |
| 10 | **Gate and feedback:** upload private, wait for checks, approval card, publish, start test, read analytics | `videos.insert`, `thumbnails.set`, `videos.update`; Analytics + Reporting APIs; dashboard and Telegram | 100 uploads/day; 50 units per thumbnail | 1 upload, 1-3 thumbnails; 1 retention query per video | Far above production |

**Order of operations for the build**
1. **This week:** create `channel_reach_basic_a1` and `channel_reach_combined_a1` reporting jobs, since the backfill is only 30 days. Read the actual limits from AI Studio's rate-limit page and record them. Stop relying on the private-lock note. Migrate off the TTS models shutting down 17 November if any are in use.
2. Send the audit update with "Analytics & Reporting" selected; an owner action. Apply for the Trends alpha at the same time.
3. Build the census with an automatic purge: anything from competitors is refreshed or deleted within 30 days, and competitor statistics stay out of any public page.
4. Build gap scoring, with explanations stored per topic. Remove every hardcoded topic list from the code path. A test should fail if a production has no scoring record.
5. Build evidence-first writing and the verifier. Use the hard-stop list.
6. Build the approval card on the existing `ready` state and dashboard.
7. Start publishing at 3 videos a week. Add the retention dip mapper after video 5, and the bandit and fitted script model after about 30 videos.

**Failure handling**
- Quota out: wait, and don't fail the video (matches existing architecture).
- Verifier conflict or hard stop: rewrite once, then drop the topic and take the next one, rather than asking a person.
- Grounding removed: continue on open sources, and any claim needing fresh web data becomes a hard stop.
- Competitor API access lost: the system falls back to own analytics plus Wikipedia demand.

**How to know it works (first 12 weeks)**
- Zero factual corrections after publication.
- Owner approval rate rising, with rejection reasons shifting away from taste faults.
- Median `relativeRetentionPerformance` at or above 0.5.
- Topic scores correlating with early engaged views (rank correlation, reviewed at 30 videos).
- If topic scores don't correlate, the score is not working and should be rebuilt before raising output.

### Gaps
- None of these capacities has been measured end to end on this account; step 8 is the least certain.
- Render time per video isn't estimated here because the final format isn't decided.
- Niche and format are outside this note; the design assumes long-form explainers and the per-video call counts are estimates.
- Whether free-tier prompts may be used for Google's product improvement, and any implications for this content, was not reviewed.
