"""A Short from every film (the owner, 14 Nov 2026: everything for reach, views and subscribers, by itself).

The film's own opening, its hook, stood upright: the picture in the middle on a blurred fill of itself, the title above,
the words below a few at a time, ending on a whole sentence under a minute, then a line sending the viewer to the full
story. It goes up private with the film's link first in its description, and goes public with the film. Nothing here may
stop the film: without a Short the film still goes out."""
import subprocess
from pathlib import Path

from studio.core import jsonio
from studio.core.errors import QuotaExhausted
from studio.core.timing import sentence_times
from studio.providers import youtube

LONGEST = 58.0  # seconds of speech; Shorts under a minute are watched to the end most
SHORTEST = 15.0
TAIL = 0.6  # the last word rings out
CAPTION_WORDS = 3
END_LINE = "The full story is on the channel"
END_SECONDS = 2.5
W, H = 1080, 1920
FONTS = Path(__file__).parent / "page" / "fonts"
FONT = "Barlow Condensed ExtraBold"
STYLE = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n\n[V4+ Styles]\n"
         "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, "
         "StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
         f"Style: Title,{FONT},96,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,6,2,8,70,70,250,1\n"
         f"Style: Words,{FONT},104,&H0000E5FF,&H0000E5FF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,7,2,2,60,60,360,1\n\n"
         "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")


def _ff() -> str:
    import imageio_ffmpeg  # only the machines that render have it
    return imageio_ffmpeg.get_ffmpeg_exe()


def window(script: dict, words: list[dict], seconds: float) -> tuple[float, float]:
    """From the start to the end of the last whole sentence inside LONGEST."""
    end = 0.0
    for _, b in sentence_times(script, words, seconds):
        if b > LONGEST:
            break
        end = b
    return 0.0, min(seconds, max(end, min(SHORTEST, seconds)) + TAIL)


def cues(words: list[dict], start: float, end: float) -> list[tuple[float, float, str]]:
    """A few words at a time, a new group at a sentence's pause; each shown until the next begins."""
    said = [w for w in words if start <= w["start"] < end]
    groups, cur = [], []
    for w in said:
        cur.append(w)
        if len(cur) >= CAPTION_WORDS or w["word"].strip()[-1:] in ".,;:?!":
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    out = []
    for i, g in enumerate(groups):
        until = groups[i + 1][0]["start"] if i + 1 < len(groups) else g[-1]["end"] + TAIL
        out.append((g[0]["start"] - start, min(until, end) - start, " ".join(w["word"].strip() for w in g)))
    return out


def _clock(t: float) -> str:
    cs = int(round(max(0.0, t) * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _ass(title: str, words: list[dict], start: float, end: float) -> str:
    clean = lambda s: s.replace("{", "(").replace("}", ")").replace("\n", " ")  # noqa: E731
    d = end - start
    lines = [f"Dialogue: 0,{_clock(0)},{_clock(d - END_SECONDS)},Title,,0,0,0,,{clean(title)}",
             f"Dialogue: 0,{_clock(d - END_SECONDS)},{_clock(d)},Title,,0,0,0,,{END_LINE}"]
    lines += [f"Dialogue: 0,{_clock(a)},{_clock(b)},Words,,0,0,0,,{clean(text)}" for a, b, text in cues(words, start, end)]
    return STYLE + "\n".join(lines) + "\n"


def _quoted(path: Path) -> str:
    return "'" + path.resolve().as_posix().replace(":", "\\:") + "'"


def make(wd: Path, title: str, words: list[dict], start: float, end: float) -> Path:
    d = end - start
    (wd / "short.ass").write_text(_ass(title, words, start, end), encoding="utf-8")
    out = wd / "short.mp4"
    graph = (f"[0:v]split[a][b];[a]scale=-2:{H},crop={W}:{H},gblur=sigma=40,eq=brightness=-0.2[bg];[b]scale={W}:-2[fg];"
             f"[bg][fg]overlay=0:(H-h)/2,subtitles=short.ass:fontsdir={_quoted(FONTS)},fade=t=out:st={d - .4:.2f}:d=0.4,setsar=1,format=yuv420p[v]")
    subprocess.run([_ff(), "-y", "-loglevel", "error", "-ss", f"{start:.2f}", "-t", f"{d:.2f}", "-i", "final.mp4", "-filter_complex", graph,
                    "-map", "[v]", "-map", "0:a", "-af", f"afade=t=out:st={d - .4:.2f}:d=0.4", "-r", "30", "-c:v", "libx264", "-preset", "medium",
                    "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out.name], check=True, cwd=wd, capture_output=True)
    return out


def _meta(p, long_id: str) -> dict:
    pack = p.steps.get("package") or {}
    summary = (pack.get("description") or "").split("\n\n", 1)[0]
    tags = list(pack.get("tags") or [])
    return {"title": (pack.get("title") or p.title or p.id)[:100],
            "description": f"The full story: https://youtu.be/{long_id}\n\n{summary}\n\n#Shorts"[:4800], "tags": tags}


def run(store, p) -> dict:
    if (p.steps.get("short") or {}).get("video_id"):
        return p.steps["short"]
    wd = store.workdir(p)
    script, voice = jsonio.read(wd / "script.json", None), jsonio.read(wd / "audio" / "words.json", None)
    if not (wd / "final.mp4").exists() or not script or not voice or not voice.get("words"):
        return {"video_id": None, "why": "no film, script or timed words to cut a Short from"}
    try:
        start, end = window(script, voice["words"], voice["seconds"])
        clip = make(wd, (p.steps.get("package") or {}).get("title") or p.title or p.id, voice["words"], start, end)
    except Exception as e:  # noqa: BLE001 - a Short that could not be cut never stops its film
        return {"video_id": None, "why": f"not cut: {e}"[:300]}
    try:
        video_id = youtube.upload(store.channel, clip, _meta(p, p.steps["upload"]["video_id"]))
    except QuotaExhausted:
        raise
    except Exception as e:  # noqa: BLE001 - a refusal: the film goes on without its Short
        return {"video_id": None, "why": f"not uploaded: {e}"[:300]}
    store.mark(p, "short", video_id=video_id, seconds=round(end - start, 2))  # saved at once: a retry never uploads twice
    clip.unlink(missing_ok=True)
    return p.steps["short"]
