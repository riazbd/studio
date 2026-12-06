# True mysteries: research-first stories, a storyteller's voice, pictures without painted text

Date: 7 Dec 2026. Owner decision (asked in chat): The Hollow Hour tells researched TRUE historical mysteries.

## Why

The owner said every episode loses scenes to rejection, the stories are boring, and the writing and the voice both
sound robotic. They also said nothing goes viral and there is no research behind it.

What I measured:
- **Same story every time.** ep008-ep013 all tell one story: a stooped man aged 58-72 finds an object (ledger, ticket,
  trunk, ring) that exposes a dead relative's secret. The history check stops a repeated premise, not a repeated shape.
- **Robotic writing.** The prose reads like an inventory: dates, materials and numbers stacked up, with no storyteller
  in it. The rules ask for concreteness and agreeing numbers, and nothing balances that with voice.
- **Robotic voice.** The narrator gets a generic direction. Every gap between scenes is a fixed ~0.7 s (1.2 s tail +
  0.5 s lead − 1.0 s crossfade), which throws away the pauses the narrator actually took. Slow takes are sped up as far
  as ×1.22.
- **What gets watched.** Of 340 top long-form story videos since June 2025 (YouTube API), true stories dominate:
  MrBallen gets about 2M views a video, then true crime and "true horror stories, animated". Invented literary fiction
  like ours is absent.
- **Why scenes are rejected.** Painted text causes 50-65% of rejections (ep009-012), because the stories centre on
  documents. 21 of ep012's 71 prompts show paper. Painted steam is second. With only 2 candidates a round, ep012 shipped
  16 flawed "least bad" pictures.

## Goals

1. **Research first.** Each episode is a real, documented mystery at least 50 years old. Topics are chosen by the
   audience demand YouTube shows, and episodes never repeat a topic. Facts come from fetched sources (Wikipedia, the
   article and its key links) and are written into a fact sheet before any writing starts.
2. **A storyteller, not a novelist.** The story is spoken to the listener, MrBallen-style:
   - a cold open at the strangest moment;
   - "here's what we know";
   - cliffhangers that hold back the answer;
   - plain, conversational spoken English with feeling.
   Facts stay true. Every documented quote is marked as said. Theories are named as theories. No invented dialogue is
   presented as fact.
3. **A fact check** replaces the old continuity check: every claim in the story is tested against the fact sheet, and
   unsupported claims are fixed or cut. The sources are listed in the description.
4. **A human narrator.**
   - a storyteller direction;
   - scene clips cut in the middle of the narrator's own pause and played back to back, so the natural pauses survive;
   - speed-up capped at ×1.10;
   - voice samples with the new direction, put on Drive for the owner to choose by ear.
5. **Fewer rejected pictures.**
   - Prompts never ask for readable writing: paper is shown closed, folded, from a distance or blank.
   - No steam or smoke is painted.
   - 4 candidates per round instead of 2 (more GPU time; the owner chose quality over GPU time).

## Non-goals

- Recent crimes or living private people: the topic must be at least 50 years old, with no living victims named.
- Grounded web search: Wikipedia is the free, reliable backbone. Search can be added later.
- A different TTS engine. Gemini stays until the owner has heard the samples.

## Approaches considered

- **Gemini researches from memory.** Rejected: it hallucinates facts, and a true-story channel lives on accuracy.
- **Gemini with Google Search grounding.** Rejected: its free quota is uncertain on our keys, and the cited sources are
  snippets.
- **Fetched Wikipedia articles feed a fact sheet. Chosen.** It is free and stable, it gives full article text, and
  every fact traces to a source.

## Design

- `pipeline/research.py`
  - `wiki_search` and `wiki_text` call the MediaWiki API with a generic User-Agent.
  - `yt_demand(topic)` returns the top views and count of existing videos on the topic.
  - `pick_topic(history)`:
    - Gemini proposes 10 candidates (name, Wikipedia title, year, hook).
    - It keeps those at least 50 years old whose article exists, has at least 12k characters, and is not in history.
    - It ranks them by demand.
  - `dossier(topic)` returns the main article plus up to 3 linked articles, capped at 60k characters in total.
  - `fact_sheet(dossier)` returns JSON: timeline, people (with looks), places, facts with sources, documented quotes,
    unknowns and theories.
- `pipeline/story.py`
  - new RULES for a true-story storyteller;
  - `concept()` is replaced by research, then an outline drawn from the fact sheet;
  - drafts and rewrites see the fact sheet;
  - `check()` becomes a fact check;
  - `package()` adds sources to the description and says "true story" honestly.
- `pipeline/kernels.py`: 4 seeds per round, and a STYLE line forbidding lettering and steam.
- `pipeline/voice.py`: the new DIRECTION, natural-pause cuts (no trim inside a passage), and pace capped at ×1.10.

## Left to the builder

Prompt wording, demand-scoring details, and how many linked articles to pull, within the caps above.
