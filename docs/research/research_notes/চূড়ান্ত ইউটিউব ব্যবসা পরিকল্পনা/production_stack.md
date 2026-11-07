# Production stack for top-channel quality on free resources (November 2026)

Tests I ran myself on 2026-11-07 are marked **[measured]**. Everything else carries a source. Most secondary sources here are vendor or SEO blogs, and I say so where it matters.

## Footage: sources, coverage, machine matching, and how YouTube treats stock

### Takeaway
Top channels get their real footage from paid Getty licences, so free sources cannot fully match them on specific subjects. A workable free route is public-domain and Commons footage for specific claims, Pexels and Pixabay for generic shots, and a Gemini judge that can reject a clip, with a map or graphic as the fallback shot. YouTube's published rules do not mention stock footage. They target templated, mass-produced and little-changed content.

### Cited Findings

**What top channels credit [measured: descriptions of the latest 4 videos, read with yt-dlp]**
- PolyMatter (1.93M subscribers), 4 of 4 videos: "With music from Epidemic Sound", "With video from Getty Images", "With maps provided by MapTiler/OpenStreetMap Contributors and GEOlayers 3" — [PolyMatter](https://www.youtube.com/@PolyMatter/videos)
- RealLifeLore (7.93M), 4 of 4 videos: "Select video clips courtesy of Getty Images", "Special thanks to MapTiler / OpenStreetMap Contributors and GEOlayers 3" — [RealLifeLore](https://www.youtube.com/@RealLifeLore/videos)
- Real Engineering (5.12M), 3 of 4 videos: "Select imagery/video supplied by Getty Images". One video also credits AP Archive and "Music by Epidemic Sound" — [Real Engineering](https://www.youtube.com/@RealEngineering/videos)
- fern (5.66M), 4 of 4 videos list Artlist and/or Epidemic Sound; one also lists Envato — [fern](https://www.youtube.com/@Fern-tv/videos)
- Veritasium's sampled videos credit a specific archive (NIST) in one case — [Veritasium](https://www.youtube.com/@veritasium/videos)
- My pattern matched no library credit for Wendover, Johnny Harris, CaspianReport, Kurzgesagt, Vox or Economics Explained. That shows nothing about what they use. The script crashed before reaching the remaining channels on my list.

**Coverage of keyless free archives [measured: result counts, not quality]**

| Query | NASA video | Commons video files | Internet Archive title hits: my public-domain filter / any licence |
|---|---|---|---|
| container ship | 17 | 41 | 1 / 15 |
| oil refinery | 0 | 28 | 0 / 47 |
| Suez Canal | 0 | 26 | 5 / 68 |
| Strait of Hormuz | 0 | 17 | 2 / 169 |
| Roman ruins | 0 | 8 | 0 / 6 |
| submarine | 9 | 2,056 | 78 / 794 |
| wildfire | 33 | 2,025 | 26 / 1,084 |
| Tokyo street | 0 | 84 | 7 / 67 |
| volcano eruption | 3 | 816 | 18 / 90 |

- "Stock market trading floor" gave NASA 0 and Commons 1. The narrower Archive test, "stock exchange", gave 6 / 89.
- Endpoints used: [NASA search](https://images-api.nasa.gov/search?q=wildfire&media_type=video), [Commons API](https://commons.wikimedia.org/w/api.php?action=query&list=search&srsearch=wildfire+filetype:video&srnamespace=6&format=json), and [Archive search](https://archive.org/advancedsearch.php?q=title:(wildfire)%20AND%20mediatype:movies&rows=0&output=json). My Archive filter covered only the Prelinger and FedFlix collections and items with a public-domain licence URL, so it probably undercounts.
- Keyword false matches are real: all top 5 NASA results for "container ship" were about spacecraft shipping containers, such as "DART Spacecraft Removal from Shipping Container" [measured].
- Commons results are more specific than expected: "Oil Refinery Fires in Tehran, Iran (CIRA...)", US military Strait of Hormuz clips, and MV Dali container-removal B-roll [measured]. Each file has its own licence, so the pipeline must read it per file.
- The Library of Congress returned HTTP 403 to my script, and the Pexels site returned 403 to curl. I could not measure either.

**API and licence terms**
- Pexels: 200 requests/hour and 20,000/month by default, with unlimited free requests possible if you meet the API terms. API use requires a prominent link to Pexels. Video search has `query`, `orientation`, `size`, and up to 80 results per page, but no duration filter — [Pexels API](https://www.pexels.com/api/documentation/)
- Pexels licence: attribution is optional and editing is allowed. It bars selling unaltered copies, showing identifiable people in a bad light, and implying endorsement. It does not mention Content ID — [Pexels licence](https://www.pexels.com/license/)
- Pixabay: 100 requests per 60 seconds and a required 24-hour cache. It has a video endpoint, but "systematic mass downloads" are not allowed and the API is meant for real human requests. The docs list no music API — [Pixabay API](https://pixabay.com/api/docs/)
- Pixabay licence: free, attribution not required, modification allowed; no standalone redistribution. The summary page does not mention Content ID — [Pixabay licence](https://pixabay.com/service/license-summary/)
- Coverr: a new app is limited to 50 requests/hour, and 2,000/hour needs a paid Pro or Ultimate subscription. The docs require crediting Coverr. Its FAQ says commercial use is free while another passage limits commercial use, so the terms read inconsistently — [Coverr docs](https://api.coverr.co/docs), [Coverr developers](https://coverr.co/developers)
- NASA: material is "generally... not subject to copyright in the United States". Logos are not public domain, third-party material is excluded, and commercial use must not imply endorsement — [NASA guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/)

**Content ID on public-domain footage**
- In 2012, a news outlet's claim briefly took down NASA's own Curiosity landing video, and users of that public-domain footage were hit too — [Techdirt case study](https://www.techdirt.com/articles/20210407/15421746573/content-moderation-case-study-nasa-footage-taken-down-youtube-moderation-2012.shtml). This evidence is old.
- I found no reports of Pexels clips being claimed, in either direction.

**Machine matching**
- CLIP4Clip scores about 44.5% top-1 on MSR-VTT, per an aggregator that marks the figure as unverified — [sotaverified](https://sotaverified.org/papers/clip4clip-an-empirical-study-of-clip-for-end). A later paper reports 43.9% for a CLIP4Clip-based method — [arXiv 2407.12798](https://arxiv.org/pdf/2407.12798). This is a small benchmark set, and a stock library is a harder test.
- Gemini Embedding 2 puts text, images, video and audio in one vector space — [NYU Shanghai RITS](https://rits.shanghai.nyu.edu/ai/google-launches-gemini-embedding-2-its-first-multimodal-embedding-model/). Video input is free of charge on the free tier, and Flash models with video input are free too — [Google pricing](https://aistudio.google.com/docs/pricing)
- Vendors warn that stock matching picks literal readings that feel cheap, such as a heart icon for "love your product" — [OpusClip](https://www.opus.pro/blog/b-roll-suggestions-api). One guide says to segment by ideas rather than sentences — [Async](https://async.com/blog/match-b-roll-to-your-video/). Both are vendor advice.

**What cheap channels do, and YouTube's rules**
- MoneyPrinterTurbo (140.3k stars) shows the cheap pattern: Pexels, Pixabay and Coverr clips, with an LLM extracting the search keywords. Its page describes no relevance scoring or fallback — [GitHub](https://github.com/harry0703/MoneyPrinterTurbo)
- The inauthentic-content rule covers content that "looks like it's made with a template". It bars "image slideshows, templated storylines, or scrolling text with minimal or no narrative, commentary, or educational value" and "AI-generated content made with generic or unoriginal templates giving the impression of mass production" — [YouTube policy](https://support.google.com/youtube/answer/1311392?hl=en)
- The reused-content rule covers repurposing content already online "without adding significant original commentary, substantive modifications, or educational or entertainment value". It allows "edited footage from other creators where you add a storyline and commentary". Violations can remove monetization "from your entire channel", and stock footage is not mentioned — [YouTube policy](https://support.google.com/youtube/answer/1311392?hl=en)
- One service provider says commodity channels use "generic stock, whatever matches the noun being spoken", and suggests no clip repeated from the previous two videos. This is opinion with no data — [Mark Studios](https://www.markstudios.com/blog/faceless-youtube-channels-2026-what-works-what-gets-demonetized)

### Inferences
- A 12-minute film at 160 words a minute is 1,920 words. At 3 seconds a shot it needs about 240 shots of 7 to 9 words each. The measured 17 to 65% real footage then means about 41 to 156 clips per film, so reuse across films will become a problem quickly. A permanent ledger of used clips is needed.
- Stock itself is not the problem, since three credited top channels use Getty heavily. The likely weakness is footage that is generic or wrong for the claim. A generic port clip under a sentence about Rotterdam is a factual fault as well as a visual one.
- A workable rule: **a specific claim gets a specific source or a map, and generic stock only goes under generic claims.**
- Keyword search alone is not reliable enough. I would use the LLM for several queries, Gemini Embedding 2 to rank, then a Gemini Flash vision check on sampled frames with a yes/no verdict. A "no" falls back to a map or graphic. This design is untested.
- Pixabay's mass-download rule means it should stay a secondary source with cached results.

### Gaps
- No measured coverage or relevance for Pexels and Pixabay, because I had no API key. A free key test on real script sentences is the first experiment to run.
- No published accuracy for a Gemini-judge pipeline. It needs a labelled test on our own sentences.
- A secondary guide gave a 120-second video limit for Gemini Embedding 2. Check this along with free-tier rate limits, which Google's [rate limits page](https://aistudio.google.com/docs/rate-limits) sends to AI Studio rather than listing.
- No retention data comparing stock-heavy with other videos.
- Blogs report a January 2026 sweep terminating 16 faceless channels. I found no YouTube confirmation.
- Not researched: Mixkit, NOAA, USGS and DVIDS terms and APIs, Prelinger licence status, and Getty prices.

## Maps and motion graphics by code

### Takeaway
MapLibre in headless Chrome is the best fit for cinematic tilted satellite shots made automatically, though I found no public example proving the exact recipe. Credited top channels use GEOlayers 3 in After Effects with MapTiler data, which is not automatable for free. The main legal issue is imagery licensing, not rendering.

### Cited Findings
- Tutorials build this look with After Effects and GEOlayers 3 — [aescripts](https://aescripts.com/learn/post/create-a-johnny-harris-style-animated-map-montage). PolyMatter and RealLifeLore credit GEOlayers 3 directly [measured, above].
- **MapLibre:** `maxPitch` defaults to 60 with a range of 0 to 180. `centerClampedToGround` and terrain options exist, and `preserveDrawingBuffer` is available for capture — [MapOptions](https://maplibre.org/maplibre-gl-js/docs/API/type-aliases/MapOptions/)
- **MapLibre styling:** `raster-brightness-max`, `raster-saturation` and `raster-contrast` exist for darkening imagery. `line-blur` and `line-layer-blend: plus-lighter` are described as useful for "glow" effects — [Style spec](https://maplibre.org/maplibre-style-spec/layers/)
- **Remotion:** free for individuals and companies of up to 3 people. Larger companies pay; automation pricing is $0.01 per render with a $100/month minimum — [Remotion licence](https://www.remotion.pro/license). It captures frames through its own browser layer — [render-frames](https://remotion.dev/docs/renderer/render-frames)
- **Mapbox:** 50,000 GL JS map loads, 200,000 static tile requests and 750,000 raster tile requests free per month. A load counts each time GL JS initializes — [Mapbox pricing](https://www.mapbox.com/pricing). Its attribution guide does not cover video — [Mapbox attribution](https://docs.mapbox.com/help/dive-deeper/attribution/)
- **MapTiler:** the free plan is for "testing, PoC, prototyping, personal, or non-commercial use". Flex is $30/month. "Export for videos & games" is listed, but its Free column is blank, and 3D terrain tilt is limited to 65 degrees — [MapTiler pricing](https://www.maptiler.com/cloud/pricing/)
- **Cesium ion:** the free plan is labelled personal and non-commercial, while its FAQ ties the paid requirement to over $50K revenue or funding, so the page reads two ways. It includes 15 GB/month streaming and 1,000 Google Photorealistic root tiles. Commercial is $149/month — [Cesium pricing](https://cesium.com/platform/cesium-ion/pricing/)
- **GeoReel:** an MIT tool that turns JSON into 3D flyover MP4s with `flyin`, `orbit` and `travel` moves, self-drawing routes, night mode and 4K, using Cesium and headless Chrome. It has 0 stars and I could not view its samples, so it is unproven — [GeoReel](https://github.com/Vibetool/GeoReel)
- **Google Earth Studio:** "We currently do not offer a license to use Google Earth imagery for commercial applications." Attribution must stay on screen for the content's full duration, and it works in Chrome only — [FAQ](https://www.google.com/earth/studio/faq/), [attribution](https://earth.google.com/studio/docs/attribution/)
- Google's geo guidelines say YouTube use primarily for educational, instructional, recreational or entertainment purposes needs no permission if attributed — [Google guidelines](https://about.google/brand-resource-center/products-and-services/geo-guidelines/). A third-party review says monetized channels cannot use it — [Creator Economy Tools](https://creatoreconomytools.com/tool/google-earth-studio). These conflict, and I found no documented automation route.
- **Blender:** relievo runs Blender headlessly from a bounding box and fetches Copernicus 30 m/90 m elevation, but makes stills only, with no flyovers — [relievo](https://pypi.org/project/relievo/). BlenderGIS imports DEMs and sets up cameras, but its forks do not document a headless workflow — [BlenderGIS fork](https://github.com/migpics/BlenderGIS)

**Free imagery and elevation**
- EOX Sentinel-2 cloudless: 2016 is CC BY 4.0; 2018 to 2025 are CC BY-NC-SA 4.0 — [EOX pricing](https://cloudless.eox.at/pricing). A tile endpoint returned HTTP 200 [measured: `s2cloudless_3857`; which year it serves is unconfirmed].
- NASA GIBS: "full and open sharing of data", with an acknowledgement requested — [NASA GIBS](https://www.earthdata.nasa.gov/engage/open-data-services-software/earthdata-developer-portal/gibs-api). A Blue Marble tile loaded without a key [measured]. My Black Marble URL returned 400, probably from my own URL, so that is unresolved.
- Esri World Imagery: a tile returned 200 [measured], but the standard layer is "not intended" for offline tile export and a separate export layer exists — [Esri](https://goto.arcgis.com/maps/World_Imagery). Use in video is unclear.
- AWS Terrarium elevation: a tile returned 200 without a key [measured]. I did not check its licence.

### Inferences
- **Recommended map engine:** MapLibre with Terrarium terrain, darkened raster imagery and additive glow lines, stepped frame by frame in headless Chrome. Each map's GL load is small next to Mapbox's free tier, so cost is not the limit; terms are.
- The project already keeps map tools in `src/.../geo/` and bars image models from `map_film` ([ARCHITECTURE.md](C:/projects/idea/studio/docs/ARCHITECTURE.md), lines 44 and 61), so this extends existing code.
- The cleanest imagery for a monetized channel is EOX 2016 plus NASA GIBS. Their detail will run out at close city zooms, which is where Mapbox's terms need checking.
- Earth Studio should not be a core layer: it has unclear monetization terms, no known automation path and a permanent on-screen credit.
- Blender is a second-phase tool for hero terrain shots at most, since no one has shown a full automatic flyover pipeline in these results.

### Gaps
- No public demo found of MapLibre or deck.gl making broadcast-quality satellite tilts in headless Chrome. Remotion's Mapbox docs page returned 404 at the URL I tried. A one-shot prototype judged by the owner settles this.
- Whether Mapbox's terms allow satellite imagery in monetized video is unverified and needs reading before use.
- Manim, MoviePy, Kepler, deck.gl specifics and QGIS were not researched in this round, so I make no sourced claims about them.

## AI video on 2x T4 or free tiers

### Takeaway
Do not use AI video in the first version. A T4 appears limited to about 480p and short clips with Wan 2.2, the newest LTX has conflicting memory requirements, and top channels use almost no AI imagery anyway. Treat it as a later test for generic filler.

### Cited Findings
- Wan 2.2 (July 2025) is the newest Wan with downloadable weights according to the better-documented sources, and marketing pages claiming Wan 2.7 is open are disputed — [HowAIWorks](https://howaiworks.ai/blog/alibaba-wan-open-weights-stopped-at-2-2). There is no official Alibaba statement in these results.
- A community Wan 2.2 GGUF repo for T4 gives Q4_K_M to Q8_H, height at most 480 px, width at most 720 px, at most 81 to 120 frames, and 4-step lightx2v LoRAs. It gives no timings and does not mention multi-GPU — [Hugging Face](https://huggingface.co/tanishqw/Wan2.2-Custom-Models-GGUF)
- LTX-2.5 (open weights, 11 August 2026) is now Lightricks' recommended model, with a download of about 66 GiB and an `fp8-cast` plus offload option. The repo states no VRAM minimum — [LTX-2 GitHub](https://github.com/Lightricks/LTX-2), [DataNorth](https://datanorth.ai/news/ltx-releases-ltx-2-5-open-weights-video-world-model)
- Secondary sources on LTX-2.5 VRAM conflict, ranging from a 16 GB minimum through a 32 GB official minimum to about 48 GB comfortable — [theddari](https://theddari.com/en/learn/ltx-2-5-open-video-model-guide), [Runpod](https://www.runpod.io/blog/ltx-2-5-the-open-weights-world-model-built-for-speed-and-how-to-run-it-on-runpod), [Pexo](https://pexo.ai/blog/what-is-ltx-2-5-7878). One tool lists about 41 GB at FP16 — [Spheron](https://www.spheron.network/tools/gpu-recommender/Lightricks/LTX-2.5-Diffusers/)
- SEO-grade comparisons call LTX-2.x the practical choice on 16 GB, with Wan stronger on physical realism and Hunyuan the hardest fit, and they conflict on Hunyuan's licence — [Local AI Master](https://localaimaster.com/blog/local-ai-video-generation), [LTX Workflow](https://ltxworkflow.com/blog/ltx-2-3-vs-hunyuanvideo-vs-wan2-2-comparison-2026)
- Gemini API image models are "Not available" on the free tier — [Google pricing](https://aistudio.google.com/docs/pricing)
- Paid leaders shift often. Blog snapshots of the Artificial Analysis arena show HappyHorse-1.0 at 1,355 Elo and Seedance 2.0 at 1,273 in April, and Veo 3.1 first in the with-audio category at 1,213 in May, with Kling 3.0 and Grok Imagine also claimed as first at other dates — see [WaveSpeed](https://wavespeed.ai/blog/posts/what-is-happyhorse-1-0-ai-video-model) and [Ponpon](https://ponpon.ai/blog/ai-video-leaderboard-elo-scores-explained). The live leaderboard URL I tried returned 404, so these are dated and second-hand.

### Inferences
- A 480p clip would need upscaling to sit beside 1080p footage, and the upscaled quality is unknown.
- Two T4s most likely mean two parallel jobs at 16 GB each rather than one 32 GB device. I found no source either way.
- The owner already rejected AI pictures as slop ([ADR 0001](C:/projects/idea/studio/docs/adr/0001-map-films-not-anime.md)), and his measured reference channels use almost no AI images.

### Gaps
- **I found no benchmark of any of these models on a Kaggle T4.** Seconds per clip must be measured.
- Veo's free-tier status was cut off in the pricing page text I read.

## Music: AI quality, free libraries, what top channels use, and mixing

### Takeaway
Stop generating the music. Credited top channels license Epidemic Sound or Artlist, ACE-Step is weakest in the genres documentary scoring needs, and generated output has no human picking the best take. YouTube's Audio Library is the only free source YouTube itself says will not be claimed, so it should be the base. Epidemic is the one purchase worth putting to the owner.

### Cited Findings

**Generated music**
- ACE-Step's own paper places it between Suno v4.5 and v5 in human listening tests, with Suno keeping an advantage in style and lyric alignment — [arXiv](https://arxiv.org/html/2602.00744v1)
- A one-month hands-on review found classical orchestral arrangements "feel synthetic", and that jazz solos lack looseness. It reports high seed sensitivity and audibly more polish in Suno's mixes — [Z.Tools](https://z.tools/blog/ace-step-v1-5-review)
- The same review says the model assumes vocals belong somewhere, so a clean instrumental takes extra work. It runs on under 4 GB of VRAM — [Z.Tools](https://z.tools/blog/ace-step-v1-5-review)
- Lyria 3.5 costs $0.08 a song and Clip $0.04, both "Not available" on the free API tier — [Google pricing](https://aistudio.google.com/docs/pricing). Instrumental prompting is documented — [Gemini docs](https://ai.google.dev/gemini-api/docs/music-generation)
- Suno's free plan is reported as non-commercial and "cannot be monetized", with downloads capped — [Terms.law](https://terms.law/ai-output-rights/suno/), [Mubert](https://mubert.com/blog/suno-download-caps). Udio turned downloads off in October 2025 — [Music Business Worldwide](https://www.musicbusinessworldwide.com/udio-ceo-andrew-sanchez-on-walled-gardens-in-ai-music-warner-suno/)

**Libraries and Content ID risk**
- **YouTube Audio Library:** YouTube Partner Program members can monetize, and "Downloaded Audio Library tracks won't be claimed through Content ID". YouTube adds: "Only music and sound effects from the Audio Library are known to YouTube to be copyright-safe." Creative Commons tracks need a description credit, and a filter shows tracks needing none. It lives only in YouTube Studio — [YouTube Help](https://support.google.com/youtube/answer/3376882?hl=en)
- **Pixabay Music:** composers can fingerprint their tracks through Content ID, so licensed use can still be claimed, and a licence certificate is the dispute evidence — [third-party guide](https://smarthustlers101.blogspot.com/2022/09/how-to-clear-youtube-content-id-claim.html). A competitor says Pixabay has no direct Content ID integration — [Thematic](https://hellothematic.com/thematic-vs-pixabay/)
- **Uppbeat:** warns that artists could later register tracks with Content ID — [Uppbeat](https://uppbeat.io/blog/youtube/avoid-youtube-copyright-claims)
- **Incompetech:** free under CC BY with a set credit format, and a paid licence removes the credit — [Incompetech FAQ](https://incompetech.com/music/royalty-free/faq.html)
- **Epidemic Sound:** Creator is reported at $9.99/month billed yearly ($119.88) or about $17.99 monthly, covering one channel per platform, though some sources list $19.99 monthly — [Photutorial](https://photutorial.com/epidemic-sound-pricing). Channels must be connected before publishing to stay cleared — [Epidemic](https://www.epidemicsound.com/our-plans/personal-subscription/). Its own page advertises a 30-day trial — [Epidemic](https://www.epidemicsound.com/how-it-works/how-we-compare/)
- **Artlist:** the $9.99/month tier is reported as social-only, and full plans about $199/year — [FreeVisuals](https://www.freevisuals.net/post/artlist-vs-epidemic-sound-2026-the-definitive-guide-for-video-creators)

**Mixing**
- Community guides agree on −14 LUFS for YouTube, which turns louder audio down and leaves quieter audio alone. They differ on a true-peak ceiling of −1 or −1.5 dB. Two-pass `loudnorm` with `linear=true` is the accurate method — [DEV](https://dev.to/javidjamae/how-to-normalize-audio-with-ffmpeg-volume-loudnorm-and-api-11cb)
- An example ducking setting is `sidechaincompress=threshold=0.015:ratio=6:attack=200:release=1000`, with the voice driving the music. Community guides, one with a broken filter graph, so test before use — [skills.sh](https://skills.sh/yonatangross/orchestkit/audio-mixing-patterns)

### Inferences
- Why ours sounded cheap, likely reasons rather than proven ones: orchestral underscore is ACE-Step's documented weak area, its training leans toward songs with vocals, results vary a lot by seed with nobody choosing, and a single looped track has no arc matched to the film.
- Audio Library has no API, so it needs a one-time manual download of a curated pool, perhaps 100 to 300 no-attribution tracks. After that, selection by mood and chapter can be automatic. The cost is that its tracks are widely used and so less distinctive.
- Epidemic is the only purchase here I would raise with the owner: about $120 a year, it matches what top channels credit, and it reduces claim risk. Under the no-spend rule it remains his call. Do not build a catalogue of films on the trial until cancellation terms are read.
- Claims divert ad revenue, so Pixabay and Uppbeat are fallbacks rather than the base. Avoid free Suno, whose terms bar monetization, even though the owner waived licence strictness on models. That waiver does not stop a claim or a demonetization.
- Duck by word timings instead of relying only on a compressor, so music can dip just before speech starts. A plain compressor reacts after the speech begins.

### Gaps
- The music libraries used by Wendover, Johnny Harris, Kurzgesagt and others remain unknown from descriptions.
- Whether Epidemic-cleared videos stay cleared after cancellation is unanswered.
- Free Music Archive was not researched. No sourced figure was found for how far music should sit under speech, so the level must be set by the owner's ear.
- YouTube Audio Library download automation is undocumented, and I assume manual only.

## Sound effects: libraries and automatic placement

### Takeaway
Sonniss GDC bundles are the best free base for a local library, because the licence covers commercial video with no credit. BBC Sound Effects must be avoided. I found no existing tool for automatic placement, so this needs simple rules of our own.

### Cited Findings
- **Sonniss GDC:** the licence (v2.0, effective 27 August 2026) allows "personal and commercial projects without attribution", including videos. It bars passing on the sounds as sounds and bars training AI with them — [Sonniss licence](https://sonniss.com/gdc-bundle-license/)
- **YouTube Audio Library:** sound effects get the same copyright-safe statement as its music — [YouTube Help](https://support.google.com/youtube/answer/3376882?hl=en)
- **BBC Sound Effects:** RemArc permits personal, research and formal educational use, so monetized YouTube use is out without a paid licence via Pro Sound Effects — [CDM](https://cdm.link/bbc-gives-away-16k-wav-sound-effects-disallows-using/), [DIY Photography](https://www.diyphotography.net/the-bbc-sound-effects-archive-is-now-free-to-download-with-over-33000-files/)
- **Freesound:** each sound has its own licence. CC0 and CC BY allow commercial use and NC does not — [Wikipedia](https://en.wikipedia.org/wiki/Freesound). The API can filter by licence, but CC0 and CC BY need separate searches — [Ardour commit](https://git.ardour.org/ardour/ardour/commit/eae1673ff16ea52d954b6b98e1ef7265882a5611), [Freesound forum](https://freesound.org/forum/bug-reports-errors-and-feature-requests/43161/)
- **ZapSplat:** free users must credit ZapSplat, and monetized YouTube use is allowed. Its YouTube icons warn that a claim is possible on certain tracks — [Licence](https://www.zapsplat.com/license-agreement), [FAQ](https://www.zapsplat.com/youtube-safe-content-faq)

### Inferences
- These placement rules are my own design proposal, not evidence:
  - A soft whoosh on map moves and transitions, starting slightly before the cut.
  - Risers ending on a reveal, with a hit on the reveal word from the word timings.
  - Clicks or ticks on text and number pop-ons.
  - An ambience bed matched to the footage.
  - A limit on how often the same file repeats, and a mute rule when effects would mask speech.
- Sounds should be tagged once into a local index, and the sound layer should be derived from the shot plan so that it stays in sync with the edit.
- Bundle sounds must stay in the finished mix only, not be shared as a pack or used to train anything.

### Gaps
- No tool or study on automatic whoosh placement was found.
- No measurements of effect density on top channels beyond the owner's note that effects run throughout. Pixabay's SFX terms were checked only at summary level.

## Voice: Gemini TTS, Breeze TTS 2, Fish S2 Pro, ElevenLabs

### Takeaway
Keep the owner's Gemini Rasalgethi voice. It is free, and Gemini 3.8 Flash TTS ranks above Breeze TTS 2, Fish S2 Pro and Eleven v3 in listener preference. Of the models in the question, only ElevenLabs' newer paid v4 ranks above it, though a few other paid models also do. No source measures retention on YouTube, so no claim of that kind can be made for any of these voices.

### Cited Findings
- **Artificial Analysis Provider Voice Arena (read 2026-11-07):** Eleven v4 1338 (1st), Eleven v4 Turbo 1332, Simba 3.5 1320, Gemini 3.8 Flash TTS 1282 (6th), Fish Audio Drama 3 1272 (open weights), Breeze TTS 2 1226 (open weights), Gemini 3.1 Flash TTS 1214, Eleven v3 1187, Fish S2 Pro 1106 — [leaderboard](https://artificialanalysis.ai/text-to-speech/leaderboard)
- In August, Breeze led open weights at 1,215 and scored 1,002 on Controlled Voices, with direction via natural-language prompts and inline tags — [Alpha Signal](https://alphasignal.ai/news/breezeblue-s-breeze-tts-2-tops-open-weights-voice-ai-with-1-215-elo). Fish Audio Drama 3 has since passed it in the live table.
- Gemini 3.8 Flash TTS is free of charge on the free tier, and paid audio output is $9 per million tokens through 31 December 2026 — [Google pricing](https://aistudio.google.com/docs/pricing)
- ElevenLabs free is 10,000 credits, about 10 minutes, with no commercial licence listed. Starter is $6/month for about 30 minutes with a commercial licence — [ElevenLabs pricing](https://elevenlabs.io/pricing)
- Fish reported a 60/40 win over ElevenLabs V3 in its own blind test, which is vendor-run and predates the current table — [TextToLab](https://texttolab.com/blog/fish-audio-review)
- **Retention and trust evidence is indirect:**
  - A TechSmith study of 768 workers concluded a clear, warm, polished voice drives attention, whether human or AI. It is a vendor study of training tutorials — [TechSmith](https://techsmith.com/blog/ai-voices-avatars-in-training-videos)
  - A Crowd React test on radio ads found near-equal ratings for AI and human voices, with disclosure shifting opinion — [Radio Online](https://news.radio-online.com/articles/n49138/Study-Listeners-Struggle-to-Spot-AI-Voiceovers)
  - A TUM poster found human presenters more trusted, with comprehension unchanged — [TUM poster](https://www.ja.tum.de/fileadmin/w00big/www/_my_direct_uploads/TUMJA_windfo_Poster_IV-v5.pdf)
- A service provider tells of channels losing returning viewers after a voice change, unquantified — [Mark Studios](https://www.markstudios.com/blog/faceless-youtube-channels-2026-what-works-what-gets-demonetized)

### Inferences
- Machine scoring and the owner's ear agree here, so nothing supports changing voice now.
- ElevenLabs Starter's 30 minutes would cover only about 2.5 twelve-minute films a month, and I could not confirm that it includes v4.
- Hold one voice across the channel and fix the model version where possible, since Google's TTS models change quickly and the same voice name could sound different.

### Gaps
- No controlled YouTube retention study of AI versus human voices or between TTS models was found.
- Free-tier daily TTS limits are shown only inside AI Studio, and they set how many films a day are possible.
- T4 VRAM and speed for Fish Audio Drama 3 and Breeze TTS 2 are unverified. Licences conflict in secondary sources, and the owner has waived that concern. Breeze was not yet heard against Rasalgethi.

## Automated editing to pace

### Takeaway
Build the edit from word timings: generate voice, align with WhisperX, split by idea, then fill 2 to 4 second shots from a plan. This part is standard and low-risk. The hard part is having enough good shots, not assembling them.

### Cited Findings
- WhisperX combines voice activity detection, batched Whisper and forced phoneme alignment for word-level timestamps, because Whisper's own timestamps are unreliable — [WhisperX paper](https://arxiv.org/html/2303.00747v2), [GitHub](https://github.com/m-bain/whisperX)
- MoneyPrinterTurbo offers TTS-timestamp and faster-whisper subtitle modes, with the latter more accurate and about 3 GB for `large-v3` — [GitHub](https://github.com/harry0703/MoneyPrinterTurbo)
- Remotion renders video frames in code and is free at the owner's size — [Remotion licence](https://www.remotion.pro/license)
- Vendor guidance says to segment by ideas, since one sentence can hold two visual moments — [Async](https://async.com/blog/match-b-roll-to-your-video/)

### Inferences
- Suggested planning rules, derived from the owner's measured 2 to 4 seconds and 145 to 175 words a minute, not from an outside source:
  - Cut on word boundaries, preferring the start of a phrase.
  - Hold under 4 seconds for footage. Allow longer for a map move or chart that is visibly changing, and flag long holds for review.
  - Do not hold a still photo without motion.
  - Do not repeat a clip within a film, and check the ledger across films.
  - Vary shot order and graphics so films do not read as one template, given YouTube's wording on templates.
- Upload an accurate caption file generated from the alignment rather than relying on auto-captions, and treat burned-in captions as a separate style decision.

### Gaps
- No measured data was found on how top channels use burned-in captions, and no published shot-length rule beyond the owner's measurements.
- Whether Gemini TTS returns word timings was not checked. Alignment does not depend on it.

## Recommended stack per layer, with fallback

### Takeaway
Free tools can plausibly reach top-channel level on maps, voice, sound and mix. Real footage will remain the weakest layer, because the channels being matched pay for Getty. The plan should aim for the lower end of the measured footage range and fill the rest with strong maps and graphics.

### Cited Findings

| Layer | Recommended | Fallback | Main risk |
|---|---|---|---|
| Maps | MapLibre + Terrarium terrain + darkened imagery + glow lines, frame-stepped in headless Chrome ([MapLibre](https://maplibre.org/maplibre-gl-js/docs/API/type-aliases/MapOptions/)). Imagery: EOX 2016 and NASA GIBS | Mapbox satellite within its free tier once terms are read ([pricing](https://www.mapbox.com/pricing)); GeoReel/Cesium pattern ([GeoReel](https://github.com/Vibetool/GeoReel)) | Detail at close zoom; unproven look until a prototype is judged |
| Specific footage | Wikimedia Commons with per-file licence checks, NASA ([NASA](https://www.nasa.gov/nasa-brand-center/images-and-media/)) | Map, data graphic or moving photo | Wrong claims from third-party rights; thin coverage |
| Generic footage | Pexels ([API](https://www.pexels.com/api/documentation/)), then Pixabay ([API](https://pixabay.com/api/docs/)), ranked with Gemini Embedding 2 and judged by Gemini Flash ([pricing](https://aistudio.google.com/docs/pricing)) | Fall to a map or graphic if rejected | Repetition; untested match accuracy |
| Motion graphics | Remotion, free at the owner's size ([licence](https://www.remotion.pro/license)) | FFmpeg and MoviePy (not researched here) | Licence if the company passes 3 people |
| AI video | None in the first version | Test Wan 2.2 GGUF on T4 ([repo](https://huggingface.co/tanishqw/Wan2.2-Custom-Models-GGUF)) for generic filler only | About 480p limit; speed unknown |
| Voice | Gemini 3.8 Flash TTS, Rasalgethi ([leaderboard](https://artificialanalysis.ai/text-to-speech/leaderboard)) | Fish Audio Drama 3 or Breeze TTS 2 on T4, heard by the owner first | Free-tier limits; model changes |
| Music | Curated YouTube Audio Library pool, no-attribution tracks ([YouTube](https://support.google.com/youtube/answer/3376882?hl=en)) | Incompetech with credit ([FAQ](https://incompetech.com/music/royalty-free/faq.html)); Pixabay with certificate saved. If the owner approves spending: Epidemic Creator, about $120/year ([Photutorial](https://photutorial.com/epidemic-sound-pricing)) | Familiar tracks; manual first download |
| Sound effects | Sonniss GDC bundles as a local indexed library ([licence](https://sonniss.com/gdc-bundle-license/)), plus Audio Library SFX | Freesound CC0 through its API ([Wikipedia](https://en.wikipedia.org/wiki/Freesound)). Never BBC RemArc | Repetition; rule tuning |
| Mix | FFmpeg: two-pass `loudnorm` to −14 LUFS, true peak −1.5 dB, ducking from word timings ([guide](https://dev.to/javidjamae/how-to-normalize-audio-with-ffmpeg-volume-loudnorm-and-api-11cb)) | Plain `sidechaincompress` ([example](https://skills.sh/yonatangross/orchestkit/audio-mixing-patterns)) | Music level needs the owner's ear |
| Edit | WhisperX alignment ([paper](https://arxiv.org/html/2303.00747v2)) driving a shot plan rendered in Remotion | faster-whisper timings | Too few good shots, not assembly |

### Inferences
- Order of experiments, cheapest first:
  1. One tilted dark-satellite shot for the owner to judge.
  2. A Pexels and Pixabay relevance test on 50 real script sentences, with a labelled result for the Gemini judge.
  3. The Audio Library pool, heard by the owner against the rejected track.
  4. A T4 timing run for Wan 2.2, only if filler shots remain short.
- Expected footage share is my estimate: toward the 17% end rather than 65%, because free specific footage is thin.
- Only the owner can do these: get a Pexels and a Pixabay key, download the Audio Library pool in YouTube Studio, and decide on Epidemic.

### Gaps
- None of this stack has been run end to end, so "top-channel quality" remains a target until a sample passes the owner's eye and ear.
- Hit counts above are not quality ratings, and no clip was watched.
