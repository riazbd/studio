# Quality A/B results (spec §5)

Each candidate is judged side by side against the current baseline on the Hachiko story. Sheets and clips are in
`data/ab/` and `data/smoke/` (not committed).

| # | Test | Baseline | Candidate | Cost | Verdict |
|---|------|----------|-----------|------|---------|
| 1 | Motion resolution | Wan 480×832 + ESRGAN | Wan 720×1280 native | ~26 s vs ~75 s per clip (2.9×) | **keep 480p**: 720p adds some texture but also streak artifacts, at a cost the budget can't carry |
| 2 | Upscaler | realesr-general-x4v3 | realesr-animevideov3 | same | **keep general**: anime has cleaner lines but flattens the watercolor texture |
| 3 | Keyframe model | FLUX.2 klein 4B | larger open models | — | **skipped**, see below |
| 4 | Foley | music only | ambient sound | — | **skipped**, see below |
| 5 | Grade and transitions | hard cuts, no grade | shared warm grade + vignette, 0.12 s dissolves | +5 s cut time | **grade adopted**; dissolves are the owner's taste call |
| 6 | Script hooks | — | hook variants | — | deferred until real retention analytics exist |

## 1-2. Motion resolution and upscaler
- Setup: 3 Hachiko beats (b02 close-up, b05 wide station, b14 snow), 33-41 frames, same seed. Crops are in
  `data/ab/b02_crops.jpg`, `b05_crops.jpg` and `b14_crops.jpg`.
- Cost: the 480p batch took 168 s including the model load (~26 s per clip once loaded), and the 720p batch took
  224 s (~75 s per clip).
- 720p keeps finer hair and fur strands. But it re-imagined the b05 tram (a different vehicle), and it drew long
  white streaks through the b14 snow. At 2.9× the cost per clip, a Short would go from ~$0.45 to ~$1.0, and 30 Shorts
  would cost more than the whole usable month's budget.
- The anime upscaler (animevideov3) draws cleaner, flatter line art. The general model keeps the watercolor grain
  and paper texture that make the look "hand-painted". The difference is small, so the baseline stays.

## 3. Keyframe model: skipped
- FLUX.2 [dev] and FLUX.2 klein 9B are under non-commercial licenses, so they can't be used on a monetized channel.
- Qwen-Image (20B, Apache-2.0) is the strongest permissive option. It runs about 5× slower per image on L40S than
  klein 4B, even with an 8-step Lightning LoRA, and adds ~57 GB to the model volume (~$5/month in storage alone).
- After volume storage, the usable Modal budget is ~$17.5/month, and Shorts plus a weekly long video already use most
  of it. Adopting a bigger keyframe model would cost videos. klein 4B stays; its painterly results and reference
  consistency are already good (see `data/smoke/sheet.jpg`).

## 4. Foley: skipped
No open video-to-audio model with commercially usable weights was found:
- MMAudio and Sony Woosh weights are CC-BY-NC.
- HunyuanVideo-Foley uses a restrictive community license.
- ControlFoley and AC-Foley don't state a usable license.

Stable Audio Open (text-to-audio, community license, free under $1M revenue) could add ambient beds later. It's
gated on Hugging Face, though, so it needs a token, which is an extra owner setup step.

## 5. Grade and transitions
- `grade`: a gentle S-curve, lifted blacks, warm highlights, and a soft vignette. It makes the beats read as one
  film. The captions are drawn after the grade, so they stay pure white. Adopted as the default.
- `dissolve`: 0.12 s cross-dissolves at every beat change on Shorts. Zack-style pacing uses hard cuts, so the default
  stays hard cuts and the owner decides. Long videos use 0.4 s dissolves at chapters and 0.25 s between beats.
- Compare `data/smoke/final.mp4` (baseline) with `data/smoke/final_graded.mp4` (grade + dissolves).
