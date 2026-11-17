# What the screen does in the films that break out (17 Nov 2026)

**Why we looked.** The owner rejected the first films as "pictures stitched together" and asked for every screen to
change. Our dollar film had 91 shots in about 9 minutes, and every shot was a still picture with a slow zoom:
- 18 AI drawings
- 30 Wikimedia photos
- 14 Wikipedia text cards
- 8 maps
- 6 portraits
- 15 charts and cards

Half its viewers left in the first 90 seconds.

**Method.** `scripts/visual_research.py`. Gemini (3.8 / 3.5 flash, never a lite model) watched two windows of each video:
the first 3 minutes and 2 minutes from the middle. The videos were chosen as follows:
- From the 16 Nov census: young channels' videos at 40x to 1,700x their own median views, off-niche ones removed.
- From YouTube search: the most watched animated explainers.

We have notes on 20 videos. Four more were still queued when both watchers ran out of quota, and the summary step got no
answer, so this synthesis was written from the notes by hand. The raw notes are in the scratchpad
`research/watched.jsonl`; the numbers below come from them.

## Findings

1. **Motion.** The median share of screen time in which something really moves is **85%**. A zoom over a still does
   not count. Ours is about 0%.
   - The one exception is a lecture-deck video at 0% motion ("Every Major Economic Theory", 1,283x). Its 20-minute
     "everything explained" topic carried it, not the screen.
2. **Pace.** The median is **18.6 visual changes a minute**, a new thing every 2 to 4 seconds. Ours is about 10.
3. **Screen time across all 20** (from Gemini's visual-mix estimates):
   - 2D animation 29%
   - live footage 18%
   - stills 13%
   - motion graphics 12%
   - archival 11%
   - stock 9%
   - maps 3%
   - text cards 3%

   Live and archival footage come from filming or licences we do not have.
4. **The buildable winners share one grammar.** The examples:
   - Holding Company (603x), Private Equity (251x) and Five-Star Hotels (80x): stick figures.
   - 10 CEOs (241x): photo-head stick figures.
   - Index Funds (85x): whiteboard.
   - Charles V: paper puppets.
   - Labubu (1,711x): paper collage with data journalism.

   What they have in common:
   - **One simple recurring character acts out every idea.** It might be a round-headed ink figure with dot eyes,
     moved by cut-out puppetry: pointing, walking, shrugging, typing, holding a sign. The ideas become visual
     metaphors, such as an umbrella over subsidiaries, a leaky bucket of revenue, or notes flying along a REVENUE
     arrow.
   - **Numbers are objects in the world, not cards.** They appear as price tags, odometer or split-flap counters,
     cash towers that grow and shrink, stamps, badges, and calculations written on a board
     ("₹20,000 × 70% = ₹14,000").
   - **Words are hand-lettered into the drawing** ("$200 BILLION LOST" with an arrow). Characters hold deadpan signs
     ("You hit the jackpot", "Literally zero money").
   - **Every visual change has a sound**: paper rustle, stamp thud, whoosh, pop, cash register, chalk squeak, a flip
     board clattering. Under it sits a light acoustic or ambient bed. We have music and no foley.
   - **Structure is shown on screen**: an agenda chalkboard, numbered chapter cards, a recurring question ("So... you
     still want one?").
5. **First 30 seconds.** Each winner shows 8 to 15 distinct visuals. A concrete shocking number arrives in the first
   5 seconds ("$12 TRILLION" over a map with dots popping up; a counter rolling to "$150,000 for a toy"). Then comes a
   turn ("But it's not." / "here's the part nobody talks about") and an everyday frame: car washes and vet clinics
   owned by private equity, or a guest walking into a hotel under a "₹20,000/NIGHT" tag.
6. **Crowding.** Tutorials on "VIRAL 2D finance animation with AI", "Vox style for free" and "paper animation with AI"
   are being watched by tens or hundreds of thousands. The plain stick-figure look will fill with clones. Our
   difference has to come from the combination below, not from the figure alone.

## The new screen grammar (for the rebuild)

Nothing in it is a still picture with a slow zoom. Every kind of screen below moves, and every change carries a sound.

| Screen | What moves | Share |
|---|---|---|
| The character in a place | A code-drawn recurring figure (rigged: head, eyes, mouth, arms, legs; poses, gestures, walk, blink, talk) acting in an AI-drawn ink-and-watercolour place (the owner's style), built from layers with depth parallax | ~45% |
| Visual metaphor | The figure with AI-drawn cut-out props that fly, stack, fall, leak or crack; hand-lettered labels drawn on | ~25% |
| Numbers as things | Counters rolling, price tags swinging in, cash towers growing or shrinking, stamps, a sum written out on a board | ~15% |
| Evidence clipping | The source sentence from the production's evidence, set by us as a paper clipping with a highlighter stroke and the source named | ~8% |
| Structure | An agenda board, chapter signs held by the figure, a recurring question card | ~7% |

Rules:
- Something new every 2 to 4 seconds.
- 80% or more of screen time in real motion; the renderer measures this and fails the film below it.
- The figure appears in the first second, and a concrete number arrives in the first 5 seconds.
- Places and props go into a library, so later films draw less.

**Deleted, not kept beside the new:**
- Commons photos, portraits and Wikipedia text cards
- maps as stills, the old title/versus/bars/timeline cards
- the Ken Burns renderer
- the planner's kinds that choose them
