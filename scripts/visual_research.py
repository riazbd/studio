"""What the screen does in the films that break out (17 Nov 2026; the owner: "every screen must change, no screen like now").
The first films were voice over a slideshow of still pictures; this measures, by Gemini watching, what the breakout
videos of young channels in our niche, and the most watched animated explainers, put on screen second by second.

    uv run python scripts/visual_research.py pick <census.json> <out dir>    # the videos to watch
    uv run python scripts/visual_research.py watch <out dir>                 # Gemini watches each (resumable)
    uv run python scripts/visual_research.py sum <out dir>                   # what they share, against our film
"""
import json
import statistics
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from studio.providers import llm, youtube_public

NICHE = 16  # breakouts from the census: young channels' videos far above their own median
CREATIVE = 3  # the most watched of each animated-explainer search
QUERIES = ["animated documentary explained", "2d animated explainer economics", "paper cutout animation documentary",
           "animated story how money works", "illustrated documentary animation history", "motion graphics documentary explained"]
WINDOWS = ((0, 180), (0.5, 120))  # the first three minutes, where half our viewers left, and two minutes from the middle
# Watching is judgement: the best two flash models only, never a lite one; busy or spent, the watch waits and tries again.
WATCHERS = ["gemini-3.8-flash", "gemini-3.5-flash"]
REST_S = 600

WATCH = """You are a film editor studying why this YouTube video holds viewers. Watch closely, second by second.
Return JSON only:
{"face_on_camera": "none|some|host-led",
 "visual_mix": {"live_footage": 0, "archival_footage": 0, "stock_footage": 0, "2d_animation": 0, "3d_animation": 0,
                "motion_graphics": 0, "still_pictures": 0, "maps": 0, "screen_text_cards": 0, "other": 0},
 "motion_share": 0,
 "cuts_per_minute": 0,
 "recurring_character": "none, or who/what and how it is drawn and moves",
 "first_30s": ["each shot of the first 30 seconds: what is on screen, what moves, what is heard"],
 "attention_devices": ["concrete devices that keep a viewer watching: reveals, questions, sound, pacing, jokes ..."],
 "how_numbers_are_shown": "how figures, money and data appear on screen",
 "sound": "music, effects, silence: how they are used",
 "distinctive": "what this channel does on screen that others do not",
 "buildable": "which parts a small automated studio (AI-drawn pictures, code-made animation, an AI voice, no camera) could make, and which it could not"}
visual_mix: percent of screen time, summing to 100. motion_share: percent of screen time where something on screen
really moves (animation, footage, objects moving), not counting a slow zoom or pan over a still picture."""

SUM = """These are notes from watching the first three minutes and a middle section of YouTube videos that broke out:
young channels' economics and business videos far above their own usual views, and the most watched animated
explainers. Our channel's film for comparison: 91 shots in about 9 minutes, all still pictures with a slow zoom
(18 AI ink-and-watercolour drawings, 30 Wikimedia photos, 14 Wikipedia text cards, 8 maps, 6 portraits, 15 charts and
cards), an AI narrator, soft music; half its viewers left in the first 90 seconds. The owner calls it "pictures
stitched together" and wants every screen to be new and creative.

Write for the person who will rebuild the film's visuals, plainly, with numbers from the notes:
1. What the breakout videos' screens have in common (motion share, cuts per minute, characters, how numbers appear, sound).
2. How their first 30 seconds work, compared with ours.
3. The distinctive ideas worth taking, and from which video.
4. A concrete new screen grammar for our channel that an automated studio can build (AI-drawn pictures on a free GPU,
   code-made animation, an AI voice, no camera, no stock footage): every kind of screen it would use, how each moves,
   and what share of the film each takes. Nothing in it may be a still picture with a slow zoom.
5. What it must not do, from what the notes show fails.

Notes:
"""


def _videos(x, out: list) -> None:
    if isinstance(x, dict):
        v = x.get("videoRenderer")
        if isinstance(v, dict) and v.get("videoId"):
            views = "".join(c for c in str((v.get("viewCountText") or {}).get("simpleText", "")) if c.isdigit())
            title = "".join(r.get("text", "") for r in (v.get("title") or {}).get("runs", []))
            out.append({"id": v["videoId"], "title": title, "views": int(views or 0), "why": "creative"})
        for y in x.values():
            _videos(y, out)
    elif isinstance(x, list):
        for y in x:
            _videos(y, out)


def pick(census: Path, out: Path) -> None:
    c = json.loads(census.read_text(encoding="utf-8"))
    rows = []
    for ch, vs in c["videos"].items():
        if len(vs) < 5:
            continue
        median = statistics.median(v["views"] for v in vs) or 1
        rows += [{"id": v["id"], "title": v["title"], "views": v["views"], "seconds": v["seconds"], "channel": ch,
                  "ratio": round(v["views"] / median, 1), "why": "niche breakout"}
                 for v in vs if 360 <= v["seconds"] <= 1800 and v["views"] >= 50_000]
    rows.sort(key=lambda r: -r["ratio"])
    chosen, seen = [], set()
    for r in rows:
        if r["channel"] not in seen:
            seen.add(r["channel"])
            chosen.append(r)
    chosen = chosen[:NICHE * 2]  # Gemini drops the off-niche ones (news, full films) when it watches
    after = datetime.now(timezone.utc) - timedelta(days=365)
    for q in QUERIES:
        found = []
        _videos(youtube_public._site_post({"query": q, "params": youtube_public.site_filter("views", after)}), found)
        chosen += sorted(found, key=lambda v: -v["views"])[:CREATIVE]
    chosen = list({v["id"]: v for v in chosen}.values())
    out.mkdir(parents=True, exist_ok=True)
    (out / "candidates.json").write_text(json.dumps(chosen, indent=1, ensure_ascii=False), encoding="utf-8")
    print(len(chosen), "videos")


def _ask(video_id: str, start: int, seconds: int):
    body = {"contents": [{"parts": [
        {"file_data": {"file_uri": f"https://www.youtube.com/watch?v={video_id}"},
         "video_metadata": {"start_offset": f"{start}s", "end_offset": f"{start + seconds}s"}},
        {"text": WATCH}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json", "mediaResolution": "MEDIA_RESOLUTION_LOW"}}

    def accept(text):
        try:
            return json.loads(text)
        except ValueError:
            return None
    return llm.generate(body, accept, models=WATCHERS)


def watch(out: Path) -> None:
    done = out / "watched.jsonl"
    have = {json.loads(line)["id"] for line in done.read_text(encoding="utf-8").splitlines()} if done.exists() else set()
    for v in json.loads((out / "candidates.json").read_text(encoding="utf-8")):
        if v["id"] in have:
            continue
        length = v.get("seconds") or 600
        notes = []
        for at, span in WINDOWS:
            start = int(at if at >= 1 else length * at)
            for _ in range(36):  # six hours of rests at most
                note = _ask(v["id"], start, span)
                if note:
                    break
                print("no answer yet", v["id"], flush=True)
                time.sleep(REST_S)
            notes.append(note)
        with done.open("a", encoding="utf-8") as f:
            f.write(json.dumps({**v, "notes": notes}, ensure_ascii=False) + "\n")
        print("watched", v["id"], v["title"][:60], flush=True)


def summarize(out: Path) -> None:
    notes = (out / "watched.jsonl").read_text(encoding="utf-8")
    text = llm.generate({"contents": [{"parts": [{"text": SUM + notes}]}], "generationConfig": {"temperature": 0.3}},
                        lambda t: t or None, models=WATCHERS)
    (out / "findings.md").write_text(text or "", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    mode, rest = sys.argv[1], [Path(x) for x in sys.argv[2:]]
    {"pick": lambda: pick(*rest), "watch": lambda: watch(*rest), "sum": lambda: summarize(*rest)}[mode]()
