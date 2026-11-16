"""Three Shorts from every film (the owner, 14 Nov 2026: everything for reach, views and subscribers, by itself; 16 Nov:
one a film is too few). The first is the film's opening and goes public with it; two more are moments from inside the
film that stand alone, each with its own title, and go public one a day after it (pipeline.housekeeping.shorts).

Each is cut stood upright: the picture in the middle on a blurred fill of itself, the title above,
the words below a few at a time, ending on a whole sentence under a minute, then a line sending the viewer to the full
story. It goes up private with the film's link first in its description, and goes public with the film. Nothing here may
stop the film: without a Short the film still goes out."""
import subprocess
from pathlib import Path

from studio.core import jsonio
from studio.core.errors import LLMError, QuotaExhausted
from studio.core.timing import sentence_times
from studio.providers import llm, youtube

LONGEST = 58.0  # seconds of speech; Shorts under a minute are watched to the end most
SHORTEST = 15.0
INSIDE = 20.0  # seconds at least of a moment from inside the film: less is not a story
MORE = 2  # Shorts beyond the opening
TITLE = 60
MODELS = ("gemini-3.6-flash", "gemini-3.5-flash-lite")
PICK = """These are the numbered sentences of a documentary narration, each with when it is spoken. Choose {n} moments to cut
as YouTube Shorts: each a run of whole sentences, 25 to 55 seconds long, that stands on its own for someone who has seen
nothing else. It starts on something surprising (a number, a claim, a strange fact), never on "this", "he", "but" or
anything that needs what came before, and ends on a turn or an answer. Not the first minute: the film's opening is
already a Short. The moments must not overlap. Give each a title under {title} characters, a claim a viewer would stop
for, true to its sentences, no question mark.
Return JSON: {{"moments": [{{"from": 0, "to": 0, "title": "..."}}]}}

{lines}"""
PICKED = {"type": "object", "properties": {"moments": {"type": "array", "items": {"type": "object", "properties": {
    "from": {"type": "integer"}, "to": {"type": "integer"}, "title": {"type": "string"}}, "required": ["from", "to", "title"]}}},
    "required": ["moments"]}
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


def _span(times: list[tuple[float, float]], i: int, j: int, seconds: float) -> tuple[float, float] | None:
    """Sentences i to j, ended early on a whole sentence so the speech stays under LONGEST; None when under INSIDE."""
    if not 0 <= i < len(times):
        return None
    start, end = times[i][0], None
    for k in range(i, min(max(j, i), len(times) - 1) + 1):
        if times[k][1] - start > LONGEST:
            break
        end = times[k][1]
    if end is None or end - start < INSIDE:
        return None
    return round(start, 3), round(min(seconds, end + TAIL), 3)


def _picked(script: dict, times: list[tuple[float, float]], seconds: float) -> list[dict]:
    sentences = [s["text"] for c in script["chapters"] for s in c["sentences"]]
    lines = "\n".join(f"{i} [{a:.0f}-{b:.0f} s]: {t}" for i, (t, (a, b)) in enumerate(zip(sentences, times)))
    try:
        got = llm.complete(PICK.format(n=MORE, title=TITLE, lines=lines), json_schema=PICKED, temperature=0.3, models=MODELS)
    except LLMError:
        return []
    out = []
    for m in llm.keyed(got, "moments").get("moments", []) if isinstance(got, (dict, list)) else []:
        if not isinstance(m, dict) or not isinstance(m.get("from"), int) or not isinstance(m.get("to"), int):
            continue
        span = _span(times, m["from"], m["to"], seconds)
        title = " ".join(str(m.get("title") or "").split())
        if span:
            out.append({"start": span[0], "end": span[1], "title": title if 0 < len(title) <= TITLE and not title.endswith("?") else ""})
    return out


def _chapters(script: dict, times: list[tuple[float, float]], seconds: float) -> list[dict]:
    """With no model, the openings of the film's later chapters: each chapter begins on a new piece of the story."""
    out, n = [], 0
    for c in script["chapters"]:
        if n:
            span = _span(times, n, n + len(c["sentences"]) - 1, seconds)
            if span:
                out.append({"start": span[0], "end": span[1], "title": ""})
        n += len(c["sentences"])
    return out


def moments(script: dict, words: list[dict], seconds: float, title: str) -> list[dict]:
    """The film's opening, then up to MORE moments from inside it that overlap nothing already chosen."""
    a, b = window(script, words, seconds)
    out = [{"start": a, "end": b, "title": title}]
    times = sentence_times(script, words, seconds)
    if seconds - b < INSIDE:
        return out  # no room for another: no model is asked
    for m in _picked(script, times, seconds) or _chapters(script, times, seconds):
        if len(out) > MORE:
            break
        if all(m["end"] <= o["start"] or m["start"] >= o["end"] for o in out):
            out.append({**m, "title": m["title"] or title})
    return out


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


def _meta(p, long_id: str, title: str = "") -> dict:
    pack = p.steps.get("package") or {}
    summary = (pack.get("description") or "").split("\n\n", 1)[0]
    tags = list(pack.get("tags") or [])
    return {"title": (title or pack.get("title") or p.title or p.id)[:100],
            "description": f"The full story: https://youtu.be/{long_id}\n\n{summary}\n\n#Shorts"[:4800], "tags": tags}


def run(store, p) -> dict:
    """Uploads each Short private, saved at once so a retry never uploads one twice; the moments are kept on disk so a retry
    never asks the model again. A Short that cannot be cut or is refused ends the run: the film goes on with those made."""
    step = p.steps.get("short") or {}
    if step.get("video_id") and "videos" not in step:
        return step  # a film made before there were three
    wd = store.workdir(p)
    script, voice = jsonio.read(wd / "script.json", None), jsonio.read(wd / "audio" / "words.json", None)
    if not (wd / "final.mp4").exists() or not script or not voice or not voice.get("words"):
        return step if step.get("video_id") else {"video_id": None, "why": "no film, script or timed words to cut a Short from"}
    title = (p.steps.get("package") or {}).get("title") or p.title or p.id
    planned = jsonio.read(wd / "shorts.json", None)
    if planned is None:
        planned = moments(script, voice["words"], voice["seconds"], title)
        jsonio.write(wd / "shorts.json", planned)
    made = list(step.get("videos") or [])
    for m in planned[len(made):]:
        try:
            clip = make(wd, m["title"], voice["words"], m["start"], m["end"])
        except Exception as e:  # noqa: BLE001 - a Short that could not be cut never stops its film
            return {**step, "video_id": step.get("video_id"), "why": f"not cut: {e}"[:300]}
        try:
            video_id = youtube.upload(store.channel, clip, _meta(p, p.steps["upload"]["video_id"], m["title"]))
        except QuotaExhausted:
            raise
        except Exception as e:  # noqa: BLE001 - a refusal: the film goes on with the Shorts it has
            return {**step, "video_id": step.get("video_id"), "why": f"not uploaded: {e}"[:300]}
        made.append({"video_id": video_id, "start": m["start"], "end": m["end"], "title": m["title"]})
        store.mark(p, "short", video_id=made[0]["video_id"], videos=made, seconds=round(made[0]["end"] - made[0]["start"], 2))
        step = p.steps["short"]
        clip.unlink(missing_ok=True)
    return p.steps.get("short") or {"video_id": None, "why": "nothing to cut"}
