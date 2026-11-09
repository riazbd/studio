# Keyword Research and Video Metadata / Setup for a Faceless Economics Explainer Channel (2025-2026)

Research date: 2026-11-09. Primary sources: YouTube Help Center, YouTube Data API v3 reference, Google Search Central. Secondary: trade press and vendor blogs (bias flagged). One live test of the autocomplete endpoint was run during this session (result below).

## 1. Keyword research: free methods that work in 2026, how much search matters, measuring demand without paid tools

### Takeaway
The YouTube autocomplete endpoint works today without a key and returns ranked real-query suggestions (no volumes); pair it with Google Trends for direction and YouTube Studio's content-gap / outlier tools for competition. Educational channels lean on Search more than entertainment channels, but no rigorous study puts a number on it, and Home/Suggested dominate as channels grow.

### Cited Findings
- **Autocomplete endpoint (verified live 2026-11-09 in this session):** `https://suggestqueries.google.com/complete/search?client=firefox&ds=yt&hl=en&gl=us&q=why%20is%20inflation` returned JSON `["why is inflation",["why is inflation so high","why is inflation good","why is inflation a thing","why is inflation bad","why is inflation not going down",...]]`. Using `client=youtube` returns JSONP (`window.google.ac.h(...)`) with up to 14 suggestions, including ones like "why is inflation so high in turkey" and "why did inflation rise in 2022". Suggestions with subtype `[512]` vs `[22,30]` differ (the meaning is undocumented). — live test in this session (no external URL)
- The endpoint is undocumented but open to the public; vidIQ/TubeBuddy-style tools reportedly use it. — [wildandfreetools.com](https://wildandfreetools.com/blog/free-vidiq-alternative-no-extension-no-login/) (vendor blog)
- Request format: GET with `client=firefox`, `q`, optional `hl` (language) and `gl` (country); the second array element holds the suggestions. It gives no search volume, so pair it with Google Trends for direction. — [dev.to](https://dev.to/scrapemint/google-autocomplete-is-a-free-keyword-research-api-5f7j)
- Paid Apify actors wrap the same endpoint with A–Z and question-word expansion (seed + "a", "b"…, "why/how/what" prefixes). This is the standard free technique and can be reproduced in code. — [Apify steadydata](https://apify.com/steadydata/youtube-autocomplete); [Apify solidcode](https://apify.com/solidcode/youtube-keyword-scraper)
- **YouTube Studio Research/Inspiration tools (the history is confusing):** the original "Research" tab (search topics, "content gaps") was renamed and redesigned as "Inspiration" around mid-2024 to 2025. Content gaps were kept ("video ideas and topics that currently need more quality results on the platform"). — [Social Media Today](https://www.socialmediatoday.com/news/youtube-previews-coming-ai-elements-inspiration-tab/734347/); [Search Engine Journal](https://www.searchenginejournal.com/youtube-announces-4-new-studio-features-for-creators/506956/)
- **2026:** a new "Research" tab showing videos with an "outlier multiplier" (videos doing unusually well relative to their channel) is in testing. A YouTube spokesperson said it is an experiment with "a small number of users". — [Tubefilter, Aug 2026](https://www.tubefilter.com/2026/08/05/youtube-research-tab-outlier-multipliers-viewer-comparison-data/)
- One September 2026 blog claims the Inspiration tab has been retired. This is a single unconfirmed source. — [outlierkit.com](https://outlierkit.com/resources/youtube-research-tab-outliers-2026/) (vendor of an outlier tool; biased)
- **Search share for educational channels (weak evidence):** blog estimates range from 15–40% of views from Search for tutorial/educational channels (vs 5–15% for entertainment) to 30–50%. One source warns that no single correct split exists and that unsourced exact targets are guesses. — [ytgrowth.io](https://ytgrowth.io/blog/youtube-traffic-sources); [fluxnote.io](https://fluxnote.io/guides/youtube-traffic-sources-analytics-2026); [tubecore](https://tubecore.xpanddigital.io/blog/youtube-traffic-sources-explained)
- For larger channels, most views come from Home and Suggested. — [socialvideoplaza](https://www.socialvideoplaza.com/en/articles/youtube-analytics-meaning-by-consultant) (opinion)

### Inferences
- A free, automatable demand pipeline: (1) expand seeds through the autocomplete endpoint (A–Z and why/how/what prefixes, per `gl` country); (2) a query's presence and rank in suggestions is a proxy for demand, and a long-tail suggestion appearing at all means people type it; (3) check direction in Google Trends; (4) for competition, run the query through YouTube Data API `search.list` (100 quota units per call) and look at the top results' age, view counts and channel sizes. "Beatable" means the top results are old, from small channels, or have low views relative to the channel's subscriber count (the outlier idea). (5) In Studio, use content gaps and the outlier/Research view by hand where available, since none of these Studio tools has an API.
- For an economics explainer, search mainly brings early, evergreen traffic to a new channel. Browse/Suggested decide scale, so titles and thumbnails should serve click-through first and keywords second.

### Gaps
- Google Trends' "YouTube Search" property filter was not re-verified in this session. A Trends request without a key (pytrends-style) is unofficial and rate-limited. The official Google Trends API (alpha, 2025) access status was not checked.
- I found no YouTube primary source giving traffic-source shares for explainer channels.
- The "People also search for" panel on YouTube was not checked. I found no reliable current documentation on it.
- No search volumes are available for free. Autocomplete gives rank only.

## 2. Description, hashtags, tags, category, language, synthetic-content disclosure, made-for-kids, license, comments, location

### Takeaway
YouTube's own wording, current as of 2026: "tags play a minimal role in your video's discovery"; title, thumbnail and description matter more. Hashtags: up to 3 show above the title, and all are ignored if there are more than 60. The AI-disclosure field (`containsSyntheticMedia`) is now settable through the API. A faceless explainer with AI voice and non-realistic animation generally does not need it, except for realistic generated footage of real places or events, or putting words in a real person's mouth.

### Cited Findings
- **Tags:** "Your video's title, thumbnail, and description are more important pieces of metadata for your video's discovery." "Tags can be useful if the content of your video is commonly misspelled. Otherwise, tags play a minimal role in your video's discovery." "Adding excessive tags to your video description is against our policies on spam, deceptive practices, and scams." — [YouTube Help: Add tags](https://support.google.com/youtube/answer/146402)
- **Tag limit (API):** `snippet.tags[]` allows at most 500 characters in total. Commas count, and a tag with a space counts as if quoted ("Foo Baz" = 9 characters). — [Data API videos resource](https://developers.google.com/youtube/v3/docs/videos)
- **Title / description limits (API):** title max 100 characters, description max 5000 **bytes** (Bengali/UTF-8 characters take multiple bytes), and `<` `>` are not allowed. Description links are clickable only if the channel is verified or has advanced features. Timestamps like `00:00` create chapters. — [Data API videos](https://developers.google.com/youtube/v3/docs/videos)
- **Hashtags:** "up to three hashtags that are considered most engaging will appear by your video title". Cap: 60 per video; above that, "we'll ignore each hashtag on that content". Hashtags in the title or description link to a results page. No spaces. Misleading or irrelevant hashtags can lead to removal. Adding too many reduces relevance and can lead to removal from uploads or search. — [YouTube Help: hashtags](https://support.google.com/youtube/answer/6390658)
- **Category / language (API):** `snippet.categoryId` (required on update with snippet); `snippet.defaultLanguage` (language of the title and description); `snippet.defaultAudioLanguage` (language of the audio track). — [Data API videos](https://developers.google.com/youtube/v3/docs/videos)
- **Altered/synthetic disclosure:** required for "AI-generated or altered content that seems realistic": making a real person appear to say or do something they didn't, altering footage of a real event or place, generating a realistic scene that didn't occur, AI music that is the main focus, or "making it appear as if someone gave advice that they did not actually give". **Not required:** non-realistic content; using AI for an outline, script, thumbnail or title; cloning your own voice for voice-overs; "an AI-generated or altered animation of a missile in a fully animated video"; caption creation, beauty or colour filters. "Disclosing AI content alone won't limit a video's audience or impact its eligibility to earn money." Creators who consistently fail to disclose may get a label applied manually or face penalties, including content removal or suspension from YPP. Labels appear on the player (photorealistic content or music) or in the expanded description (non-music AI audio, non-photorealistic content). — [YouTube Help: altered or synthetic content](https://support.google.com/youtube/answer/14328491)
- **API field:** `status.containsSyntheticMedia` (boolean), settable on insert and update. — [Data API videos](https://developers.google.com/youtube/v3/docs/videos)
- **Made for kids (API):** `status.selfDeclaredMadeForKids` is settable on insert and update; `status.madeForKids` is read-only. — [Data API videos](https://developers.google.com/youtube/v3/docs/videos)
- **License / embed / stats (API):** `status.license` = `youtube` or `creativeCommon`; `status.embeddable`; `status.publicStatsViewable`; `status.privacyStatus` (defaults to public if omitted); `status.publishAt` (only for private videos that have never been published; send `privacyStatus: private` with it). — [Data API videos](https://developers.google.com/youtube/v3/docs/videos)
- **Location (API):** `recordingDetails.location` and `locationDescription` are deprecated; only `recordingDate` is still current. — [Data API videos](https://developers.google.com/youtube/v3/docs/videos)
- The "Videos uploaded from unverified API projects" note on the reference page says such videos are "not restricted to private viewing mode" (this appears to reflect the lifted earlier restriction; earlier unverified projects were forced to private). — [Data API videos](https://developers.google.com/youtube/v3/docs/videos)

### Inferences
- Per-upload checklist, set through the API: title (≤100 characters), description (≤5000 bytes; a hook sentence with the main keyword phrase in the first ~2 lines, then chapters, sources, links, and 2–3 hashtags at the end), tags (a few, including misspellings and synonyms; low value), `categoryId` 27 (Education; standard ID, not verified this session), `defaultLanguage`, `defaultAudioLanguage`, `selfDeclaredMadeForKids=false`, `containsSyntheticMedia` (true only if realistic AI footage of real places, events or people is used), `license=youtube`, `embeddable=true`, and `publishAt` for scheduling.
- Economics explainers using AI stock-style "realistic" B-roll of real cities or markets fall into a grey zone ("AI-generated extra footage of a real place" requires disclosure). Since disclosure does not reduce reach, the safe automated rule is to set true whenever photorealistic AI footage depicts real places or events.
- An economics channel should cite sources in the description. This is no ranking signal but builds credibility. (It is also relevant to YouTube's information-panel and quality systems; I found no source on it this session.)

### Gaps
- I did not fetch YouTube's own guidance on the first lines of the description ("the first few lines show in search"). The commonly cited "first ~100–150 characters" is unverified this session.
- I found no API field for the comment setting (on/off, moderation): comments are controlled in Studio. Not verified this session.
- Category ID numbers were not verified this session (videoCategories.list returns them per region).

## 3. Chapters / timestamps: rules and effects (key moments in Google Search)

### Takeaway
Rules (official): first timestamp at 00:00, at least 3 in ascending order, each at least 10 seconds. Manual chapters override automatic ones. Chapters now require advanced features. Google Search uses YouTube description timestamps for "key moments" and prioritises creator-set ones.

### Cited Findings
- "Make sure that the first timestamp you list starts with 00:00." "Your video should have at least three timestamps listed in ascending order." "The minimum length for video chapters is 10 seconds." Manual chapters "override automatic video chapters". Auto-chapters are on by default and can be turned off per video or under Upload defaults > Advanced settings. Channels with active strikes or with content inappropriate for some viewers are ineligible. Chapters may require advanced features. — [YouTube Help: chapters](https://support.google.com/youtube/answer/9884579)
- The advanced-features list explicitly includes "Chapters". — [YouTube Help: feature eligibility](https://support.google.com/youtube/answer/9890437)
- Google Search: "Google Search tries to automatically detect the segments in your video… We will prioritize key moments set by you." For YouTube videos, "you can specify the exact timestamps and labels in the video description on YouTube", and Google "may automatically enable key moments for your video based on the video description on YouTube". Put each timestamp on its own line with a label, in chronological order. Opting out requires `nosnippet`. — [Google Search Central: video structured data](https://developers.google.com/search/docs/appearance/structured-data/video)

### Inferences
- Chapters can be fully automated: write them in the description through the API. Since the narration script already has sections, generate 5–10 chapters with keyword-bearing labels (e.g. "0:00 Why prices keep rising"). They double as Google key-moment labels and give an extra surface in Google results.

### Gaps
- I found no quantified evidence that chapters raise views or retention. Their effect on audience retention (viewers skipping) is debated, and I found no data on it.

## 4. Captions, auto-translation, multi-language metadata, multi-language audio / auto-dubbing

### Takeaway
Uploading accurate captions is cheap and API-settable (captions.insert, 400 units). Evidence that it boosts reach is weak and old (one vendor study, +7.32% views). Multi-language audio is open to all creators since Sept 2025, and YouTube reports >25% of watch time from non-primary-language views for creators using it. Auto-dubbing is on by default for eligible channels and covers English to many languages, including Hindi.

### Cited Findings
- `captions.insert`: quota cost 400 units. Requires `snippet.videoId`, `snippet.language` and `snippet.name` (≤150 characters); `isDraft` is optional; max 100 MB. The `sync` parameter (deprecated) re-times a plain transcript. The same language plus name returns a 409 `captionExists` error. Scope is `youtube.force-ssl`. — [Data API captions.insert](https://developers.google.com/youtube/v3/docs/captions/insert)
- **Caption benefit evidence:** the Discovery Digital Networks / 3Play Media study reported +7.32% views for captioned videos, and showed that YouTube indexes captions. It is old (pre-2020), the company no longer exists, and it was published by a captioning vendor. — [3Play Media case study](https://www.3playmedia.com/why-3play/case-studies/discovery-digital-networks) (vendor bias, older material)
- **Localized title/description (API):** the `localizations` map, keyed by BCP-47 code, with `title` and `description` per language, can be added, updated or deleted through videos.update. — [Data API videos](https://developers.google.com/youtube/v3/docs/videos)
- "Multi-language features" require advanced features. — [YouTube Help: feature eligibility](https://support.google.com/youtube/answer/9890437)
- **Multi-language audio:** opened to all creators globally in Sept 2025 after a ~2-year pilot. Creators using it saw "over 25% of their watch time come from views in the video's non-primary language". (The 2023 pilot figure was >15%.) Jamie Oliver's channel tripled its views. — [YouTube Blog](https://blog.youtube/news-and-events/multi-language-audio/); [TechCrunch, 2025-09-10](https://techcrunch.com/2025/09/10/youtubes-multi-language-audio-feature-for-dubbing-videos-rolls-out-to-all-creators/)
- **Auto-dubbing:** "enabled by default for eligible creators"; otherwise there is early access through Advanced settings. No YPP requirement is stated. Ineligible videos: >120 minutes, little speech, unsupported source language, speech too fast, or copyrighted content. Source languages include English and Bengali. English sources have the most targets (including Arabic, Hindi, Japanese, Korean, Ukrainian); other sources get 1–2 targets. Some languages have "expressive speech". There is a "Publish manually" option to review dubs before release (review on desktop Studio). Dubs are labelled "auto-dubbed" in the description, cannot be edited directly (fix the original language to regenerate), and may be generated for older videos. Experimental lip sync is available for select channels. — [YouTube Help: automatic dubbing](https://support.google.com/youtube/answer/15569972)
- Third-party claims such as "+20–35% channel watch time in 90 days" from dubbing have no primary source. — [videodubber.ai](https://videodubber.ai/blogs/how-content-creators-grow-views-video-dubbing/amp/) (vendor, unverified)

### Inferences
- The narration script exists before rendering, so an exact SRT is free to produce. Uploading it through captions.insert (400 units) removes ASR errors on economic terms and numbers, and gives a clean transcript for indexing. Low cost, plausible small benefit.
- Localized titles and descriptions through `localizations` are cheap (Gemma/Gemini translation) and go in the same videos.update call. Auto-dubbing is free and on by default. For an English channel, leaving auto-dub on (perhaps with "Publish manually" for QA) is the cheapest route into Hindi, Spanish and Portuguese audiences. The 25% figure comes from creators who uploaded their own tracks, not auto-dubs, so the effect of auto-dubs may be smaller.

### Gaps
- No API method was found for uploading additional audio tracks (multi-language audio appears to be Studio-only) or for controlling auto-dubbing. Not confirmed in the API docs this session.
- No YouTube-published effect figure for auto-dubs specifically (as opposed to creator-uploaded tracks).
- No current YouTube statement on whether uploaded captions or translated captions affect ranking.

## 5. End screens, cards, playlists, pinned comment, posts, related video: function, evidence, API settability

### Takeaway
The Data API v3 has no fields or methods for end screens or cards (read or write), so they must be set in Studio by hand. Playlists, playlist items, thumbnails, captions and localizations are API-settable. Pinned comments require advanced features, and I found no API pin method. I found no rigorous public evidence quantifying the impact of end screens or cards.

### Cited Findings
- The video resource reference documents no end-screen or card property. — [Data API videos](https://developers.google.com/youtube/v3/docs/videos)
- Community answers: cards can't be listed or added through the Data API (card stats exist in the Reporting API). A feature request for end screens through the API says no alternative exists. — [Stack Overflow mirror](https://kiwix.lema.org/stackoverflow.com_en_all_2023-11/questions/75170801/add-cards-to-video-with-youtube-api); [google-api-php-client issue #2514](https://github.com/googleapis/google-api-php-client/issues/2514) (community sources, not official)
- Pinning comments, adding a related video to a Short, and clickable description links are all advanced features. — [YouTube Help: feature eligibility](https://support.google.com/youtube/answer/9890437)

### Inferences
- API-automatable (from the standard Data API methods; not all re-fetched this session): `playlists.insert`, `playlistItems.insert` (add each upload to topic playlists), `thumbnails.set` (custom thumbnail; needs intermediate/phone verification), `captions.insert`, `videos.update` (localizations), `commentThreads.insert` (post a top-level comment as the channel). **Manual in Studio:** end screens, cards, pinning the comment, A/B tests, multi-language audio tracks. Studio has an "import end screen from video" option and upload defaults, which reduce the manual work. (Not verified this session.)
- "Related video" is a Shorts-only feature, so it is irrelevant for long-form except where Shorts are used as feeders.

### Gaps
- I found no credible quantified data on the effect of end screens, cards, pinned comments or posts on views. Vendor claims were not found or verified.
- `commentThreads.insert` and `playlistItems.insert` quota costs (believed to be 50 units each) were not re-verified this session.

## 6. Channel-level setup: keywords, trailer, sections, featured video, verification, advanced features, Test & Compare

### Takeaway
Do phone verification on day 1 (intermediate unlocks custom thumbnails, videos over 15 minutes and live), then get advanced features (ID/video verification, or channel history). Advanced unlocks chapters, A/B testing (Test & Compare), clickable links, pinned comments, multi-language features and monetization applications. Test & Compare tests up to 3 titles and/or thumbnails, picks the winner by watch time, runs ≤2 weeks, and is desktop Studio only.

### Cited Findings
- **Tiers:** Standard (upload, playlists, posts, limited daily caps); **Intermediate** (phone verification): videos longer than 15 minutes, live on desktop, custom thumbnails, podcasts; **Advanced** (channel history, or ID/video verification): Content ID appeals, embedding live streams, applying for monetization, clickable links in long-form descriptions and posts, related video on Shorts, pinning comments, RSS upload, clickable channel links, **Chapters**, additional channels, **A/B testing**, **multi-language features**, and higher daily limits for uploads, playlists, posts, live and custom thumbnails. — [YouTube Help: feature eligibility](https://support.google.com/youtube/answer/9890437)
- **Getting advanced:** phone verification plus either channel history or ID/video verification. The ID review "usually takes 24 hours"; ID/video verification "isn't available to all creators". After 2 rejections, wait 30 days. Only the primary owner can verify. Restricted channels rebuild history in about 2 months. — [YouTube Help: advanced features](https://support.google.com/youtube/answer/9891124)
- **Test & Compare:** "You need to enable advanced features to be eligible." Up to 3 titles and/or thumbnails; "the title or combination of title and thumbnail with the highest watch time will be shown to all viewers". Usually finishes within 2 weeks. Not for made-for-kids, mature or private videos, Shorts, or scheduled lives/Premieres (until they convert). Desktop only. — [YouTube Help: A/B test titles & thumbnails](https://support.google.com/youtube/answer/16391400); [Test & compare thumbnails](https://support.google.com/youtube/answer/13861714)
- Some reports describe title testing as limited to YPP channels, or say it was rolled out in stages. This conflicts with the official page, which states only the advanced-features requirement. — [routenote](https://routenote.com/blog/?p=105347); [thumbnailtest.com](https://thumbnailtest.com/news/youtube-releases-title-test-compare/) (competitor vendor, biased)
- One report says the winner metric is "watch time per impression"; the official page says "highest watch time" / "watch time share". — [thumbnailtest.com](https://thumbnailtest.com/news/youtube-releases-title-test-compare/) vs [YouTube Help](https://support.google.com/youtube/answer/16391400)

### Inferences
- Since Test & Compare optimizes for watch time, not CTR, it is the best free signal for choosing between auto-generated title/thumbnail variants. It is Studio-only, so it needs a manual step (or browser automation) per video.
- Videos over 15 minutes need intermediate (phone) verification. A long-form economics channel cannot upload 15+ minute videos, or use custom thumbnails, without it.

### Gaps
- Channel keywords (`brandingSettings.channel.keywords` in the API), trailer, home-page sections and featured video were not researched in primary sources this session. I found no evidence that channel keywords affect discovery today (they are widely believed to be minor; unverified). Trailer and featured sections are set in Studio > Customization; the API status of channelSections was not verified.
- The 2026 home-page layout changes and their effect on channel trailers were not checked.
