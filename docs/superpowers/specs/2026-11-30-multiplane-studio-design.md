# The Hollow Hour studio: multiplane animation

Date: 2026-11-30. Owner's words: "Ultimate fix ano. joto technology ase shob use koro. joto best method ase, shob
laagao, ekta ultimate animation studio banao." Then: "হ্যাঁ, শুরু করো."

## Why

The engine animates a painted still by pushing its pixels around (one displacement field over the whole picture).
Every visible failure so far came from that one design: a watchtower bending with the waves, a chimney bending under
smoke, a window frame and wall billowing with the smoke outside (ep009 scene 047), a stuffed thylacine breathing and
the glass case breathing with it (22 ep009 scenes), painted flames sliding like jelly. Each was patched where it
showed; the owner now asks for the cause to be removed and for the film to look like a real studio made it.

Real 2D studios don't bend a painting. They shoot stacked layers (multiplane camera), move each layer as a rigid
card, and animate characters and effects as separate drawings (limited animation: a held cel, a blink, hair on twos).
That is the design here.

## Goals

- Nothing solid ever bends. It's guaranteed by construction (rigid layers) and checked on the actual output.
- Real depth: the camera drifts and each layer moves by its own distance (parallax), so pictures don't look like a
  flat poster pushed around.
- Characters are alive: blinks, a breath, hair and loose cloth, drawn in the picture's own hand.
- Effects (rain, snow, smoke, steam, fire, water, light, particles) sit on their own layers and obey the room/sky
  rules already in the engine (no rain indoors, nothing behind glass at the lens).
- Every shot is judged after rendering. A bad shot is re-rendered on a safer setting automatically, never shipped.
- Fits the free budget: Kaggle T4 (16 GB, fp16, no bf16), about 30 GPU hours a week, no paid services.

## Non-goals (for now)

- Big acting (walking, turning, gestures). That's phase 4 (AI video on a few key shots), and only if it passes
  the checks.
- Lip sync. The narrator is off-screen.
- Changing the story, voice, images or sound steps, except where a layer needs a field from vision.

## Anti-goals (a failure even if it "works")

- Any melting, warping, swimming texture, or a face or hand that changes shape.
- A frozen ghost of a painted thing behind its animated copy (the fire lesson).
- A visible seam or hole where a layer was cut out.
- Motion that is physically wrong: rain in a room, a stuffed animal breathing, a statue blinking, smoke moving a
  wall.
- An episode that stalls or is skipped because a new model failed. Every new stage has a fallback to today's engine.

## Constraints

- GPU: T4 only, NF4/fp16 models. Today an episode costs about 6 GPU hours (images about 3 h, engine about 2.5 h).
  30 h/week already doesn't cover a daily episode (about 42 h). The new stages must cost little per scene, or the
  cadence has to change (owner's decision, see Open questions).
- Storage: everything on Drive; the VPS runs code only.
- Licences: only open weights whose licence allows a monetised YouTube channel (Apache-2.0/MIT, or similar). Check
  each before use; ask the owner if any is unclear.
- Owner rules stay: hands-off, Bengali reports, ask before money, licence risk or anything public.

## Approaches considered

1. **Multiplane studio (chosen).** Split each picture into depth-ordered layers with filled backplates; rigid
   parallax camera; limited-animation redraws for characters (the fire flipbook method); effects per layer; output
   QA. No bending by design; hand-drawn look; affordable on a T4. Trade-off: motion stays subtle.
2. **AI image-to-video for every shot** (Wan 2.2 TI2V-5B, LTX-2, HunyuanVideo 1.5). Big motion, but minutes per
   5-second clip on a T4 against about 240 clips per film, far over the free GPU budget, and these models morph faces
   and hands, which is the owner's red line. Rejected as the main method.
3. **Hybrid.** Approach 1 everywhere, image-to-video for a few key shots per episode under strict QA with a
   fallback. Adopted as a later phase.

The owner left the technical choice to Claude; approach 1 with 3 later is Claude's call.

## Design

### Stage A: layers (new, in the engine's GPU kernel, per scene)

Input: the chosen picture, its vision description, segmentation and depth (both already computed).
Output: 3-6 RGBA layers, back to front, each with a mean depth, plus a filled backplate under each.

- Scene layers. Two candidates, chosen by a spike on 6-8 real scenes from ep008/ep009:
  - **Ours:** Mask2Former classes and the depth map grouped into depth bands (sky, far, mid, near, characters).
    Holes are filled with LaMa (already loaded) for small holes and FLUX.2 klein (already loaded) for large ones.
    Cheap: it reuses everything the kernel already loads.
  - **Qwen-Image-Layered** (Apache-2.0, GGUF/NF4 4-bit, recursive decomposition). It may give cleaner semantic
    layers, but it's a 20B-class model. T4 speed and fp16 behaviour are unknown, so the spike decides.
- Character layers: **See-through** (SIGGRAPH 2026, anime characters into up to 23 layers: hair, face, eyes,
  clothes) on each character crop, NF4 on a T4, if its licence allows. It enables hair and cloth sway as rigid or
  mesh pieces and gives the eyes for blinking. Fallback: the character stays one rigid layer.
- Every layer edge is feathered 2-3 px, and the backplate is filled before compositing, so no hole or seam can show.
- QA at this stage: put back together at zero camera motion, the layers must reproduce the original picture
  (mean abs difference < 1.5/255, max local < 8/255). Otherwise the scene falls back to today's engine.

### Stage B: camera (replaces the current rigid zoom/pan)

- One slow move per shot (push-in, pan or tilt, chosen from the shot's mood/beat and the previous shot, so cuts
  don't repeat the same move). Each layer shifts by its parallax: shift = camera_move x (1/depth_layer - 1/depth_focus).
  Small moves only, so nothing reveals the edge of a backplate.
- Each layer is moved as a whole (affine only), so solid things can't bend.

### Stage C: life (limited animation)

- Characters: blink (eyes-closed drawing via FLUX.2 klein edit on the eye region, kept only if everything around is
  unchanged, the fire flipbook's keep test); breath (a 1-2 px rigid rise of the torso layer, not a warp); hair and
  loose cloth on twos from See-through layers or klein redraws. Only living things: vision's can_move/alive and the
  dead-word rule (no stuffed, carved, painted or mounted creatures).
- Fire and lanterns: the existing flipbook (verified on ep008).
- Plants and water: today's simulation, but confined to their own layer, so the motion can't leave it.

### Stage D: effects

The existing effects (rain, snow, plumes, smoke masses, motes, birds, leaves, lightning, stars, haze, light), each
composited at its physical depth between layers. The indoor/behind-glass rules, the motion lock and the allow-list
(committed 30 Nov) stay as the last line of defence.

### Stage E: output QA (new)

- **Rigidity on the real frames:** optical flow (RAFT, in torchvision) between frames, minus each layer's intended
  affine move. Residual flow on solid classes and locked regions above 0.5 px (p99) means the shot is re-rendered
  with that layer frozen.
- **A viewer:** Gemini (when it has quota; otherwise NVIDIA's vision model) watches a short proxy of the shot and
  answers fixed questions: does anything melt, bend or flicker; is there a ghost, seam or hole; is there weather
  where it can't be; does anything dead or carved move. A "yes" triggers a safer re-render; a second "yes" ships
  the shot as a still with only light and particle effects.
- A per-episode report goes to Drive (and a one-line Bengali summary to Telegram).

### Stage F (later): key shots by image-to-video

Up to N shots per episode marked by the story/scene plan as "action". Wan 2.2 TI2V-5B or LTX-2 (whichever passes a
T4 spike), with the stage E checks plus face/hand consistency. On failure the multiplane version is used.

## Budget (estimates to verify in the spikes)

Per scene on a T4: layers about 30-90 s (ours) or 2-3 min (Qwen-Image-Layered); See-through about 1 min per
character; blink redraws about 20 s; RAFT QA about 10 s. For 60 scenes that's about +1.5 to +4 GPU hours per episode.

## Rollout

0. Ship the motion lock (in Kaggle trial now) as the safety net for today's engine.
1. Spike: layers (ours vs Qwen-Image-Layered) and See-through on 6-8 real scenes; measure time, VRAM, QA error;
   inspect the frames.
2. Build stages A+B behind a switch; trial on a past episode's scenes; inspect frames; turn on.
3. Stage E (RAFT and viewer), then stage C (life).
4. Stage F only after 1-3 are solid.

Each phase is verified on real frames before it reaches the channel. A new stage that fails on a scene falls back to
the current engine for that scene; an episode never stalls because of it.

## Left to the builder

Layer count per scene, parallax amounts, blink timing, QA thresholds (start from the numbers above), how the
kernels are split if the engine kernel runs too long (a separate "layers" kernel is fine).

## Owner's decisions

- Cadence (30 Nov 2026, revised the same day): first "3-4 a week", then "key scenes na, weekly je 3 tai laagbe ta
  na, joto gula possible, toto gula": the best method on EVERY scene, and as many episodes as the free GPU hours
  allow. One episode at a time, at most one started a day; a full Kaggle (both GPU slots busy, the week's hours spent)
  is a wait, never a failure.
- Scene layers: RevealLayer (FLUX.1-dev, occlusion-aware) on every scene if its T4 trial is good; the owner granted
  FLUX.1-dev access on Hugging Face for it.
- Approved the design and the order: multiplane studio now, image-to-video for a few key shots later.
