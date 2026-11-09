# Visual production playbook for economics/business/geography explainers, and free code-based tools to automate it

Scope note: researched 2026-11-09 using web search and fetch, about 45 tool calls. Several primary pages (Medium, Skillshare, Motion Array, aescripts) returned HTTP 403, so some claims rest on search-result summaries of those pages. Those are marked "(summary)". Anything not found is listed under Gaps and has not been filled in from memory.

## 1. How the reference channels build their visuals, and which tools they use

### Takeaway
The map-heavy channels (Johnny Harris, RealLifeLore, Vox, and WSJ through the same freelancer) use Adobe After Effects plus the paid GEOlayers plugin over Mapbox/MapTiler styles and Natural Earth shapes. Kurzgesagt uses Illustrator vector art animated in After Effects (more recently Cinema 4D), timed to the voiceover. Bloomberg Originals has a consistent flat, data-led house system. What sets the pros apart is less the software than process: the voiceover sets the timing, the art is planned per scene, the house style is consistent, and a lot of hours go into each video.

### Cited Findings
**Johnny Harris (ex-Vox).** All points are from his own "How I Make My Maps" video, via a transcript page.
- He uses Adobe After Effects for all map animation. His old workflow used Illustrator. He now uses GEOlayers, which he says costs about $200, with Mapbox Studio for the base style ("free for you to use for non-commercial purposes") — [Johnny Harris, How I Make My Maps](https://rosetta.to/u/johnnyharris/how-i-make-my-maps)
- Base style: he starts from Mapbox's "outdoors" preset and strips it down. Place labels, settlements, subdivisions, state/provincial borders, interstates and disputed boundaries are removed for a minimal look. Water gets a bluish background, and the highlighted country gets an orange solid fill (example: Iraq) — [same](https://rosetta.to/u/johnnyharris/how-i-make-my-maps)
- Camera: keyframes for latitude, longitude, zoom, bearing and pitch. Labels are anchored to the map and set to 3D so they respond to camera tilt. Country shapes come from Natural Earth through the GEOlayers data hub. "Finalize" downloads high-resolution tiles, and the result is timed in Premiere — [same](https://rosetta.to/u/johnnyharris/how-i-make-my-maps)
- Numbers: 1920x1080 comp. His example move takes about 7 s to zoom into Iraq, then holds 4 s. The old workflow had "like 50 or 100 layers" parented to one null controller. The render took 6 min 33 s — [same](https://rosetta.to/u/johnnyharris/how-i-make-my-maps)
- aescripts hosts "How Johnny Harris Makes Maps" (2022). The Boone Loves Video GEOlayers masterclass instructor is credited as map animator for the Wall Street Journal, Johnny Harris and other news outlets — [aescripts](https://aescripts.com/learn/how-johnny-harris-makes-maps); [Boone Loves Video](https://boonelovesvideo.teachable.com/p/geolayers-3-war) (summary)
- For a Harris-style shipping-route map, a forum answer suggests uploading the routes to MapTiler, styling them there, and loading the style into GEOlayers via "Add MapComp" — [r/AfterEffects mirror](https://redlib.astrial.org/r/AfterEffects/comments/1ko6c10/how_can_i_achieve_this_map_style_on_geolayers) (summary)
- Texture (third-party recreations, not his team): most of his graphics and photos carry textured overlays, film burns, light leaks, noise and grain. The look is read as an analog-scrapbook homage, and some clips use a film-like aspect ratio — [Motion Array tutorial](https://motionarray.com/learn/premiere-pro/edit-documentary-in-premiere-pro/) (summary, page 403); [RNDR newsletter](https://rndr.beehiiv.com/p/5-visuals-next-video-ead0) (summary)
- Scale: a cycle of about 4 months from idea to release, and a 188-page research doc for one video — [podwise episode summary](https://podwise.ai/episodes/2768274). Team size is reported as 17 by one source and "over 20" by another; the sources conflict — [Publish Press](https://news.thepublishpress.com/p/how-johnny-harris-is-reimagining-the-travel-show); [journalism.co.uk](https://www.journalism.co.uk/youtube-content-creator-johnny-harris-shows-how-independent-journalism-can-thrive/) (summary)

**RealLifeLore**
- An aescripts page says the channel (7M subscribers) "uses GEOlayers to do all their map animations", and its credits list MapTiler, OpenStreetMap contributors and GEOlayers — [aescripts](https://aescripts.com/learn/why-china-is-shrinking-very-fast) (summary, page 403). I found no evidence that the channel uses Google Earth Studio.

**Vox**
- Each video is owned end to end by one person, from pitch to publication. Interviews are mostly avoided in favour of visual narrative. One account says publishing takes "two to three weeks max" — [Nieman Lab](https://www.niemanlab.org/?p=124626); [Storybench](https://www.storybench.org/?p=21229) (summary)
- A Vox art director says the design work starts early in scripting, and that maps are among the most tedious graphics to make — [Storybench](https://www.storybench.org/?p=21229) (summary)
- Vox animator job postings require After Effects, Photoshop and Illustrator, with Premiere familiarity, plus "deep familiarity with Vox's video voice and style" — [Vox Media job listing](https://remotivated.com/jobs/animator-motion-designer-unexplainable-part-time-at-vox-media)
- Google published a case study on Vox using Earth Studio — [Google Earth blog, Medium](https://medium.com/google-earth/how-vox-video-uses-earth-studio-for-dynamic-visual-storytelling-703fc871766e) (could not fetch, 403)
- Vox web typography is Balto, Harriet and Alright Sans — [Fonts In Use](https://www.fontsinuse.com/uses/6828/vox-website). An unofficial reconstruction lists yellow #fff200, ink #131313, and Balto + Harriet + Roboto Mono — [shadcn.io DESIGN.md](https://www.shadcn.io/design/vox/raw) (unofficial)

**Kurzgesagt**
- Five phases: research (with a public sourcesheet), script ("about a dozen drafts"), illustration (sketch the visual metaphors first, then vector or pixel art and infographics), voiceover and animation (the narrator's VO sets the timing for the animators), and custom music by Epic Mountain. The style is 2D flat animation combined with 3D elements — [Kurzgesagt, Our video process](https://kurzgesagt.org/youtube/)
- About 1,200 hours per video, with 2–3 illustrators spending 8–12 weeks on illustration. After Effects is the main animation tool, with Cinema 4D added more recently. The VO is recorded on a Neumann TLM 103 into Pro Tools — [How to Make a Kurzgesagt Video in 1200 Hours](https://glasp.co/youtube/uFk0mgljtns) (summary)
- Their Skillshare class uses Illustrator assets animated in After Effects at 60 fps — [Skillshare, Motion Graphics with Kurzgesagt](https://www.skillshare.com/en/classes/Motion-Graphics-with-Kurzgesagt-%E2%80%93-Part-1/631970755) (summary)

**PolyMatter, Wendover / Half as Interesting, Economics Explained, B1M, Neo, Business Casual**
- PolyMatter's creator (Evan) teaches "Make Animated YouTube Videos" on Skillshare. It covers making the graphics, animating them in a video editor, then VO, music and upload — [Skillshare](https://www.skillshare.com/classes/How-to-Make-an-Animated-YouTube-Video/1143408374) (summary; the lesson list and software could not be fetched, 403)
- Sam Denby (Wendover) has said his weakness in editing software and motion graphics was one reason he built a team and spun off Half as Interesting (launched 26 Aug 2017) — [summify, Oxford Union interview](https://summify.io/discover/wendover-productions-sam-denby-interview-at-the-oxford-union-_q8k3q); [Wikipedia: Sam Denby](https://wikipedia.com/wiki/Sam_Denby) (summary)

**Bloomberg Originals**
- Brands itself as "cinematic, data-led shows". Motion designer postings stress "a consistent visual style across videos, aligned with existing brand and editorial standards" and "editorial design" — [Bloomberg Originals](https://prod.cm.bloomberg.com/live/originals); [Bloomberg job post](https://womentech.net/job/bloomberg/sydney-nsw/motion-graphics-artist-bloomberg-originals-studio-sydney) (summary)
- For one Bloomberg doc, a studio built a motion design system "from abstract shapes, paired with 1970s and 80s archival footage" — [Stash / search summary](https://stashmedia.tv/bloomberg-businessweek-why-america-matter-national-security) (summary). A Maxon/Cinema 4D case study covers Bloomberg finance visuals — [Maxon](https://www.maxon.net/es/article/who-says-finance-cant-be-visually-interesting) (not fetched)

**Code-based precedents**
- 3Blue1Brown animates with code (Manim, Python) — [3Blue1Brown Substack](https://3blue1brown.substack.com/p/how-i-animate-3blue1brown)
- One creator made a whole explainer YouTube video in React and wrote up the process — [HackerNoon](https://hackernoon.com/how-i-made-a-youtube-video-with-react)

### Inferences
- The shared grammar across Harris, RealLifeLore, Vox and WSJ comes from one toolchain: a minimal, label-free base map, a bright single-colour highlight on the subject, labels anchored in 3D, and a camera that flies between geographic states. All of it can be expressed in code as camera keyframes (lat, lon, zoom, bearing, pitch) plus GeoJSON layers. MapLibre GL can render that (section 4).
- Kurzgesagt's "VO sets timing" rule maps directly onto an automated pipeline: generate the VO first, get word timestamps, then place every visual beat on those timestamps.
- Bloomberg's "consistent house system" is the cheapest thing to automate: one palette, one type stack, one set of motion curves, applied to every scene by a template.

### Gaps
- I found no primary behind-the-scenes source for PolyMatter's software, Wendover's animators and tools, Economics Explained, The B1M, Neo or Business Casual. Search turned up only freelancer ads and aggregator pages. Their tools are unknown and should not be asserted.
- I could not read Vox's Earth Studio case study (403).

## 2. Measurable pacing: shot length, cuts per minute, text duration, animation timing

### Takeaway
No academic study gives a documentary-specific cut rate. The best concrete data is a 2026 frame-by-frame measurement of narrated YouTube documentaries. Fast channels change picture 13–15 times a minute (median shot 4.1–5.0 s), the cold open runs about 19 changes a minute, the pace decays toward the end, and a slow "archival dissolve" style runs about 2 a minute (median 29 s). For motion, UI design systems give defensible numbers: entrances of roughly 150–400 ms with decelerating curves, and up to 700 ms for large or background moves. For text, the Netflix subtitle guidance gives 17 characters per second, a minimum of 5/6 s and a maximum of 7 s.

### Cited Findings
- Modern feature-film average shot length is about 4–6 s, down from 8–11 s in classical Hollywood — [Wikipedia: External rhythm](https://en.wikipedia.org/wiki/External_rhythm)
- Horror features have the fewest cuts (ASL 15.7 s); features only, not documentaries — [Stephen Follows](https://stephenfollows.com/many-shots-average-movie/) (summary)
- Cutting rate is better expressed as cuts per unit of time than as ASL. Two films can share an ASL and still differ stylistically, so compare distributions — [Widescreen Journal PDF](https://widescreenjournal.org/wp-content/uploads/2022/08/formatted-cutting-rates.pdf); [CFA with R](https://cfa-with-r.netlify.app/editingii) (summary)
- A 2026 frame-by-frame measurement of narrated YouTube documentaries (84 min of footage). The author sells an editing tool, so treat this as anecdotal, but the method is described — [Umbrella Creators](https://umbrellacreators.com/blog/youtube-video-cut-pacing-data):
  - Philip Thompson (33:29 video): about 14.7 cuts/min after correction (12.8 detected; 10.4 counting only full-frame changes). Median shot 4.1 s; p25 2.6 s, p75 6.2 s; min 0.6 s, max 22.6 s.
  - The Interpreter: 12.9–13.6 cuts/min, median 4.3–5.0 s, p25 2.4 s, p75 6.0–6.6 s, with 2–7 shots over 10 s in every 10 minutes. 100% hard cuts.
  - Librarian: 2.16 cuts/min, median 29.4 s. 95.5% are about 2 s cross-dissolves.
  - Pace by section (Philip Thompson): cold open about 19/min, minutes 0–10 at 14.5, 10–25 at 12.5, 25–30 at 10.8, closing 8.2.
  - Transition mix (Philip Thompson): about 33% hard cuts, 36% dips to black (about 0.8 s), 28% cross-dissolves (about 0.75 s), 2.6% white flashes.
  - Method: scene-change detection, then hand review. The detector caught 83% of changes with 95% precision. An automatic classifier wrongly called 48% of transitions dissolves; frame-by-frame checking showed they were hard cuts.
- Product launch videos (1,952 films): median shot about 3.5 s, roughly 16 cuts/min. A different genre, for comparison only — [Refs.video](https://refs.video/average-launch-video)
- In Johnny Harris's own map example, the zoom-in takes about 7 s and is followed by a 4 s hold — [How I Make My Maps](https://rosetta.to/u/johnnyharris/how-i-make-my-maps)
- IBM Carbon motion durations: 70 ms (fast-01), 110 ms (fast-02, fades), 150 ms (moderate-01, short moves), 240 ms (moderate-02, expansion/toast), 400 ms (slow-01, large expansion), 700 ms (slow-02, background dimming) — [Carbon Design System, Motion](https://carbondesignsystem.com/elements/motion/overview/)
- Carbon easing: productive standard cubic-bezier(0.2,0,0.38,0.9); expressive standard (0.4,0.14,0.3,1); entrance (0,0,0.38,0.9) / expressive (0,0,0.3,1); exit (0.2,0,1,0.9) / expressive (0.4,0.14,1,1). "Expressive" is for significant moments; exit easing accelerates out — [Carbon](https://carbondesignsystem.com/elements/motion/overview/)
- Material 3 tokens run from Short1 (50 ms) to ExtraLong4 (1000 ms). Use emphasized for elements moving within the screen and emphasized-decelerate for elements entering. Sources disagree on the emphasized curve values: (0.05,0.7,0.1,1.0) in one listing versus (0.2,0,0,1) in another — [Material token listing](https://matraic.github.io/m3e/styles/motion.html); [Compose rule](https://skill-wiki.github.io/atom/android-compose/rule-motion-easing-tokens); [bevy_material_ui](https://docs.rs/crate/bevy_material_ui/latest/source/src/motion.rs) (summary)
- Practitioner tip: set the deceleration influence to 80–90% for a "snappy launch and smooth settle" — [claudemarket animation-principles](https://www.claudemarket.ai/skills/iart-ai/motion-design-skills/animation-principles) (summary; one practitioner)
- Text duration (Netflix subtitle guidance): minimum 5/6 s per event (20 frames at 24 fps), maximum 7 s. Reading speed is 17 cps for adult programmes in many languages (Hindi 22 cps). The English figure is contested: 20 cps per one third-party checker — [Netflix Timed Text General Requirements](https://backlothelp.netflix.com/hc/en-us/articles/215758617); [Netflix Dutch guide](https://backlothelp.netflix.com/hc/en-us/articles/215350158-Dutch-Timed-Text-Style-Guide); [Hindi guide](https://backlothelp.netflix.com/hc/en-us/articles/115003196707); [bookwriter checker](https://www.bookwriter.vip/subtitle-reading-speed-checker)
- For charts in video, introduce elements gradually, "perhaps one chart segment at a time or one line of a graph per second" — [onlinejournalismblog / search summary](https://onlinejournalismblog.com/2026/06/23/showing-charts-on-video-here-are-two-essential-techniques-to-make-them-effective/) (summary)

### Inferences
- A defensible target for a fast economics explainer is a new visual state every 3–5 s (12–15 changes/min). A visual state can be a cut or a significant in-frame change such as a new label, a highlight or a camera move. Run the first minute at about 18–20/min and let the pace relax to about 8–10/min in the closing section. Allow some 10–20 s holds on maps or charts (a few per 10 minutes) as "breathing" shots.
- Default motion timing: 0.3–0.5 s (9–15 frames at 30 fps) for entrances with a decelerate curve, 0.2–0.3 s for exits with an accelerate curve, 0.7–1.0 s for large camera or background moves, and 4–8 s for map flights, per Harris's 7 s example.
- On-screen text: keep each text item up for at least max(1.5 s, characters ÷ 15 cps), and never less than 5/6 s. The 15 cps is a conservative choice, because the viewer is also listening to VO and watching motion. Cap single cards at about 7 s unless they are being read along with the VO.
- Measure your own reference set rather than trusting averages. PySceneDetect or ffmpeg scene detection on 5–10 videos per target channel, plus manual review, reproduces the Umbrella method. That source also showed automatic transition classifiers are unreliable.

### Gaps
- No peer-reviewed cuts-per-minute data exists specifically for Economics Explained, PolyMatter, Wendover and the other named channels. They need to be measured directly.
- I found no published source for professional motion designers' standard entrance durations in seconds. The UI design-system values above are the best citable proxies.

## 3. The "cinematic" look, and what separates amateur from professional

### Takeaway
The cinematic look is restraint applied consistently: subtle grain, a light vignette, gentle warmth rather than a heavy teal-orange cast, slow eased camera moves on stills, a few film-texture overlays (Harris), and above all one palette, one type system and one motion language across the whole video. Amateur work animates everything at once, mixes easing styles and decorates. Professional work uses motion for hierarchy and meaning.

### Cited Findings
- Grain should be "noticed only on close inspection". Example settings: Resolve grain opacity about 0.3–0.5 for subtle results (1.0 is intense); a CLI tool defaults to 0.125 on a 0–1 scale; finer grain for a 35 mm look, coarser for 8 mm — [yelzkizi guide](https://yelzkizi.org/?p=33514); [hance CLI effects](https://hance.pages.dev/docs/cli/effects/); [Magic Bullet Film manual](https://help.maxon.net/rg/en-us/Content/html/03-Film-overview-slider-controls.html) (summary)
- Vignette should be subtle enough to read as a lens property: a CLI default of 0.25 on a 0–1 scale, or Lumetri at about −0.3. Halation (a warm glow around highlights) has a default strength of 0.25 and is limited to highlights — [Darkroom guide](https://darkroom.co/help/guide/vintage-film); [hance CLI](https://hance.pages.dev/docs/cli/effects/) (summary)
- Teal-and-orange "can feel generic if overapplied". Order matters: grain applied before a contrast change can clip — [Strayspark film look](https://www.strayspark.studio/blog/blender-film-look-halation-grain-gate-weave) (summary)
- Ken Burns: duration controls speed (longer clip, slower move), ease in and out by default, used sparingly "so the motion doesn't draw attention to itself". It works best on high-resolution stills. Resolve's default is a pull-back; swap it to a push-in and slow it until it is subtle. Vary the moves to avoid monotony — [Larry Jordan](https://larryjordan.com/articles/final-cut-pro-x-create-a-ken-burns-effect/); [Resolve Dynamic Zoom summary](https://recapio.com/digest/how-to-do-a-ken-burns-effect-in-davinci-resolve-using-the-dynamic-zoom-tool-by-learning-media-skills); [Adobe](https://helpx.adobe.com/bg/premiere-pro/how-to/ken-burns-effect.html) (summary)
- 2.5D parallax: separate the photo into depth layers (or use a depth map) and move them at different rates. Photos with a clear foreground/background split work best. A shader UV-displacement approach driven by a MiDaS depth map is documented — [Alan Zucconi, Facebook 3D photos](https://www.alanzucconi.com/2019/01/01/facebook-3d-photos-2/); [WebGPU Unleashed, fake 3D](https://shi-yan.github.io/webgpuunleashed/2D_Techniques/implementing_fake_3d.html); [Tuts+ camera move with parallax](https://photography.tutsplus.com/tutorials/create-a-realistic-camera-move-with-parallax--ae-453)
- Johnny Harris texture stack: textured overlays, film burns, light leaks, noise and grain on most graphics and photos — [Motion Array](https://motionarray.com/learn/premiere-pro/edit-documentary-in-premiere-pro/) (summary)
- Bloomberg's design is described as using "smart imagery rather than over-the-top, ostentatious design", with "little attempt ... to make the imagery suggest it's real (3D effects or beveled edges)" — [NewscastStudio 2011](https://www.newscaststudio.com/2011/06/10/bloomberg-charts-an-hd-course-using-smart-imagery-to-deliver-real-time-data/?og=1); [NewscastStudio 2024](https://www.newscaststudio.com/2024/06/14/the-close-new-set-graphics-2024/) (summary)
- Hierarchy in motion comes from scale, contrast, timing and placement. "When every element animates simultaneously, the viewer cannot focus on any of them." Keep directionality and easing uniform across a project, since random mixing reads as unprofessional. "Amateurs add motion everywhere because they can; professionals add motion only where it serves the message" — [cursa, 12 motion principles](https://cursa.app/en/article/animating-for-impact-12-motion-design-principles-to-make-any-video-animation-feel-professional); [designer-daily](https://www.designer-daily.com/motion-graphics-that-actually-communicate-lessons-from-explainer-videos-213110) (industry commentary, summary)
- Small touches such as overshoot and lagging shadows separate considered work from amateur work — [autonolab](https://blog.autonolab.com/blog/2025-09-13-motion-graphics-adding-professional-polish/) (summary)
- Palette: a 60-30-10 split (60% neutral background, 30% secondary, 10% accent), with every colour given a consistent role — [LottieFiles, colour for motion design](https://lottiefiles.com/blog/tips-and-tutorials/color-theory-for-motion-design); [Anthony Hobday](https://anthonyhobday.com/sideprojects/quickstart/colour.html) (summary)
- Kurzgesagt style: "vibrant and fun vector illustrations", flat 2D with 3D elements — [Kurzgesagt](https://kurzgesagt.org/youtube/)

### Inferences
- How to automate this in the existing HTML-to-ffmpeg pipeline (not verified as specific recipes in this research):
  - Grain: animated per-frame noise in a canvas or WebGL overlay with soft-light/overlay blending at low opacity, re-seeded every frame. Alternatively ffmpeg's `noise` filter with temporal flags.
  - Vignette: a CSS radial-gradient overlay or ffmpeg's `vignette` filter.
  - Grade: a single 3D LUT through ffmpeg `lut3d` on all footage, so archive, stock and render match.
  - Paper texture: one public-domain or self-made paper scan multiplied over the map and graphics layers.
- Ken Burns done well: scale change of only a few percent over the shot, ease in and out, alternating direction (push, pull, lateral), and an anchor on the subject (a face or a building) rather than the image centre. Better still, use depth-layer parallax (section 6).
- Consistency is a code problem, not a taste problem: define tokens once (palette, fonts, curves, durations, safe margins) and have every scene template read them.

### Gaps
- No primary source gives exact grade, LUT or grain settings used by any of the named channels.
- I found no source on aspect-ratio choices (2.39:1 letterbox inserts, for example) beyond the anecdotal "film-feel aspect ratio" note about Harris.
- No reliable source on Kurzgesagt-specific colour rules (gradients, long shadows) was found.

## 4. Maps: how pros animate them, and free programmatic equivalents

### Takeaway
The pros fly a GEOlayers camera over a stripped-down Mapbox or MapTiler style with Natural Earth country shapes, with Google Earth Studio for photoreal 3D. The free, automatable equivalent is MapLibre GL JS, which now has a time-freeze API (`setNow`) designed for frame-by-frame video export. Combine it with public-domain Natural Earth vectors and attribution-licensed open terrain (AWS Terrain Tiles). For imagery, be careful: Esri World Imagery is not meant for export; EOX Sentinel-2 cloudless is CC BY 4.0 only for the 2016 layer (later years are CC BY-NC-SA); and Google Earth Studio allows monetized YouTube with on-screen attribution but cannot be scripted headlessly.

### Cited Findings
- Pro workflow: GEOlayers camera keys (lat, lon, zoom, bearing, pitch), Natural Earth shapes, a styled Mapbox base, and 3D-anchored labels — [Johnny Harris](https://rosetta.to/u/johnnyharris/how-i-make-my-maps)
- MapLibre GL JS v5.10.0 added a time control API (`setNow`, `restoreNow`, `isTimeFrozen`) "for deterministic rendering, enabling frame-by-frame video export and deterministic testing". When frozen, `now()` returns the frozen timestamp — [newreleases v5.10.0](https://newreleases.io/project/github/maplibre/maplibre-gl-js/release/v5.10.0); [MapLibre API: now](https://maplibre.org/maplibre-gl-js/docs/API/functions/now/); [MapTiler restoreNow](https://docs.maptiler.com/sdk-js/api-reference/functions/restoreNow/)
- A community plugin, maplibre-gl-video-export, reads the WebGL canvas at exact intervals, outputs WebM/MP4, and auto-detects terrain — [GitHub](https://github.com/bjperson/maplibre-gl-video-export) (summary)
- Mapbox documents a pattern for saving a frame on each GL render for cinematic route animations — [Mapbox blog](https://mapbox.com/blog/building-cinematic-route-animations-with-mapboxgl)
- Remotion's MapLibre guide recommends single concurrency for WebGL-heavy map renders. A maplibre-example repo shows deterministic map animation — [Remotion maps docs](https://www.remotion.dev/docs/maps)
- MapLibre v6 is ESM-only and requires WebGL. Globe+terrain camera bugs were still being fixed in prereleases — [malagis](https://geo.malagis.com/maplibre-gl-js-v6-mandatory-webgl-and-esm-only.html); [v6.0.0-13](https://newreleases.io/project/github/maplibre/maplibre-gl-js/release/v6.0.0-13) (summary)
- Mapbox pricing: 50,000 GL JS map loads per month are free, then $5 per 1,000. Static Images and Raster Tiles have separate free allowances (third-party figures, not confirmed) — [Mapbox pricing](https://www.mapbox.com/pricing) (summary). Harris says Mapbox Studio is free for non-commercial purposes — [Johnny Harris](https://rosetta.to/u/johnnyharris/how-i-make-my-maps)
- Natural Earth: all raster and vector data are public domain. No permission is needed and credit is optional. Some sub-datasets have third-party origins, so check the readme — [Wikipedia: Natural Earth](https://en.wikipedia.org/wiki/Natural_Earth); [NE terms readme](https://public.data.npolar.no/quantarctica/Quantarctica/Basemap/World/1st_ReadMe_NE_50m_Countries_Terms%20of%20Use%20Natural%20Earth.htm) (summary)
- AWS Terrain Tiles (Mapzen Terrarium PNG at `s3://elevation-tiles-prod/terrarium/{z}/{x}/{y}.png`) are public with `--no-sign-request`. Attribution to upstream sources is required (USGS SRTM/GMTED/3DEP and others) — [AWS Registry](https://registry.opendata.aws/terrain-tiles); [Joerd attribution](https://github.com/tilezen/joerd/blob/master/docs/attribution.md)
- EOX Sentinel-2 cloudless: the 2016 layer is CC BY 4.0 ("Contains modified Copernicus Sentinel data 2016 & 2017"). The 2018–2025 layers are CC BY-NC-SA 4.0. Commercial use of newer years needs the EOX commercial licence — [EOX 2018](https://eox.at/2019/02/sentinel-2-cloudless-2018/); [EOX licence](https://cloudless.eox.at/license-non-commercial); [EOX 2023](https://eox.at/2024/08/sentinel-2-cloudless-2023/)
- Esri World Imagery is "not intended to be used to export tiles for offline" use. A separate "World Imagery (for Export)" layer exists for ArcGIS apps. Attribution is "Esri, Maxar, Earthstar Geographics, and the GIS User Community", plus "Powered by Esri". It is governed by the Esri Master License Agreement — [ArcGIS World Imagery](https://goto.arcgis.com/maps/World_Imagery); [Esri basemap attribution](https://Developers.arcgis.com/documentation/mapping-apis-and-services/deployment/basemap-attribution/)
- Google Earth / Earth Studio on YouTube: "you don't need to request permission, even if your work is monetized". Documentaries are allowed; promotional films are not. Attribution must not be removed, obscured or cropped. You must not "significantly alter" the imagery without clear context, and outputs must not be used to reconstruct 3D models — [Google Geo Guidelines](https://about.google/brand-resource-center/products-and-services/geo-guidelines/)
- Earth Studio watermarks attribution onto every rendered frame (placement can be moved) and can export camera data to After Effects — [Earth Studio attribution docs](https://earth.google.com/studio/docs/attribution/); [Earth Studio FAQ](https://www.google.com/earth/studio/faq/)
- Vox's art director called maps among the most tedious graphics to produce — [Storybench](https://www.storybench.org/?p=21229) (summary)

### Inferences
- Recommended free map stack:
  1. MapLibre GL JS 5.x (pinned, before the v6 ESM change, or migrated deliberately), with `map.setNow(t)` per frame and wait for the `idle` event before screenshotting.
  2. Vector base: self-styled from OpenStreetMap-derived tiles or Natural Earth GeoJSON, built Harris-style with no labels, flat water colour, muted land, and one accent fill.
  3. Terrain: AWS Terrarium tiles as a `raster-dem` source, with hillshade for relief and pitch for 3D.
  4. Imagery: Sentinel-2 cloudless 2016 (CC BY), with the credit on screen. Avoid Esri World Imagery tile scraping.
  5. Overlays: route lines with animated line-progress, choropleths from GeoJSON joins, and labels as HTML or SDF text.
- deck.gl (WebGL layers such as arcs, trips and hexbins) and Blender GIS are possible additions, but their licences and determinism were not verified here.
- Google Earth Studio is the legal route to photoreal 3D cities for monetized documentaries (with attribution), but it is a browser GUI. It would be a manual or occasional step, not part of the headless pipeline.

### Gaps
- I could not confirm Mapbox's terms for rendering its styles into video (offline/caching and export clauses). Treat Mapbox as risky for commercial automated rendering until the ToS has been read.
- I did not verify NASA Blue Marble / Black Marble licensing for basemaps, though NASA imagery is generally not copyrighted (section 6).
- I did not verify the deck.gl licence or its frame-determinism support.

## 5. Charts and data-viz animation, code libraries and their licences, deterministic frame rendering

### Takeaway
Broadcast and explainer charts work by simplification: 3–5 items, one accent colour on grey, a headline that states the finding, direct labels, and motion used to point (wipe, reveal, highlight, zoom, counter, timelapse, annotation). For free code tools, GSAP (all plugins free since 2025), D3, Motion Canvas and Revideo (both MIT) and Manim (MIT) are free. Remotion is free only for individuals or teams of up to 3, and automated pipelines at larger organizations need a paid plan. Theatre.js core is Apache 2.0. Determinism in headless Chromium comes from virtualizing time (rAF, timers, Date and performance.now), as timecut/timesnap and others do. CSS animations need extra handling.

### Cited Findings
- Simplify: rankings at 3 or 5 items ("a top ten is too much for video"); a pie at 2 slices (focus vs "the rest"); the focus in a strong colour and the rest "grey or pale blue"; a story-telling title ("Crime has dropped 10% in the last three years"); direct labels instead of a legend; cut anything the narration or a later animation will supply — [Online Journalism Blog, Jun 2026](https://onlinejournalismblog.com/2026/06/23/showing-charts-on-video-here-are-two-essential-techniques-to-make-them-effective/)
- Motion vocabulary: zoom (into the focus, or out for context), staged reveal tied to narration, left-to-right wipe for line charts, vertical wipe for bars, highlight or fade, removal (start complex and strip back), scroll or pan for scale, counter for single numbers, annotation (arrow or circle), timelapse (bar chart races, works for maps), presenter interaction (Hans Rosling) — [same](https://onlinejournalismblog.com/2026/06/23/showing-charts-on-video-here-are-two-essential-techniques-to-make-them-effective/)
- "Dramatic easing" on a line chart can invent volatility that isn't in the data — [advids](https://advids.co/insights/visualizing-data-accurately-best-practices-for-graphs-charts-and-infographics-in-motion) (summary)
- Flourish has a line-chart race template; Infogram offers per-line animation — [Flourish](https://flourish.studio/blog/animated-charts/); [Infogram](https://infogram.com/blog/make-line-charts-more-engaging-with-custom-animations) (summary)
- GSAP: Webflow made it "100% free", including the former Club plugins (SplitText, MorphSVG and others). Commercial use is covered by the standard licence (dated 30 Apr 2025). The restriction is that it cannot be used in "Competitive Products", meaning visual no-code animation builders that compete with Webflow. The npm package ships all plugins with no token — [Webflow blog](https://webflow.com/blog/gsap-becomes-free); [GSAP standard license](https://gsap.com/community/standard-license/); [GSAP 3.13](https://gsap.com/blog/3-13/)
- Remotion: the free licence covers individuals (personal or commercial use), teams or organizations "with up to 3 people", and non-profits. Larger organizations pay: "Remotion for Creators" is $25/month per person writing Remotion code, and "Remotion for Automators" ("automated video pipelines") is $0.01/render with a $100/month minimum. "If you are eligible for the Free License, you can also run an automation." Functionality is the same in the free and paid versions — [Remotion License FAQ](https://www.remotion.dev/docs/license/faq); [Remotion terms](https://www.remotion.dev/terms)
- Revideo: MIT. A fork of Motion Canvas with headless `renderVideo()`, parallel rendering across workers, `<Video/>`/`<Audio/>` with frame-accurate sync, and ffmpeg-based video seeking. No releases are listed and there is no archived notice — [GitHub redotvideo/revideo](https://github.com/redotvideo/revideo); [bestofjs](https://bestofjs.org/projects/revideo) (summary)
- Motion Canvas: MIT; TypeScript generator-based animation with a live-preview editor. Rendering needs the UI button, which is why Revideo forked it. A GPL-switch discussion existed but reads as a proposal. One unverified user comment says the site returned NXDOMAIN and the repo looks stale — [AlternativeTo](https://alternativeto.net/software/motion-canvas/about); [GitHub discussion #1015](https://github.com/orgs/motion-canvas/discussions/1015); [libhunt](https://www.libhunt.com/r/motion-canvas); [Motion Canvas rendering docs](https://motioncanvas.io/docs/rendering/video) (summary)
- Manim Community: double-licensed MIT (3b1b LLC and the Manim Community Developers). Rendering needs FFmpeg, and LaTeX for maths. PyPI version 0.22.1 — [GitHub ManimCommunity](https://github.com/ManimCommunity/manim); [PyPI](https://pypi.org/project/manim)
- Theatre.js: `@theatre/core` is Apache 2.0, `@theatre/studio` (the editor) is AGPL-3.0, and only core ships in the bundle. Development moved to a private repo, but "terms and license will remain OSS" — [GitHub theatre-js](https://github.com/theatre-js/theatre); [npm @theatre/studio](https://npmjs.com/package/@theatre/studio) (summary)
- Determinism in headless Chrome:
  - timecut/timesnap override JS time functions and video playback, snapshot each frame, and pipe to ffmpeg. They "only overwrite JavaScript functions and video playback, so pages where changes occur via ... CSS transitions/animations will likely not render as intended" — [GitHub tungs/timecut](https://github.com/tungs/timecut)
  - Overcrank queues rAF callbacks and virtualizes setTimeout, setInterval, Date and performance.now — [GitHub upspawn/overcrank](https://github.com/upspawn/overcrank)
  - Replit's engine loops: advance clock, fire callbacks, capture, repeat — [Replit blog via reader](https://hn.jakechampion.name/reader/https://blog.replit.com/browsers-dont-want-to-be-cameras)
  - CDP HeadlessExperimental.beginFrame gives compositor-level control, but only in chrome-headless-shell (not `--headless=new`), so its long-term risk is moderate to high — [puppeteer-capture README](https://cdn.jsdelivr.net/npm/puppeteer-capture@1.58.0/README.md); [Chromium headless-dev](https://groups.google.com/a/chromium.org/g/headless-dev/c/s8ttGCh8jzM) (summary)
  - Chromium has discussed frame-precise CSS animation capture — [blink-dev thread](https://groups.google.com/a/chromium.org/g/blink-dev/c/p1sil0_wqEU) (not read in full)

### Inferences
- For the existing frame-by-frame HTML pipeline, the most robust pattern is a pure function of time. Each frame calls `render(t)`, which sets every property explicitly: GSAP timelines paused with `tl.seek(t)` or `progress()`, D3 with explicit interpolators and `d3-ease` evaluated at t rather than `d3.transition`, MapLibre with `setNow(t)` and a wait for `idle`, and CSS animations paused and driven through the Web Animations API `currentTime`. Then screenshot. This avoids depending on virtual-time hacks.
- Licence guidance for this project: GSAP, D3, MapLibre, Manim, Motion Canvas, Revideo and Theatre.js core are all usable at no cost. Remotion is acceptable only while the business has 3 or fewer people; it becomes a paid "Automators" case if the company grows. GSAP is fine for rendering videos but must not be used to build a no-code animation builder product.
- Chart templates to build: line wipe with an end-point label and annotation callout; bar ranking (top 5) with an accent bar; animated counter; unit or icon chart (dots filling to a percentage); before/after split; bar or line race for time series; choropleth timelapse.

### Gaps
- I did not verify the D3 or deck.gl licence text (generally believed to be ISC and MIT), or Real-ESRGAN's licence (generally believed BSD-3). Check each repo's LICENSE before relying on them.
- I found no source describing how PolyMatter or Economics Explained build their charts.

## 6. Archive photos and footage: pro sources, free legal sources usable automatically, and image techniques

### Takeaway
Free on-subject imagery that can be retrieved by API: Wikimedia Commons (licence in `extmetadata`, multi-licence files need review), the Library of Congress (keyless JSON API plus the "Free to Use and Reuse" sets), NASA (not copyrighted except logos and third-party items), Prelinger and Internet Archive films (about 65% public domain, licence set per item, user bears the risk, audio may differ), Openverse (licence filters including cc0 and pdm), and Pexels/Pixabay for generic b-roll. Those last two cover copyright only, not people, brands or buildings, and forbid misleading use. For processing, BiRefNet (MIT) and rembg (MIT, per a secondary source) remove backgrounds. Depth Anything V2 Small (Apache 2.0) is the only commercially usable checkpoint for 2.5D parallax; Base and Large are CC BY-NC. Avoid BRIA RMBG-2.0 (CC BY-NC).

### Cited Findings
- Wikimedia Commons: `action=query&prop=imageinfo&iiprop=extmetadata` returns LicenseShortName, LicenseUrl, UsageTerms, Artist and a Copyrighted flag. Values "are currently unreliable" for multi-licensed images, and much licence and author metadata has historically not been machine-readable — [MediaWiki Extension:CommonsMetadata](https://www.mediawiki.org/wiki/Extension:CommonsMetadata/en); [Commons:Machine-readable data](https://c.enwp.org/wiki/Commons:MRD); [Openverse Commons provider](https://make.wordpress.org/openverse/handbook/openverse-catalog/provider-api-wikimedia-commons/)
- Library of Congress: the loc.gov JSON API needs no key (`?fo=json`), and queries over 100,000 results are too large. The "Free to Use and Reuse" sets are public domain, have no known copyright, or are cleared, and a packaged dataset covers 2,610 curated items. Per-item rights statements still apply — [LoC Free-to-use data package](https://data.labs.loc.gov/free-to-use/README.html); [loc.gov APIs](https://loc.gov/apis); [LoC JSON API guide](https://libraryofcongress.github.io/data-exploration/loc.gov%20JSON%20API/LOC.gov%20JSON%20API.html)
- NASA: its images, audio and video are generally not subject to US copyright. The insignia, logotype and seal are not public domain and need permission. Third-party content on NASA sites is not public domain. Commercial use of identifiable people may raise privacy or publicity rights — [NASA Images and Media Usage Guidelines](https://nasa.gov/nasa-brand-center/images-and-media); [NASA logo use](https://www.nasa.gov/nasa-brand-center/nasa-logo-use/)
- Prelinger Archives: about 65% public domain (6,600 to over 9,000 films depending on the source). Reuse follows the CC licence shown on each item page. No notification is needed; the suggested credit is "Archival footage supplied by Internet Archive (at archive.org)". The Archive gives no written licences, so "the user assumes all risk". A film may be public domain while its soundtrack is not — [Internet Archive Help: Prelinger](https://help.archive.org/help/prelinger-archive/); [Wikipedia: Prelinger Archives](https://en.wikipedia.org/wiki/Prelinger_Archives); [Desktop Documentaries](https://www.desktop-documentaries.com/archive-footage-rights-prelinger-archives.html)
- Getty licensing offers indemnification, which is the paid alternative pros use — [Desktop Documentaries](https://www.desktop-documentaries.com/archive-footage-rights-prelinger-archives.html)
- Pexels: the licence covers copyright only and excludes privacy and similar rights for identifiable people, logos, brands, buildings and organisations. Personal and commercial use is free without attribution — [Pexels ToS](https://pexels.com/terms-of-service); [Pexels Help](https://help.pexels.com/hc/en-us/articles/360042295174-What-is-the-license-of-the-photos-and-videos-on-Pexels)
- Pixabay: prohibits depicting identifiable persons in an offensive, defamatory or similar way, and prohibits misleading or deceptive use. Consents are not warranted — [Pixabay licence summary](https://pixabay.com/en/service/license/)
- Openverse API: `license` filter values include cc0, pdm, by, by-sa and by-nc, and `license_type` includes commercial and modification. Third-party documentation; verify against api.openverse.org — [jentic Openverse](https://jentic.com/apis/openverse.org/openverse); [glama MCP openverse](https://glama.ai/mcp/servers/neno-is-ooo/mcp-openverse/tools/search_images) (summary)
- Background removal: BiRefNet is MIT ("free for commercial use") per third-party listings. rembg is "MIT" per a blog. BRIA RMBG-2.0 is CC BY-NC 4.0 and needs a commercial agreement — [vast.ai BiRefNet](https://vast.ai/model/birefnet); [Replicate BiRefNet](https://replicate.com/sprited/birefnet/readme); [ice-ice-bear blog](https://ice-ice-bear.github.io/posts/2026-04-15-birefnet/); [Bria RMBG-2.0 GitHub](https://github.com/Bria-AI/RMBG-2.0)
- Depth: Depth Anything V2 Small (~25M parameters) is Apache-2.0; Base, Large and Giant are CC-BY-NC-4.0 — [Depth Anything V2 README mirror](https://huggingface.co/spaces/Seraph19/depth/raw/1837edadc4b92dd35de58b86361f9be1fb20c4cf/README_Github.md); an ONNX Small build exists — [lensmera DAv2 small ONNX](https://huggingface.co/lensmera/lensmera-depth-dav2-small)
- 2.5D parallax from one photo needs only the photo and a per-pixel depth map; it can be rendered with a UV-displacement shader — [Alan Zucconi](https://www.alanzucconi.com/2019/01/01/facebook-3d-photos-2/); [WebGPU Unleashed](https://shi-yan.github.io/webgpuunleashed/2D_Techniques/implementing_fake_3d.html)

### Inferences
- Automated sourcing order for a topic (for example "Evergrande", "Suez Canal"):
  1. Wikimedia Commons search, keeping only files whose LicenseShortName is in an allow-list (PD, CC0, CC BY, CC BY-SA). Single-licence files only; store Artist and LicenseUrl for an on-screen credit.
  2. LoC JSON API for historical US images, keeping only rights statements of "no known restrictions" or public domain.
  3. NASA for space and Earth views, with logos masked or avoided.
  4. Internet Archive or Prelinger for period footage, with the audio stripped and the item-page licence stored.
  5. Pexels or Pixabay only for generic b-roll (cities, ports, money), never to depict a specific named person or company in a negative context.
- Processing chain:
  1. Real-ESRGAN (licence not verified here) or a Lanczos upscale for small archive scans.
  2. BiRefNet cut-out of the subject.
  3. Depth Anything V2 Small depth map.
  4. Three-layer or displacement parallax in WebGL with a slow eased dolly of a few percent.
  5. The shared LUT and grain from section 3, so mixed sources look like one film. Histogram or colour matching against a reference frame is an option, not verified here.
- Honesty rule: archive and real photos are labelled with source and date where it matters. Any AI-generated or reconstructed image is either avoided or explicitly labelled "illustration", never presented as a photo. Depth parallax is a camera effect, not content generation, so it is acceptable on real photos. Be cautious about fabricated hallucinated in-fill at the parallax edges.

### Gaps
- I did not confirm the Europeana, Flickr Commons, NARA catalog API, or Coverr licence terms. The National Archives (NARA) holds US federal works (generally public domain), but this research did not fetch its policy.
- Storyblocks and Artgrid are paid and out of scope. I found no evidence on which paid libraries the named channels use.
- The rembg licence is confirmed only by a secondary source.

## 7. Transitions and editing grammar, and how to code them

### Takeaway
Measured documentary channels mostly use hard cuts (100% for one fast channel, about 33% for another, which also uses about 0.8 s dips to black and 0.75 s dissolves). Stylized transitions such as whip pans and zoom-throughs are short (about 10 frames), symmetric around the cut, and sparing. Map-to-footage and zoom-through moves are camera continuations: the map zooms into a point and the next shot starts from a matching scale and direction. All of these can be coded as per-frame transforms plus directional blur.

### Cited Findings
- Measured mix: The Interpreter had 26 of 26 hard cuts. Philip Thompson had about 33% hard cuts, 36% dips to black (about 0.8 s), 28% cross-dissolves (about 0.75 s) and 2.6% white flashes. Librarian used 95.5% two-second cross-dissolves — [Umbrella Creators](https://umbrellacreators.com/blog/youtube-video-cut-pacing-data)
- Whip pan in After Effects: keyframe Tile/Offset over about 5 frames before and 5 after the cut (a 10-frame whip), with blur peaking mid-move and zero at the clip change — [Photofocus](https://photofocus.com/software/tutorials-software/easy-whip-swish-pan-in-after-effects/)
- Whip pan in Premiere: Directional Blur on an adjustment layer at 90°, blur length about 250 peaking at the cut — [tutvid](https://tutvid.com/premiere-pro/whip-pan-blurring-transition-effect-premiere-pro/). Another method overlaps about 10 frames, uses x-axis directional blur and fixes darkened edges with Levels — [PremiumBeat](https://www.premiumbeat.com/blog/create-whip-pan-using-built-effects-premiere-pro). A third uses blur length 50–100 plus Gaussian — [MiraCamp](https://miracamp.com/learn/premiere-pro/whip-transition)
- Keep the blur symmetric around the cut and match direction and brightness across both shots. Overuse looks gimmicky — [No Film School](https://nofilmschool.com/how-to-do-a-whip-pan); [PremiumBeat](https://www.premiumbeat.com/blog/create-whip-pan-using-built-effects-premiere-pro)
- Zoom transitions as a camera zoom: animate Transform, Corner Pin and Directional Blur together — [Premiere Bro](https://premierebro.squarespace.com/premiere-in-post/tag/Directional+Blur)
- Map-to-place pattern: Harris flies the GEOlayers camera to a searched place ("basra"), and Earth Studio camera data can be exported to After Effects for compositing — [Johnny Harris](https://rosetta.to/u/johnnyharris/how-i-make-my-maps); [Earth Studio](https://www.google.com/earth/studio/faq/)
- Chart grammar "zoom out to place in context" and "removal" (complex to simple) work as transitions between beats — [Online Journalism Blog](https://onlinejournalismblog.com/2026/06/23/showing-charts-on-video-here-are-two-essential-techniques-to-make-them-effective/)

### Inferences
- Coding recipes for the HTML/Chromium plus ffmpeg pipeline (inferred from the above; settings are starting points):
  - **Hard cut:** the default. Cut on VO sentence or clause boundaries using word timestamps.
  - **Dip to black:** 0.8 s total, 0.4 s out and 0.4 s in. Cross-dissolve 0.75 s. ffmpeg `xfade` (fade/fadeblack) can do both between rendered segments.
  - **Whip pan:** 10 frames at 30 fps. Translate the outgoing frame about 1 to 1.5 frame-widths with an ease-in over 5 frames, translate the incoming frame from the opposite side with an ease-out over 5 frames, and apply horizontal motion blur that peaks at the cut. Approximate the blur with an accumulation of 8–16 sub-frame samples, or a CSS/SVG blur on the moving axis only.
  - **Zoom-through:** scale the outgoing frame up toward a target point (for example 1.0 to 4.0 over 12–15 frames, ease-in) while the incoming frame scales from about 0.6 to 1.0 (ease-out), centred on the same screen point, with radial blur at the seam.
  - **Map-to-footage:** end the map flight at a pitch and zoom that match the first frame of the footage or photo (same horizon, same direction of motion), then do a 6–10 frame cross-dissolve or a masked reveal of the photo inside the highlighted country shape.
  - **Match cut:** pair shapes across beats (a country outline becomes a chart area; a coin becomes a pie chart) with a shared position and scale at the cut frame.
- Use stylized transitions at most about once per section or chapter. Hard cuts should carry most changes; the measured fast channels support this.

### Gaps
- I found no measured frequency of whip pans or zoom-throughs in the named explainer channels, and no primary editor interview describing their transition rules.
