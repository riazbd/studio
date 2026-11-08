# Automated, hand-made-looking thumbnails for a faceless economics/business explainer channel: free toolchain, design method, automatic selection (as of Nov 2026)

Scope note for the report writer: about 24 search/fetch calls. Licensing, the policy context and the evidence on judges/CTR prediction came out well sourced. Channel-specific design breakdowns (Economics Explained, Wendover, PolyMatter, Johnny Harris) were hard to find: no designer write-up turned up, and PolyMatter's Skillshare class page returned 403. Statements about what library X can do come from working knowledge of those libraries, not from pages fetched this session. They are marked as such under Inferences.

## 1. Composition techniques code can reproduce, and the free libraries for each

### Takeaway
Every compositing step (cut-out, outline/glow, maps, a single chart line, grading, text with stroke) can be done with free, commercially usable tools. The one real licensing trap is background removal: BRIA RMBG-2.0 is non-commercial, and it is now rembg's *default* model. Use BiRefNet weights (MIT) or older rembg models instead, and pass the model name explicitly.

### Cited Findings
- **rembg** is MIT-licensed. Its supported models are u2net, u2netp, silueta, isnet-general-use, u2net_human_seg, u2net_cloth_seg, isnet-anime and sam, plus a BiRefNet family (birefnet-general, -general-fp16, -general-lite, -portrait, -dis, -hrsod, -cod, -massive). **The default is now `bria-rmbg` (1.02 GB, 1024x1024)**, and BRIA's license "requires a paid agreement for commercial use". The README says "Model weights carry their own licenses, independent of rembg's MIT license." — [rembg GitHub](https://github.com/danielgatis/rembg)
- rembg on CPU: `pip install "rembg[cpu]"`; `OMP_NUM_THREADS` sets the ONNX thread count; bria-rmbg is slower than u2net; birefnet-general-fp16 is usually *slower* than birefnet-general on CPU. — [rembg GitHub](https://github.com/danielgatis/rembg)
- rembg edge modes: naive (default), `-dc` decontaminate (removes colored halos, cheap, good for batches), `-a` closed-form alpha matting (slow, can fail and fall back), `-vm` ViTMatte (about 110 MB extra, finer detail, slower). — [rembg GitHub](https://github.com/danielgatis/rembg)
- **BiRefNet**: the code is MIT, and the Hugging Face model card's license tag is "mit". Variants: general (Swin-L), swin_v1_tiny/lite (S-measure 0.882 vs 0.911 for Swin-L on DIS-VD), BiRefNet_HR (2048x2048), BiRefNet_lite-2K (up to 2560x1440), BiRefNet_dynamic (256 to 2304 px), plus matting and HR-matting. Speed is about 17 FPS at 1024x1024 on an RTX 4090 in FP16. No CPU benchmarks are published. — [BiRefNet GitHub](https://github.com/ZhengPeng7/BiRefNet); [HF ZhengPeng7/BiRefNet](https://huggingface.co/ZhengPeng7/BiRefNet)
- **BRIA RMBG-2.0** is built on the BiRefNet architecture "enhanced with our proprietary dataset and training scheme". Its weights are CC BY-NC 4.0 or a custom bria license (model card versions differ), non-commercial either way. — [BRIA blog](https://blog.bria.ai/introducing-the-rmbg-v2.0-model-the-next-generation-in-background-removal-from-images); [HF RMBG-2.0 README](https://huggingface.co/briaai/RMBG-2.0/blob/refs%2Fpr%2F6/README.md); [ComfyUI node page noting BiRefNet MIT / BRIA restricted](https://comfy.icu/node/BackgroundRemoverMEC)
- **Natural Earth** (country polygons for "highlighted country" maps) is public domain. Commercial use and modification are allowed and attribution is "unnecessary". Some bundled third-party datasets are licensed "for the sole purpose of creating a world base map". — [Natural Earth terms](https://www.naturalearthdata.com/about/terms-of-use/)
- In the professional explainer world, map visuals are made in Adobe After Effects with the GeoLayers plugin, with Illustrator in the older workflow. Johnny Harris's own description, via a third-party summary. — [Rosetta summary of "How I Make My Maps"](https://rosetta.to/u/johnnyharris/how-i-make-my-maps)
- Freelance gigs sell "3D map documentary thumbnails" and "Johnny Harris / Vox / Caspian Report / RealLifeLore style" thumbnails. This shows that maps-with-highlight is a recognised genre look for geopolitics/economics explainers. — [Fiverr 3D map gig](https://fiverr.com/adamlkk/design-professional-3d-map-documentary-thumbnails); [Fiverr Vox/Johnny Harris style gig](https://fiverr.com/khalilurrehm05/design-vox-style-youtube-thumbnail); [Fiverr CaspianReport/RLL style gig](https://fiverr.com/mdjavedakhtar1/make-thumbnail-on-maps-like-caspianreport-and-real-life-lore)
- Contrast rule from a thumbnail-font guide: sharp contrast, no midtones; a 2 px drop shadow under white text over photos. — [1of10 fonts blog](https://1of10.com/blog/best-youtube-thumbnail-fonts/)
- A CI pattern: ffmpeg crops a video frame to 1280x720 under YouTube's 2 MB limit. — [dev.to: thumbnails with ffmpeg in CI](https://dev.to/morinaga/auto-generating-youtube-thumbnails-with-ffmpeg-inside-a-ci-pipeline-53bn)

### Inferences
(These library capabilities come from working knowledge, not pages fetched this session. Verify the exact APIs before building.)
- **Technique to free tool map:**
  - *Cut-out*: rembg with `-m birefnet-general` (or `birefnet-general-lite` on CPU) plus `-dc`. On a Kaggle T4, BiRefNet runs through `transformers` with `trust_remote_code`. Never use the default model, because it is BRIA.
  - *Outline/glow around a cut-out*: take the alpha channel. Dilate it (OpenCV `cv2.dilate` or Pillow `ImageFilter.MaxFilter`) to make a hard stroke. Gaussian-blur the dilated alpha and tint it to make a glow. Composite stroke, then glow, then subject.
  - *Big single subject*: scale the cut-out so its bounding box covers about 50-70% of the frame height, then crop tight.
  - *Split/versus*: two half-panels with different grades (for example cold blue vs warm red), a diagonal or hard vertical divider, and one subject per side.
  - *Simple map with a highlighted country*: geopandas or cartopy with Natural Earth 1:50m/1:110m admin-0. Draw all countries flat and muted, fill the target saturated, add a thick outline and an optional outer glow. matplotlib can export at 1280x720 (`figsize=(12.8,7.2), dpi=100`) with axes off.
  - *Single bold chart line (crash/spike)*: matplotlib line with linewidth about 18-30 px at 1280 width and no gridlines or tick labels. Add an end-point marker or arrow and a glow made by drawing the same path wider at low alpha underneath.
  - *Money/flag props*: free cut-outs of photos (public-domain or CC0 sources), flag SVGs rendered via cairosvg or Playwright, or generated object renders (see section 6).
  - *Color grading/contrast*: Pillow `ImageEnhance` (Contrast, Color), OpenCV LUTs or CLAHE on the L channel, a split-tone (teal shadows / orange highlights) to separate subject from background, and a vignette.
  - *Depth/blur*: Gaussian-blur and darken the background layer, keep the subject sharp. Monocular depth (for example Depth-Anything) could drive variable blur on a T4. Its license was not checked this session.
  - *Text with stroke and shadow*: Pillow `ImageDraw.text(..., stroke_width=, stroke_fill=)` plus an offset blurred shadow layer. For the most control (kerning, gradients, rotated text, CSS filters), **Playwright HTML/CSS rendering** of a 1280x720 page with local Google Fonts gives designer-grade typography with `-webkit-text-stroke`, `paint-order: stroke`, `text-shadow` and `filter: drop-shadow`.
  - *Blender scripting* (bpy, headless on CPU or GPU) can render 3D coins, bars and extruded country shapes for a premium "3D map" look, but it is slow on CPU. Use it as an occasional asset generator, not per-candidate.
- Recommended architecture: produce assets (Python), then compose as an HTML/CSS layout per layout family, then take a Playwright screenshot. This keeps layouts declarative and easy to vary (see section 3).

### Gaps
- No CPU timing for BiRefNet-lite vs u2net on a typical VPS was found. Benchmark locally.
- The Depth-Anything license and other free depth models were not checked.
- No published teardown of Economics Explained / Wendover / PolyMatter thumbnails turned up. Searches returned only channel stats and freelancer gigs. The composition list above is the general explainer vocabulary, not a verified per-channel analysis.

## 2. Fonts and type rules for 1-3 word thumbnails

### Takeaway
Use one ultra-bold condensed or geometric Google Font, uppercase, 1-3 words, with a heavy outline or shadow. The free candidates most often recommended are Anton, Bebas Neue, Oswald, Montserrat Black/ExtraBold, Archivo Black and Barlow Condensed. Google Fonts are OFL/Apache, so commercial use in images is fine.

### Cited Findings
- Google Fonts licensing: most families are **SIL Open Font License 1.1**, some **Apache 2.0**, and Ubuntu uses the Ubuntu Font License. Each family folder has its own license file. Some OFL fonts have a Reserved Font Name clause that matters only if you modify and redistribute the font. — [google/fonts GitHub](https://github.com/google/fonts)
- Most-recommended free fonts: **Bebas Neue** ("controlled, cleaner alternative to Impact"), **Anton** (a single ultra-bold condensed weight whose "thick strokes hold up at small sizes"), **Montserrat Black** (geometric, wider, fewer characters per line). — [search summary of 1of10](https://1of10.com/blog/best-youtube-thumbnail-fonts/), [freeforfonts](https://freeforfonts.com/blog/best-free-fonts-for-youtube-thumbnails), [growthos](https://growthos.in/blog/best-youtube-thumbnail-fonts)
- Width test as reported in a search-result snippet: at 120 px cap height on 1280x720, the letters and spaces that fit per line are Archivo Black 10, Montserrat Black 11, Poppins ExtraBold 12, Oswald Bold 17, **Anton and Bebas Neue 21**. — reported in search results summarising thumbnail-font guides (exact page not confirmed). The 1of10 and thumbnailtest pages, when fetched, did **not** contain this test, so treat it as unverified.
- 1of10 type rules: **1-3 words** "outperform thumbnails with 4 or more words of thin text"; black or extrabold weights only; sharp contrast; 2 px drop shadow under white text over photos; at most two fonts, one 2-3x the visual size of the other; design for a ~120 px wide mobile preview; avoid script, thin, high-contrast serif (Playfair, Didot, Bodoni) and blackletter fonts. Their data claim (an outlier analysis of videos at 3x channel-average CTR) gives no sample size or method. — [1of10 fonts blog](https://1of10.com/blog/best-youtube-thumbnail-fonts/)
- 1of10's top-10 list: Impact, Bebas Neue, Montserrat Black, Anton, Oswald Bold, Barlow Condensed Bold, Roboto Condensed Bold, Nunito ExtraBold, DIN Condensed Bold, Graduate. Impact and DIN are not Google Fonts. — [1of10 fonts blog](https://1of10.com/blog/best-youtube-thumbnail-fonts/)
- Another list (thumbnailtest.com) recommends Roboto, Impact, Montserrat, Bebas Neue, Playfair Display, Oswald, Poppins, Futura (paid), Arial Bold and Lato, with no testing method. This conflicts with 1of10's advice to avoid Playfair. — [thumbnailtest fonts guide](https://thumbnailtest.com/guides/youtube-thumbnail-fonts/)
- A caution from the search: some SEO lists wrongly call Impact a Google Font or Anton a Montserrat weight. Most font lists are opinion. — [capcut](https://www.capcut.com/resource/youtube-thumbnail-font), [1of10](https://1of10.com/blog/best-youtube-thumbnail-fonts/)

### Inferences
- **Recommended shortlist for an economics channel (all OFL):** Anton (headline punch), Bebas Neue (cleaner and more editorial), Archivo Black or Montserrat Black (one short word set big), Barlow Condensed ExtraBold or Oswald Bold (secondary labels such as "$", "%" and years). Pick **one primary and at most one secondary** as the channel's permanent type identity. Fixed typography is the cheapest way to look like a recognisable brand while layouts vary.
- **Automatable type rules:** uppercase; 1-3 words, at most about 14 characters per line for condensed fonts and about 9 for wide fonts. Cap height ≥ 15-20% of frame height. Stroke 6-12 px at 1280 width in a dark color that contrasts with the fill. Optional 2-4 px offset shadow. Text must not cover the subject's focal point. Keep the bottom-right ~20% clear (YouTube's duration badge sits there). Numbers ("$34T", "-90%") count as words and are often the strongest one.
- A Playwright/CSS renderer can auto-fit text with a binary search over font-size against a bounding box.

### Gaps
- No primary evidence on which specific fonts Economics Explained, Wendover or PolyMatter use. Identifying them would need manual inspection of thumbnails, for example with a font-identification tool.
- No controlled study comparing fonts by CTR was found. All font advice is practitioner opinion.

## 3. Avoiding the templated look while keeping a recognisable style

### Takeaway
Platform policy and audience behaviour both punish "one template with minor differences". The working rule is to **hold the identity layer constant** (palette, typeface, stroke/glow treatment, grading look) and **rotate the composition layer** (layout family, subject type, text position and length, background type) by the topic's story, with explicit anti-repetition constraints across recent uploads.

### Cited Findings
- YouTube renamed "repetitious content" to **"inauthentic content"** in the YPP policy effective 15 July 2025. It describes the change as a clarification, not a new rule. Examples it targets: "videos created from a single template with minimal differences" and slideshows without meaningful narration. Penalties can apply to the **entire channel's** monetization. — [Gulf News](https://gulfnews.com/technology/youtube-updates-monetisation-policies-ai-and-repetitive-content-ban-begins-july-15-1.500192660); [Search Engine Journal](https://www.searchenginejournal.com/youtube-monetization-update-spam-not-reaction-channels/550755/); [PPC Land](https://ppc.land/youtube-clarifies-inauthentic-content-policy-changes/); [Plagiarism Today](https://www.plagiarismtoday.com/2025/07/08/youtube-targets-inauthentic-content/)
- Coverage of the crackdown notes that faceless creators are collateral damage. — [The Next Web](https://thenextweb.com/news/youtube-ai-slop-crackdown-faceless-creators-collateral-damage)
- Practitioner view: a generic look signals low effort; viewers "feel the absence of intent and keep scrolling" and are "getting better at spotting repeated patterns and familiar looks". — [Uppbeat](https://uppbeat.io/blog/creator-questions/are-ai-thumbnails-putting-viewers-off-your-videos); [Gyre](https://gyre.pro/blog/are-ai-thumbnails-ruining-youtube-or-revolutionizing-it)
- Design write-ups name "consistency" as the first principle before individual design elements. — [dev.to: design elements of effective thumbnails](https://dev.to/ryandejaegher/the-design-elements-of-effective-youtube-thumbnails-3fe2)
- PolyMatter's Evan makes all his own thumbnails and says his Skillshare class is "not intended to teach you how to remake my style of thumb". That confirms a deliberate house style, but the page content was not accessible. — [Skillshare class (search snippet)](https://www.skillshare.com/en/classes/make-great-youtube-thumbnails/186026169)

### Inferences
- What explainer channels typically keep vs vary. This is from general familiarity with these channels, **not verified this session**, so check against a scraped thumbnail grid:
  - *Kept*: color palette and grade, one typeface, outline style, a "clean flat graphic" vs "photo" register, little or no face.
  - *Varied*: the central object (a country, a product, a logo, a chart, a building), the layout (centered object, split, map, chart), and whether text appears at all. Wendover often uses no text or one word.
- **Implementable method:**
  1. Define 6-8 **layout families** (single hero object; versus split; highlighted map; crash/spike line; object-on-chart; before/after; big number; scene with a cut-out).
  2. For each video, an LLM picks 2-3 families that fit the story ("decline", "comparison", "place", "scale").
  3. Each family has internal random parameters: text position, subject scale and angle, background type (blurred photo, flat color, gradient, map), accent color drawn from the brand palette.
  4. **Hard anti-repetition rule:** no family twice in the last N uploads (N about 3), and the perceptual hash or CLIP embedding distance to each of the last ~12 thumbnails must exceed a threshold. A free implementation is `imagehash` or open_clip embeddings.
  5. Keep 1-2 brand constants on every thumbnail (the typeface plus one signature treatment, for example a yellow highlight on the key word or a specific glow color).
- Run the anti-repetition check on the **channel grid** (render the last 12 thumbnails side by side at 168 px), because that is how a viewer browsing the channel sees mass production.

### Gaps
- No interview or designer breakdown was found that lists what Economics Explained or Wendover deliberately hold constant. This should be measured directly from their thumbnail history, for example with yt-dlp thumbnail download plus clustering. That fits the owner's "measure top channels first" rule.
- No numeric evidence was found on how YouTube's systems detect "templated" thumbnails specifically. The policy speaks about videos, not thumbnails.

## 4. Automatic selection: VLM judges, CTR prediction, rubric, 168 px legibility

### Takeaway
No public model reliably predicts thumbnail CTR across channels. MLLMs used as aesthetic or UI judges are only modestly above chance: about 60% pairwise agreement with humans for top models on UI preference, and about 50% on 3-grade aesthetic classification. A free Gemini judge is therefore useful as a **defect filter and rubric checker** (legibility, clutter, story match), not as a CTR oracle. The real selector is YouTube's own Test & Compare (up to 3 thumbnails, judged on watch-time share).

### Cited Findings
- **MLLM as a UI Judge** (Adobe/UC Berkeley/Georgia Tech, arXiv 2510.08783, Oct 2025): pairwise "which would an ordinary person prefer" accuracy is about **60%** for Claude and GPT-4o and about **53%** for Llama (near chance). Accuracy rises when the human preference gap is larger. — [arXiv 2510.08783](https://arxiv.org/pdf/2510.08783); [alphaXiv overview](https://www.alphaxiv.org/overview/2510.08783)
- **AesBench** (arXiv 2401.08276): on 3-grade aesthetic assessment, the best model Q-Instruct reached **52.86%** and GPT-4V **50.86%** (chance is 33%), and the authors report "a significant gap" to human experts. — [arXiv 2401.08276](https://arxiv.org/abs/2401.08276v1); [AesBench GitHub](https://github.com/yipoh/AesBench)
- MLLM-as-judge work flags positional bias in pairwise and batch settings and uses order randomisation to reduce it. Separate work shows multimodal judges can be manipulated by adversarial inputs. — [arXiv 2606.02578](https://arxiv.org/pdf/2606.02578); [arXiv 2606.15608](https://arxiv.org/pdf/2606.15608)
- **Koller & Grabner, "Who wants to be a Click-Millionaire? On the Influence of Thumbnails and Captions"** (ICPR 2022): predicts video success (views) from thumbnail plus caption only, with a dataset of more than 19k thumbnails and captions from 40 channels. The full results were not retrievable. — [ZHAW record](https://digitalcollection.zhaw.ch/handle/11475/26320); [IEEE](https://ieeexplore.ieee.org/document/10173777)
- A hobby fine-tuned FastAI model predicted peak CTR from thumbnails for **one** channel. The author says it is heavily adapted to that channel's style, so it does not generalise. — [Towards Data Science](https://towardsdatascience.com/how-i-used-ai-to-help-my-friends-youtube-channel-b450b5ed15e0)
- arXiv 2211.11528 predicts views from metadata and leaves thumbnail-based prediction as future work. — [arXiv 2211.11528](https://arxiv.org/pdf/2211.11528)
- A commercial "click score predictor" builder scores separate signals (face/expression, contrast, text density, focal clarity, saturation, clutter) and ranks candidates relatively. **No accuracy numbers.** "Legibility at small sizes became one of the heaviest signals" once they tested at mobile scale. Fast relative ranking mattered more than absolute accuracy. — [dev.to (youseo)](https://dev.to/youseo/what-i-learned-building-an-ai-thumbnail-click-score-predictor-for-youtube-creators-2883)
- **YouTube Test & Compare**: upload up to 3 thumbnails, shown evenly. Results are labeled "Winner" (statistically clear on **watch time share**) or "Preferred". YouTube deliberately uses watch-time share rather than CTR. Third-party sources say tests run up to 2 weeks and that the tool reached all eligible creators in Dec 2025 (the latter is unverified). — [YouTube Help 13861714](https://support.google.com/youtube/answer/13861714); [InfluencerMarketingHub](https://influencermarketinghub.com/youtube-test-compare/); [vidanalyze 2026 guide](https://vidanalyze.com/news/youtube-ab-testing-for-titles-thumbnails-2026-guide)
- One creator's A/B test of an AI-style thumbnail reported about +30% views despite many "AI slop" comments. This is anecdotal and shows CTR and audience goodwill can diverge. — [Forgotten Weapons experiment digest](https://recapio.com/digest/the-ai-paradox-results-of-my-thumbnail-experiment-by-forgotten-weapons)

### Inferences
- **Practical selection pipeline for 3-5 candidates:**
  1. **Deterministic gates (code, no LLM):**
     - Downscale to **168x94** and **120x68** with Lanczos.
     - Run OCR on the small version (Tesseract or PaddleOCR on CPU). The headline must be recovered exactly, or within edit distance 1.
     - Text contrast: WCAG-style luminance contrast between text fill and its local background ≥ 4.5:1, or a stroke present.
     - Saliency or edge-density clutter score below a threshold.
     - Subject bounding box ≥ about 35% of the frame area.
     - Nothing important in the bottom-right timestamp zone.
     - Colorfulness metric (Hasler-Süsstrunk) above a floor.
     - Perceptual-hash or CLIP distance from recent uploads above a threshold.
  2. **VLM rubric (Gemini free tier or Gemma 3 vision).** Show it the 168 px version *in a mock YouTube grid next to real competitor thumbnails for the same topic*. Ask for a 1-5 score on each criterion plus a short reason:
     - (a) the story is readable in 1 second;
     - (b) there is a single clear focal point;
     - (c) the text is readable and does not just repeat the title;
     - (d) it stands out from the neighbouring thumbnails;
     - (e) it looks hand-designed rather than AI or template;
     - (f) it matches the title promise without misleading.
  3. **Pairwise tournament with order swapped** (A/B and B/A) to cancel positional bias. Keep a winner only if it wins both orders. Otherwise treat the pair as a tie and fall back to the gate scores.
  4. Send the **top 3 to YouTube Test & Compare**. Log the results, and use the logged winners over time as the channel's own labelled data for fine-tuning a small preference model (for example a CLIP-embedding logistic regression). That is the only route to a CTR predictor that fits this channel.
- Expect the VLM to be good at catching defects (unreadable text, clutter, a misspelt rendered word, a mis-shaped AI object) and poor at choosing between two competent designs. The ~60% pairwise figure supports that.

### Gaps
- No paper was found that tests Gemini (or any VLM) specifically on predicting YouTube thumbnail CTR or Test & Compare winners.
- The numeric results of Koller & Grabner (ICPR 2022) could not be retrieved; the full text sits behind IEEE.
- No public dataset of thumbnail-level CTR labels was found. CTR is private to channel owners.

## 5. Open-source thumbnail-generation projects

### Takeaway
The GitHub projects found are small hobby or demo tools that use paid image APIs or plain Stable Diffusion plus text overlay. None publishes CTR results, and none is a reference for "hand-made" quality. The compositing method in sections 1-4 has to be built in-house.

### Cited Findings
- **bhancockio/adk-youtube-thumbnail-agent**: uses Google ADK plus the *OpenAI* image API (paid). — [ecosyste.ms entry](https://awesome.ecosyste.ms/projects/github.com%2Fbhancockio%2Fadk-youtube-thumbnail-agent)
- **likhithsai2580/yt_thumbnail_creator**: Stable Diffusion plus an LLM build a thumbnail from a topic, with background removal and automated asset assembly. The page could not be fetched (403), so results and license are unknown. — [ecosyste.ms entry](https://awesome.ecosyste.ms/projects/github.com%2Flikhithsai2580%2Fyt_thumbnail_creator)
- **preangelleo youtube-thumbnail-generator** (PyPI): text layout for Chinese and English, 1280x720 output. — [PyPI](https://pypi.org/project/youtube-thumbnail-generator/2.2.4/)
- **yoanbernabeu/NanoThumbnail**: a free open-source web app for AI thumbnails. — [GitHub](https://github.com/yoanbernabeu/NanoThumbnail)
- **hu-po/TubeGPT**, **paradite/youtube-thumbnail-maker** (MIT, JS), **bbelderbos/youtube-thumbnails** (a Pillow compositing example) and others. — [TubeGPT](https://github.com/hu-po/TubeGPT); [paradite](https://awesome.ecosyste.ms/projects/github.com%2Fparadite%2Fyoutube-thumbnail-maker); [bbelderbos](https://awesome.ecosyste.ms/projects/github.com%2Fbbelderbos%2Fyoutube-thumbnails)
- Industry signal: MrBeast's ViewStats AI thumbnail tool (June 2025) was pulled within days after creator backlash over "copying at scale" and use of other creators' thumbnail art. — [Tubefilter](https://www.tubefilter.com/?p=187028); [Sportskeeda](https://www.sportskeeda.com/us/streamers/news-we-made-wrong-guy-famous-netizens-disgruntled-mrbeast-launches-ai-generated-thumbnail-feature-viewstats)

### Inferences
- None of these projects addresses layout variety, legibility gates or selection, so they offer little beyond snippets. Their typical output (one AI image plus centered text) is exactly the "AI slop / templated" look to avoid.
- Do not imitate or copy specific competitor thumbnails. The ViewStats backlash shows that is a reputational risk as well as a copyright one. Measure their *patterns* (layout family, word count, palette), not their pixels.

### Gaps
- No star counts, last-update dates or example outputs were verified for these repos.
- No open-source project with published A/B or CTR results was found.

## 6. Free image generation for thumbnail parts: achievable quality and where it looks fake

### Takeaway
FLUX.1 [schnell] (Apache 2.0, commercially usable) is the best free model to generate isolated *parts*, such as a clean object render, an illustrated background or a stylised building. It needs quantisation or offloading to fit a 16 GB T4. Generated parts should be cut out, regraded and composited with real data graphics and code-rendered text, never shipped as a whole AI scene with AI text.

### Cited Findings
- **FLUX.1 [schnell]** is Apache 2.0 and usable for "personal, scientific, and commercial purposes". **FLUX.1 [dev]** is non-commercial. — [HF FLUX.1-schnell README mirror](https://huggingface.co/black-forest-labs/FLUX.1-schnell/blob/refs%2Fpr%2F83/README.md?code=true); [freeapihub](https://freeapihub.com/ai-models/flux-1)
- The FLUX family is reported to have strong prompt adherence and good in-image text rendering, but no schnell-specific benchmark was found. The 12B model wants about 16 GB VRAM unquantised, close to a T4's memory, so quantisation or offloading may be needed. — [seonio wiki](https://seonio.com/wiki/flux-image-generation); [d-central](https://d-central.tech/ai/model/flux-1-schnell/)
- A SwarmUI tutorial says free Kaggle notebooks can run FLUX, best with the faster "Turbo" variant for reasonable times. — [SwarmUI FLUX tutorial](https://rss.boorghani.com/?p=221543)
- Audience reaction: viewers label AI-style thumbnails "AI slop" in comments even when CTR rises. YouTube reportedly acknowledged viewer fatigue with AI thumbnails when announcing its own Shorts AI thumbnail tool (unverified against the original). — [Forgotten Weapons digest](https://recapio.com/digest/the-ai-paradox-results-of-my-thumbnail-experiment-by-forgotten-weapons); [Uppbeat](https://uppbeat.io/blog/creator-questions/are-ai-thumbnails-putting-viewers-off-your-videos)

### Inferences
- **Where generated parts look fake** (common, well-known failure modes; no study found this session):
  - glossy plastic "AI sheen" and over-smooth surfaces;
  - wrong or garbled text on banknotes, logos and signs (so always replace them with real assets or blank them);
  - inaccurate flags and currency designs (real flags must come from SVG sources);
  - malformed hands and faces (avoid people entirely on a faceless channel);
  - a uniform cinematic orange-teal "Midjourney look" and impossible lighting;
  - **wrong geography** (never use AI maps; draw maps from Natural Earth).
- **Where generation works well**: single objects on a plain background, later cut out (a gold bar, a shipping container, a factory, a cargo ship, a stack of cash with no readable text, a cracked piggy bank); textured or illustrated backgrounds that will be blurred anyway; stylised flat-illustration scenes in a fixed channel style (lock the prompt suffix and seed range).
- **Making AI parts look hand-made:**
  - generate on a neutral background, cut out with BiRefNet, then regrade to the channel palette;
  - add grain or noise and slight chromatic consistency across layers;
  - combine with *real* data elements (an actual chart line from real data, a real map shape, a real logo or flag SVG);
  - set all text in code (Playwright or Pillow), never inside the generator.
- Owner constraint (memory: no Claude in the line; free Gemini/Gemma only): the prompts for these parts and the VLM judge in section 4 should use Gemini or Gemma, and the generator should be FLUX schnell on Kaggle T4. SDXL-based models are an alternative whose licenses (CreativeML OpenRAIL++-M) were not re-checked this session.

### Gaps
- No measured T4 timings or memory figures for FLUX schnell (fp8/NF4/GGUF) were found. Benchmark them in a Kaggle notebook.
- No 2025-2026 study was found that quantifies detection of AI-generated *parts* inside composited thumbnails, as opposed to fully AI thumbnails.
- Licenses of other free generators (SD 3.5 community license thresholds, HiDream, Qwen-Image, etc.) were not checked this session.
