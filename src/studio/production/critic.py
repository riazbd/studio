"""The critic (15 Nov 2026; the owner: "do not declare a film production-ready merely because rendering completed"). After
the render, a model looks at contact sheets of the finished film, a frame every few seconds from first to last, and
says what a viewer would: a slideshow of cards, repeated pictures, pictures unrelated to the words, broken frames. It
never stops the film (the owner, 11 Nov 2026: nothing after a step refuses it); what it says is kept beside the film,
reaches the owner on the dashboard, and is shown to the next film's director (direction.past)."""
import subprocess

from studio.core import jsonio
from studio.core.errors import LLMError, QuotaExhausted
from studio.production import render
from studio.providers import llm

EVERY = 6.0  # seconds between the frames of a sheet
COLS, ROWS = 6, 5  # thirty frames a sheet: three minutes of film
MODELS = ("gemini-3.6-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite")

LOOK = """These are contact sheets of a finished documentary, one frame every {every:.0f} seconds, left to right, top to
bottom, in order. The film is "{title}". Judge it as a demanding viewer and a film editor would.
Return JSON: {{"slideshow": 1-5 (5: a slideshow or dashboard of cards; 1: a directed film of real pictures),
"repetitive": ["each picture, layout or map that comes back too often, with where"],
"irrelevant": ["each picture that seems to have nothing to do with the film's subject, with where"],
"technical": ["black frames, cut-off text, broken crops, missing pictures, with where"],
"verdict": "two sentences a director would say", "next_time": "one sentence of advice for the next film's director"}}"""


def _ff() -> str:
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def sheets(film, folder) -> list:
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("sheet_*.jpg"):
        old.unlink()
    subprocess.run([_ff(), "-y", "-loglevel", "error", "-i", str(film), "-vf",
                    f"fps=1/{EVERY},scale=384:216,tile={COLS}x{ROWS}", "-q:v", "4", str(folder / "sheet_%02d.jpg")], check=True)
    return sorted(folder.glob("sheet_*.jpg"))


OPENING = 90.0  # seconds of the film's sound the critic listens to: the opening decides most of the audience
LISTEN = """This is the opening of a documentary titled "{title}", as the viewer hears it: narration, music and effects.
Judge it as a demanding viewer and a sound editor would. Return JSON: {{"opening": 1-5 (does it raise a question and make a
promise in the first seconds), "clarity": 1-5 (can the story be followed on one hearing), "voice": 1-5 (natural, clear,
well paced, right for the story; 1: robotic or mispronounced), "sound": 1-5 (music and effects support the voice, never
cover it), "engagement": 1-5, "notes": ["each problem heard, with when"], "next_time": "one sentence of advice"}}"""


def listen(film, folder, title: str) -> dict:
    """What the opening sounds like to a model that hears it; empty when the film has no sound or no model listens."""
    import base64
    folder.mkdir(parents=True, exist_ok=True)
    clip = folder / "opening.mp3"
    try:
        subprocess.run([render._ff(), "-y", "-loglevel", "error", "-i", str(film), "-t", str(OPENING), "-vn", "-ac", "1", "-b:a", "64k", str(clip)], check=True)
    except (subprocess.CalledProcessError, OSError):
        return {}
    if not clip.exists() or clip.stat().st_size < 1000:
        return {}
    body = {"contents": [{"parts": [{"inline_data": {"mime_type": "audio/mpeg", "data": base64.b64encode(clip.read_bytes()).decode()}},
                                    {"text": LISTEN.format(title=title.replace('"', "'"))}]}], "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}}

    def read(text):
        import json
        got = json.loads(text)
        return got if isinstance(got, dict) and all(isinstance(got.get(k), int) for k in ("opening", "clarity", "voice", "sound")) else None
    got = llm.generate(body, read) or {}
    return {**{k: got[k] for k in ("opening", "clarity", "voice", "sound", "engagement") if isinstance(got.get(k), int)},
            "notes": [str(x)[:200] for x in got.get("notes") or [] if x][:10], "next_time": str(got.get("next_time", ""))[:300]} if got else {}


def run(store, p) -> dict:
    wd = store.workdir(p)
    try:
        made = sheets(wd / "final.mp4", wd / "critic")
        got = llm.complete(LOOK.format(every=EVERY, title=(p.title or p.id).replace('"', "'")), json_schema={}, image_paths=made,
                           temperature=0.2, models=MODELS)
    except (QuotaExhausted, LLMError, subprocess.CalledProcessError, OSError) as e:
        return {"skipped": type(e).__name__}
    if not isinstance(got, dict) or not isinstance(got.get("slideshow"), int):
        return {"skipped": "unreadable answer"}
    keep = {"slideshow": got["slideshow"], **{k: [str(x)[:200] for x in got.get(k) or [] if x][:12] for k in ("repetitive", "irrelevant", "technical")},
            "verdict": str(got.get("verdict", ""))[:600], "next_time": str(got.get("next_time", ""))[:300], "heard": listen(wd / "final.mp4", wd / "critic", p.title or p.id)}
    jsonio.write(wd / "critique.json", keep)
    return keep
