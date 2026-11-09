# Visuals v2 and script v2: from stock slideshow to an infographic documentary

## Why

The owner rejected the first film (Black Wednesday, 9 Nov 2026). Measured on that film:

- 65% of screen time was generic stock footage: a coffee mug for about a minute, Shanghai's skyline in a UK story, office workers, playing cards.
- Footage clips shorter than their shot played forward and then backward (`reel.html`, the `footage` kind: `per=2*(n-1)`), so the screen went back and forth.
- Graphics sat on separate beige cards: one-bar charts, slow highlights and static quote cards.
- No photo of a real person or place was found (assets: photos 0).
- The script read like an encyclopedia: Soros only in the last chapter, abstract sentences, a recap ending, and nothing about what it meant for ordinary people.

We measured four top channels. Each figure is one recent video, cuts at an ffmpeg scene score above 0.25, frames looked at every 4 s.

| channel | seconds per cut | what is on screen |
|---|---|---|
| PolyMatter (US banks) | 4.7 | Footage, all of it of the subject itself. Satellite map with labelled places. Bar chart that grows bar by bar. Screenshots of the real websites. |
| Wendover (Botswana) | 5.0 | Footage shot in the country. Maps coloured by data (corruption, HDI, GDP). Satellite zoom with an outline drawn around the area. Animated table. |
| Economics Explained (Argentina) | 7.4 | Torn-paper collage. Cut-out photos of people. Icons arrive one at a time, in step with the words. Real newspaper headline with the key words highlighted. Chapter cards that ask questions. Country map coloured yellow. |
| Business Casual (Kuwait crash) | n/a | Archive photos of the actual place and people, graded black-and-white with a purple brand colour. Name, date and $ figures laid over the photos. Line chart drawn over a photo of an oil pump. |

Conclusion: the best channels also use a lot of footage. What makes them good is that:

1. every picture is of this subject (this country, this person, this building);
2. information is layered on top of the picture, arriving with the words;
3. something changes every 4–7 s.

## Goals

- Every scene shows the subject itself, and the graphics are laid over it.
- A new scene every 4–7 s. Within a scene, layers arrive in step with the words.
- No clip is ever reversed or reused. No generic stock is used when an on-subject picture exists.
- The script follows the story rules below, so the viewer has a reason to watch.
- The two finished films (Black Wednesday, Argentina) are re-made with their existing facts. The voice is regenerated only where the script changes.

## Non-goals

- Paid tools, Claude in the production line, a face on camera.
- Generative AI images presented as real photos.

## Script v2 rules (enforced in the script prompt and checked in code where possible)

- **Opening.** Open on a person at a moment with stakes, with a date, a number or a name in the first sentence (already checked).
- **Characters.** Introduce the main people in the first 90 s. A person named in the facts as central to the story must appear before the midpoint.
- **One question.** One central question is asked in the first 30 s and answered in the final chapter, with a turn the viewer did not expect.
- **Concrete over abstract.** Every abstract claim is followed within one sentence by a number, an event or an image.
- **The cost to ordinary people.** Explain what it meant for them (mortgages, prices, jobs). Explain it; never advise.
- **The ledger.** End with who won and who lost, with figures. Never end on a recap.

## Visual grammar

A scene is one base layer plus 0–3 overlays. The planner picks them per sentence.

**Base layers**, in order of preference:

| base | what it is |
|---|---|
| `archive` | A real photo of the subject from Wikimedia Commons (PD / CC-BY / CC-BY-SA, with a credit line). Slow pan, brand grade. |
| `portrait` | A real photo of a named person, framed, with a name tag. |
| `map` | Existing satellite plates, plus data choropleth, route and zoom-with-outline. |
| `footage` | A Pixabay clip only when a vision check says it shows this specific place or thing. At most 6 s, forward only, never reused. |
| `paper` | The brand collage ground, for icon builds, headline clippings and charts with nothing behind them. |

**Overlays**:

| overlay | how it behaves |
|---|---|
| `label` | A date chip, money figure or name tag, timed to the word it names. |
| `chart` | Line or bars that draw in within 1.2 s, laid over the base. |
| `headline` | A clipping of a cited source's title, with the cited words highlighted at speaking speed. |
| `icons` | Up to 5 icons (Tabler, MIT) arriving one by one with their words. |

**Pacing**:
- base change every 4–7 s;
- overlay entrance at most 0.4 s;
- highlights sweep in step with the word timings.

**Look**: navy, gold and red brand colours throughout; all photos get one grade so the film reads as one piece.

## Pilot

The first 60 s of Black Wednesday, rebuilt under script v2 and visuals v2.

1. Watch every frame.
2. Then show the owner.
3. Build the rest only after the owner says yes.

## Left to the builder

- Exact easing curves and font sizes.
- The search wording for Commons.
- The choice of icon for each word.
