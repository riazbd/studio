"""The last step of an episode, on a Kaggle CPU machine (no time limit worth worrying about, no GPU quota):
  1. the sound: narration + each shot's real recorded ambience (mixed by its physics) + music that steps back under
     the voice, mastered to -14 LUFS;
  2. Remotion renders the film (crossfades, title, captions on exact sentence timings);
  3. the film goes to Drive and to YouTube (unlisted, with captions and thumbnail); bulky leftovers are cleared."""
import glob
import json
import os
import random
import shutil
import subprocess
import sys

import numpy as np

from . import drive, gem, shorts, tg, youtube
from .story import spoken
from .config import (CHANNEL_LINE, CHANNEL_TAGS, COMMENT, HASHTAGS, PLAYLIST_ABOUT, PLAYLIST_TITLE, PRIVACY,
                     ROOT)

sys.path.insert(0, str(ROOT / "spike"))
XF = 1.0
FPS = 30


def _find(roots):
    sfx = next((os.path.dirname(m) for r in roots for m in sorted(glob.glob(f"{r}/**/manifest.json", recursive=True))
                if os.path.isdir(os.path.join(os.path.dirname(m), "rain")) or "sfx" in m), None)
    music = next((os.path.dirname(os.path.normpath(c)) for r in roots for c in sorted(glob.glob(f"{r}/**/calm/", recursive=True))
                  if glob.glob(os.path.join(c, "*.mp3"))), None)
    return sfx, music


def _unpack(a, dest="/tmp/assets"):
    import tarfile, zipfile
    stem = os.path.basename(a).rsplit(".", 1)[0]
    arc = tarfile.open(a) if a.endswith(".tar") else zipfile.ZipFile(a)
    names = arc.getnames() if a.endswith(".tar") else arc.namelist()
    arc.extractall(dest if all(n.lstrip("./").startswith(stem) for n in names[:20]) else f"{dest}/{stem}")


def assets():
    """The sound library (real recorded ambience + music): from the owner's Drive (Studio/assets/sfx.zip, music.zip),
    or a Kaggle dataset if one is attached, or the owner's PC."""
    for a in glob.glob("/kaggle/input/**/*.tar", recursive=True) + glob.glob("/kaggle/input/**/*.zip", recursive=True):
        stem = os.path.basename(a).rsplit(".", 1)[0]
        if stem in ("sfx", "music") and not os.path.isdir(f"/tmp/assets/{stem}"):
            _unpack(a)
    roots = ["/tmp/assets", "/kaggle/input", str(ROOT / "assets")]
    sfx, music = _find(roots)
    if not sfx or not music:
        have = drive.ls(drive.folder("assets", drive.root()))
        for n in ("sfx.zip", "music.zip"):
            if n in have and not os.path.isdir(f"/tmp/assets/{n[:-4]}"):
                os.makedirs("/tmp/assets", exist_ok=True)
                local = f"/tmp/assets/{n}"
                drive.get(have[n]["id"], local)
                _unpack(local)
                os.remove(local)
        sfx, music = _find(roots)
    if not sfx or not music:
        raise RuntimeError(f"the sound library is missing (sfx: {sfx}, music: {music}): Studio/assets/sfx.zip and "
                           "music.zip should be on Drive")
    return sfx, music


def timeline(plan, vj, rdir):
    shots, narrs, t = [], [], 0.0
    for s in plan["scenes"]:
        name = f"scene_{s['id']:03d}"
        if not os.path.exists(os.path.join(rdir, f"{name}.mp4")) or name not in vj:
            continue
        v = vj[name]
        shots.append({"name": name, "start": t, "dur": v["seconds"]})
        narrs.append({"name": name, "startAt": t + v["lead"], "timing": v["timing"], "wav": v["wav"]})
        t += v["seconds"] - XF
    return shots, narrs, t + XF


def captions(narrs):
    caps = []
    for n in narrs:
        for ln in n["timing"]:
            caps.append({"start": round(n["startAt"] + ln["start"], 2), "end": round(n["startAt"] + ln["end"], 2),
                         "text": " ".join(spoken(ln["text"]).split())})
    return caps


def srt(caps, path):
    def ts(t):
        h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
        return f"{h:02d}:{m:02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}"
    with open(path, "w", encoding="utf-8") as f:
        for i, c in enumerate(caps, 1):
            f.write(f"{i}\n{ts(c['start'])} --> {ts(c['end'])}\n{c['text']}\n\n")


def sound(ep, plan, shots, narrs, total, log):
    import produce_final as pf
    from audio_engine import Library
    sfx, music = assets()
    pf.XF, pf.MUSIC = XF, music
    work = os.path.join(ep.dir, "final_work")
    os.makedirs(work, exist_ok=True)
    abs_narrs = [dict(n, wav=os.path.join(ep.dir, n["wav"])) for n in narrs]
    from audio_engine import SR
    pf.make_sound(ep.dir, work, os.path.join(ep.dir, "render"), Library(sfx), shots, abs_narrs, int(total * SR))
    master = os.path.join(work, "master.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(work, "mix.wav"),
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", master], check=True)
    track = random.Random(ep.name).choice(sorted(glob.glob(os.path.join(music, "sad" if glob.glob(os.path.join(music, "sad", "*.mp3")) else "calm", "*.mp3"))))
    return master, os.path.basename(track)[:-4]


def remotion(ep, plan, shots, total, master, caps, log):
    comp = "/tmp/composer"
    if not os.path.exists(comp):
        shutil.copytree(str(ROOT / "composer"), comp, ignore=shutil.ignore_patterns("node_modules", "out", "public", "test"))
    node = "/tmp/node/bin"
    env = dict(os.environ, PATH=node + ":" + os.environ["PATH"])
    if not os.path.exists(node + "/node"):
        subprocess.run("mkdir -p /tmp/node && curl -sL https://nodejs.org/dist/v22.11.0/node-v22.11.0-linux-x64.tar.xz | tar xJ -C /tmp/node --strip-components=1",
                       shell=True, check=True)
        subprocess.run("apt-get update -qq && apt-get install -y -qq libnss3 libdbus-1-3 libatk1.0-0 libgbm-dev libasound2 libxrandr2 "
                       "libxkbcommon-dev libxfixes3 libxcomposite1 libxdamage1 libatk-bridge2.0-0 libpango-1.0-0 libcairo2 libcups2 > /dev/null",
                       shell=True, check=False)
        subprocess.run(["npm", "ci", "--no-audit", "--no-fund", "--loglevel=error"], cwd=comp, env=env, check=True)
        subprocess.run(["npx", "remotion", "browser", "ensure"], cwd=comp, env=env, check=False)
    pub = os.path.join(comp, "public", ep.name)
    os.makedirs(pub, exist_ok=True)
    for s in shots:
        dst = os.path.join(pub, s["name"] + ".mp4")
        if not os.path.exists(dst):
            os.link(os.path.join(ep.dir, "render", s["name"] + ".mp4"), dst) if hasattr(os, "link") else shutil.copy(os.path.join(ep.dir, "render", s["name"] + ".mp4"), dst)
    shutil.copy(master, os.path.join(pub, "mix.wav"))
    props = {"fps": FPS, "title": plan["title"], "crossfade": XF, "narration": None, "narrations": [], "music": None,
             "shots": [{"src": f"{ep.name}/{s['name']}.mp4", "seconds": s["dur"]} for s in shots],
             "mix": f"{ep.name}/mix.wav", "captions": caps}
    pp = os.path.join(comp, "props_ep.json")
    json.dump(props, open(pp, "w"))
    out = os.path.join(ep.dir, "final.mp4")
    log(f"Remotion: {len(shots)} shots, {total / 60:.1f} min")
    subprocess.run(["npx", "remotion", "render", "src/index.ts", "Story", out, f"--props={pp}", f"--concurrency={os.cpu_count() or 4}",
                    "--crf=19", "--audio-codec=aac", "--audio-bitrate=192k", "--log=error"], cwd=comp, env=env, check=True)
    return out


def ffmpeg_film(ep, plan, shots, narrs, total, master):
    """Only if Remotion breaks: the same film with FFmpeg (the owner is told)."""
    import produce_final as pf
    work = os.path.join(ep.dir, "final_work")
    pf.XF = XF
    open(os.path.join(work, "captions.ass"), "w", encoding="utf-8").write(pf.captions(narrs, plan["title"], total))
    shutil.copy(master, os.path.join(work, "mix.wav"))
    pf.encode(ep.dir, work, os.path.join(ep.dir, "render"), shots, total)
    return os.path.join(ep.dir, "final.mp4")


def thumbnail(ep, plan, meta, out):
    """The most arresting scene, pushed in on its person, with the hook words beside them (pipeline/thumb.py)."""
    from . import thumb
    n = meta.get("thumbnail_scene") if isinstance(meta.get("thumbnail_scene"), int) else 1
    p = os.path.join(ep.dir, "images", f"scene_{n:03d}.png")
    if not os.path.exists(p):
        p = sorted(glob.glob(os.path.join(ep.dir, "images", "*.png")))[0]
    dp = os.path.join(ep.dir, "desc", os.path.basename(p)[:-4] + ".json")
    desc = json.load(open(dp)) if os.path.exists(dp) else {}
    return thumb.make(p, meta.get("thumbnail_text") or "", out, desc, [c.get("name", "") for c in plan.get("cast", [])])


def _clock(t):
    t = int(t)
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def chapter_lines(chapters, shots):
    """YouTube chapters: the first at 0:00, at least three, each at least 10 s long (else none at all)."""
    at = {s["name"]: s["start"] for s in shots}
    out = []
    for c in chapters or []:
        t = at.get(f"scene_{int(c['scene']):03d}")
        if t is None:
            continue
        t = 0.0 if not out else t
        if out and t - out[-1][0] < 10:
            continue
        out.append((t, c["title"]))
    if len(out) < 3 or (shots and shots[-1]["start"] + shots[-1]["dur"] - out[-1][0] < 10):
        return []
    return [f"{_clock(t)} {title}" for t, title in out]


def describe(meta, chapters, playlist_url, sub_url, credits, tags_line):
    """The description: the hook (all that shows before "more"), where to go next, the chapters, then the small print."""
    parts = [(meta.get("description") or "").strip()]
    nav = []
    if sub_url:
        nav.append(f"🔔 Subscribe for a new story every day: {sub_url}")
    if playlist_url:
        nav.append(f"▶ Every full story, newest first: {playlist_url}")
    if nav:
        parts.append("\n".join(nav))
    if chapters:
        parts.append("Chapters\n" + "\n".join(chapters))
    src = [f"- {x['title']}: {x['url']}" for x in meta.get("sources") or [] if x.get("url")]
    if src:
        parts.append("Sources\n" + "\n".join(src))
    parts.append(CHANNEL_LINE + "\n" + credits)
    parts.append(tags_line)
    return "\n\n".join(p for p in parts if p)


def hashtags(meta):
    got = [h if str(h).startswith("#") else "#" + str(h) for h in (meta.get("hashtags") or []) if str(h).strip()]
    got = ["#" + "".join(ch for ch in h[1:] if ch.isalnum()).lower() for h in got]
    return " ".join(dict.fromkeys([h for h in got if len(h) > 2][:2] + HASHTAGS))   # YouTube shows the first three


def youtube_title(plan, meta):
    t = " ".join(str(meta.get("youtube_title") or "").split())
    if t and plan["title"].lower() in t.lower() and len(t) <= 100:
        return t
    t = f"{plan['title']} | " + ("A True Mystery" if meta.get("sources") else "A Dark Psychological Story")
    return t if len(t) <= 100 else plan["title"]


def publish(ep, plan, meta, shots, track, log):
    """Upload the film with everything that helps it be found and watched; the extras never stop the upload."""
    from . import story
    chapters = meta.get("chapters")
    if chapters is None:
        try:
            chapters = story.chapters(plan)
        except Exception as e:
            log("chapters not made:", str(e)[:150]); chapters = []
        meta["chapters"] = chapters
        ep.save_json("meta.json", meta)
    pid = sub = None
    try:
        pid = youtube.playlist(PLAYLIST_TITLE, PLAYLIST_ABOUT, privacy=PRIVACY)
    except Exception as e:
        log("playlist unavailable:", str(e)[:200])
    try:
        sub = youtube.subscribe_url()
    except Exception as e:
        log("channel link unavailable:", str(e)[:200])
    credits = ("Narrated by an AI voice. Illustrations and animation are AI-assisted.\n"
               f"Music: {track} (YouTube Audio Library). Nature sounds: Freesound.org (CC0).")
    lines = chapter_lines(chapters, shots)
    desc = describe(meta, lines, f"https://www.youtube.com/playlist?list={pid}" if pid else None, sub, credits, hashtags(meta))
    title = youtube_title(plan, meta)
    tags = list(meta.get("tags") or []) if not isinstance(meta.get("tags"), str) else meta["tags"].split(",")
    log(f"upload: {title} | {len(lines)} chapters | playlist {'yes' if pid else 'no'}")
    vid = youtube.upload(ep.path("final.mp4"), title, desc, tags + CHANNEL_TAGS, privacy=PRIVACY)
    youtube.captions(vid, ep.path("captions.srt"))
    youtube.thumbnail(vid, ep.path("thumbnail.jpg"))
    try:                                    # a question under the video starts the conversation
        youtube.comment(vid, meta.get("comment") or COMMENT)
    except Exception as e:
        log("comment not posted:", str(e)[:200])
    if pid:
        try:
            youtube.add_to_playlist(pid, vid)
        except Exception as e:
            log("not added to the playlist:", str(e)[:200])
    try:                                    # the next story learns from how this one is watched
        hist = drive.get_json(ep.series, "log.json", [])
        for h in hist:
            if h.get("ep") == ep.name:
                h["video"] = vid
        drive.put_json(ep.series, "log.json", hist)
    except Exception as e:
        log("series log not updated:", str(e)[:150])
    return vid, title, pid, sub


def run(ep, args, log):
    ep.pull("plan.json", "meta.json", "voice.json", "voice__", "images__", "desc__", "render__", "youtube.json",
            "shorts.json", "short_")
    plan, meta, vj = ep.load_json("plan.json"), ep.load_json("meta.json", {}), ep.load_json("voice.json")
    shots, narrs, total = timeline(plan, vj, os.path.join(ep.dir, "render"))
    missing = len(plan["scenes"]) - len(shots)
    if missing:
        raise RuntimeError(f"{missing} scenes have no rendered shot or narration")
    yt = ep.load_json("youtube.json")
    if not yt:
        master, track = sound(ep, plan, shots, narrs, total, log)
        caps = captions(narrs)
        try:
            film = remotion(ep, plan, shots, total, master, caps, log)
            how = "Remotion"
        except Exception as e:
            log("Remotion failed:", str(e)[:300])
            tg.send(f"⚠️ {ep.name}: Remotion রেন্ডার ব্যর্থ হয়েছে ({str(e)[:150]}). এই পর্ব FFmpeg দিয়ে বানানো হচ্ছে।")
            film, how = ffmpeg_film(ep, plan, shots, narrs, total, master), "FFmpeg"
        srt(caps, ep.path("captions.srt"))
        thumbnail(ep, plan, meta, ep.path("thumbnail.jpg"))
        shutil.copy(film, ep.path("final.mp4")) if os.path.abspath(film) != os.path.abspath(ep.path("final.mp4")) else None
        title = plan["title"]
        drive_id = drive.put(ep.path("final.mp4"), ep.fid, f"{title}.mp4")
        ep.push("captions.srt", "thumbnail.jpg")
        vid, yt_title, pid, sub = publish(ep, plan, meta, shots, track, log)
        yt = {"id": vid, "url": f"https://youtu.be/{vid}", "drive": drive.link(drive_id), "assembled_with": how,
              "minutes": round(total / 60, 1), "title": yt_title, "playlist": pid, "subscribe": sub}
        ep.save_json("youtube.json", yt)
    # four vertical Shorts cut from the film; the orchestrator uploads them one by one at their times
    film = ep.path("final.mp4")
    if not os.path.exists(film) and yt.get("drive"):
        f = drive.ls(ep.fid).get(f"{plan['title']}.mp4")
        if f:
            drive.get(f["id"], film)
    if os.path.exists(film):
        try:
            sh = shorts.make(ep, plan, meta, shots, film, yt.get("url"), log)
            yt["shorts"] = len(sh.get("items", []))
        except Exception as e:
            log("shorts failed:", str(e)[:300])
            yt["shorts"] = 0
            tg.send(f"⚠️ {ep.name}: Shorts কাটা যায়নি ({str(e)[:150]}).")
        ep.save_json("youtube.json", yt)
    # the film and its record stay on Drive; candidate pictures and raw shots are cleared to keep Drive from filling
    for name, f in drive.ls(ep.fid).items():
        if name.startswith(("cands__", "render__")) and name.endswith((".png", ".mp4")):
            try:
                drive._req("DELETE", f"{drive.API}/{f['id']}")
            except Exception:
                pass
    return yt
