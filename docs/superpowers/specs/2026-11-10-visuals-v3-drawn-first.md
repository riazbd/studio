# Visuals v3: drawn first, with variety enforced by code

## Why

We made eight pilots of Black Wednesday on 9–10 Nov 2026. Almost every fault came from one of two places:

- **Pictures we do not control.** Commons search returned:
  - the wrong building (Bundesbank branches in Ulm and Oldenburg);
  - the right building on an event day (the Treasury under purple lights, the Treasury with bicycles);
  - unrelated places (Canada House);
  - the same photo two or three times.

  Stock video brought a man cheering at a laptop.
- **A planner whose plan changes every run.** Gemini's plan was different each time, and each run broke in a new way:
  - five flights into the same map;
  - a person named over a building;
  - six headlines in a minute;
  - one photo held for 11 s.

The owner asked for the problem to be removed, not managed: no stock, a creative video, and any risk solved by code (10 Nov 2026).

## Decision

Pictures from outside the code come only from the most reliable source, and only for people. Everything else is drawn by code from the film's facts.

| Source | Used for | Why it is safe |
|---|---|---|
| Wikipedia lead image of a person (via its Commons file, licence-checked) | portraits | Editors chose it as that person's picture. It is one file per person, not a search. |
| Natural Earth | maps | Public domain. Drawn by code. |
| Code | everything else | Nothing can be wrong except numbers, and numbers are already checked against the facts. |

Archive photos of buildings and places, and all stock video, are removed from the planner.

## Scene kinds (each is a drawn, designed template with internal variation)

1. **map**: the existing flight, lit country and cities; a route; countries coloured by a value.
2. **portrait**: the Wikipedia lead photo, framed, with name and role.
3. **counter**: one number counting to its value, with what it measures.
4. **bars**: 2–5 values compared.
5. **line**: a value over time, drawn left to right, with its turning point marked.
6. **versus**: two sides (who won and who lost, before and after), each with its number.
7. **timeline**: dated events placed on a line as they are said.
8. **flow**: money moving from one actor to another (icons and an animated stream with its amount). For example, reserves leaving the Bank, or Soros's profit.
9. **document**: the source's own sentence with the key words marked. This is the current headline.
10. **icons**: a scene built from a vetted open icon set, telling an action ("traders sell", "the Bank buys") with one icon per actor and arrows.
11. **title**: the chapter question, set large.
12. **ranking**: ordered items, revealed one by one.

The planner chooses a kind and fills it with names and numbers. Code places, times and animates everything. A planned number no fact holds is refused, as now.

## Variety, enforced by code (the owner: "risk must be solved by code")

YouTube penalises mass-produced, templated content. The answer is rules that run on every film:

- **Look per film.** Each film draws a palette, a type pairing, a map style and a chart style from fixed sets, and never repeats the combination of its last N films. The choice is recorded in the film's state.
- **Mix within a film.**
  - No kind twice in a row.
  - No kind over 25% of runtime.
  - At least 4 distinct kinds in every minute.
  - Portraits only where the story names a person.

  If the plan breaks a rule, code changes the offending scenes to the best allowed kind before rendering.
- **Similarity check against past films.** After render, the check compares the film with every published and queued film on two measures:
  - perceptual hashes of one frame every 2 s;
  - the sequence of scene kinds.

  A film too close to an earlier one is held, like a film with a wrong number, and its look is redrawn.
- **Internal variation per kind.** Each kind has several layouts (left, right or centred; dark or paper ground; horizontal or vertical bars). They are chosen by position and seed, never the same layout twice in a row.

## What stays from v2

- Script gates.
- Voice.
- Word-timed overlays.
- The one-map-per-flight rule.
- The names-on-faces rule.
- Headline spacing.
- Music and effects mix.
- Pace measurement and check.
- Grade.
- Thumbnails: material changes to portraits and drawn scenes.

## Non-goals

- AI-generated images of real people or events.
- Stock footage or stock photos.
- Paid tools.
- Claude in the production line.

## Done when

A pilot of Black Wednesday:

1. passes every check in code;
2. has been watched frame by frame;
3. has been approved by the owner.
