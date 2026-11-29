"""The four Shorts of an episode: cut from the finished film (45-60 s, vertical 1080x1920, the full frame over a
soft blurred background so nothing is lost), then uploaded one at a time, unlisted, at the times the producer picks.
Cutting happens in the final step (the film and ffmpeg are already there); uploading happens in its own short kernel,
started by the orchestrator at each scheduled time."""
import json
import os
import subprocess
import time

from . import youtube
from .config import CHANNEL_TAGS, PRIVACY, SHORT_HASHTAGS

SHORT_SECONDS = 50
SPOTS = (0.10, 0.34, 0.58, 0.82)      # where in the film each Short begins (fraction of the runtime)
TAGS = ["shorts", "animated story", "narrated story", "audio story"]


def _duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", path],
                       capture_output=True, text=True, check=True)
    return float(json.loads(r.stdout)["format"]["duration"])


def _hook(scene, limit=78):
    """The first sentence of the scene's narration, short enough for a title."""
    from .story import spoken
    text = " ".join(spoken((scene or {}).get("text", "")).split())
    if not text:
        return ""
    cut = text[:limit]
    if len(text) > limit:
        cut = cut.rsplit(" ", 1)[0].rstrip(",;:")
    return cut


def _pick(shots, total, i):
    """A start time for Short i: the scene nearest its spot in the film, with 50 s left to play."""
    want = total * SPOTS[i % len(SPOTS)]
    shot = min(shots, key=lambda s: abs(s["start"] - want))
    start = max(0.0, shot["start"])
    if total - start < SHORT_SECONDS + 1:
        start = max(0.0, total - SHORT_SECONDS - 1)
    return round(start, 2), round(min(SHORT_SECONDS, total - start - 1), 2)


def _cut(film, start, seconds, out):
    vf = ("[0:v]split=2[bg][fg];"
          "[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:2[bgb];"
          "[fg]scale=1080:-2[fgs];[bgb][fgs]overlay=(W-w)/2:(H-h)/2[v]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{start:.2f}", "-t", f"{seconds:.2f}", "-i", film,
                    "-filter_complex", vf, "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out],
                   check=True)


def _tags(meta):
    """The story's tags plus the Shorts tags, as a list even if Gemini answered with one string."""
    tags = meta.get("tags") or []
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]
    return list(dict.fromkeys(list(tags) + TAGS))[:30]


def make(ep, plan, meta, shots, film, url, log):
    """Cut the four Shorts and leave their titles and descriptions in shorts.json (already made ones are kept)."""
    have = ep.load_json("shorts.json")
    if have and all(os.path.exists(os.path.join(ep.dir, i["file"])) for i in have.get("items", [])):
        return have
    if not shots or not os.path.exists(film):
        raise RuntimeError("the film or its shot timings are missing")
    total = _duration(film)
    if total < SHORT_SECONDS + 2:
        raise RuntimeError(f"the film is only {total:.0f}s; too short for a Short")
    scenes = {f"scene_{s['id']:03d}": s for s in plan.get("scenes", [])}
    tags = _tags(meta) + CHANNEL_TAGS
    try:
        sub = youtube.subscribe_url()
    except Exception as e:
        log("channel link unavailable:", str(e)[:150]); sub = None
    items = []
    for i in range(4):
        start, seconds = _pick(shots, total, i)
        name = f"short_{i + 1}.mp4"
        out = ep.path(name)
        _cut(film, start, seconds, out)
        got = _duration(out)
        if got < SHORT_SECONDS * 0.9:
            raise RuntimeError(f"{name} is only {got:.0f}s")
        shot = min(shots, key=lambda s: abs(s["start"] - start))
        hook = _hook(scenes.get(shot["name"])) or plan["title"]
        lines = [f"▶ Watch the full story: {url}"] if url else []      # first, so it shows without "more"
        lines.append((meta.get("description") or "").strip())
        if sub:
            lines.append(f"🔔 A new dark story every day: {sub}")
        lines.append("Narrated by an AI voice. Illustrations and animation are AI-assisted.\n" + " ".join(SHORT_HASHTAGS))
        desc = "\n\n".join(l for l in lines if l)
        items.append({"slot": i + 1, "file": name, "start": start, "seconds": round(got, 2),
                      "title": f"{hook} #shorts"[:100],
                      "description": desc[:4900],
                      "tags": tags})
        ep.push(name)
        log(f"short {i + 1}: {start:.1f}s + {got:.0f}s -> {items[-1]['title']}")
    data = {"film": os.path.basename(film), "total": round(total, 2), "items": items}
    ep.save_json("shorts.json", data)
    return data


def upload(ep, args, log):
    """Upload one Short (args['slot']) to YouTube, unlisted; a second run of the same slot does nothing."""
    slot = int(args.get("slot", 1))
    ep.pull("shorts.json", "shorts_uploaded.json")
    data = ep.load_json("shorts.json")
    if not data:
        raise RuntimeError("shorts.json is missing")
    item = next((i for i in data.get("items", []) if i["slot"] == slot), None)
    if not item:
        raise RuntimeError(f"shorts.json has no slot {slot}")
    done = ep.load_json("shorts_uploaded.json", {})
    if str(slot) in done:
        return {"slot": slot, **done[str(slot)], "already": True}
    ep.pull(item["file"])
    log(f"uploading short {slot}: {item['title']}")
    vid = youtube.upload(ep.path(item["file"]), item["title"], item["description"], item["tags"], privacy=PRIVACY)
    rec = {"id": vid, "url": f"https://youtu.be/{vid}", "title": item["title"], "uploaded_at": time.time()}
    done[str(slot)] = rec
    ep.save_json("shorts_uploaded.json", done)
    log(f"short {slot} uploaded: {rec['url']}")
    return {"slot": slot, **rec}
