"""Ears for music (17 Nov 2026): the owner turned down all five first samples ("not one is sad, slow; the voice sounds
like a pop song; no medieval 'aaaa' feel; no melody; no pathos"). I cannot hear, so Gemini listens: it describes a
reference track and scores each candidate against the owner's own words, and only the best reach the owner.

    uv run python scripts/music_ear.py describe <audio or video>...
    uv run python scripts/music_ear.py score <audio>...
"""
import base64
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from studio.providers import llm

BRIEF = ("The owner wants music for grave, deep, emotional reels: very sad and slow, a real mournful melody (a tune you could "
         "hum), a lone wordless voice singing a long 'aaaa' like a medieval or ancient lament (chant-like, not a pop singer), "
         "soft piano and a flute. Pathos, grief, longing. No beat, no pop feel, nothing upbeat.")
SCORE = BRIEF + """
Listen to this track and judge it against that brief, strictly, as the owner would. Scores 0-10:
- sad: how sad and mournful it feels
- slow: how slow and still it is (10 = very slow, no beat)
- melody: is there a clear, memorable mournful tune (not just pads or chords)
- lament_voice: a wordless voice singing like a medieval/ancient lament (0 if no voice or if it sounds like pop singing)
- not_pop: 10 = nothing pop about it
Return JSON: {"sad": 0, "slow": 0, "melody": 0, "lament_voice": 0, "not_pop": 0, "hear": "one sentence: what you hear"}"""
DESCRIBE = """Describe the music in this audio for a composer who must write music with the same feeling (ignore speech):
instruments, tempo in bpm, key and mode, the melody's shape, any voice and how it sings, the mood, and the production
(reverb, space, loudness). Be concrete."""


def _clip(path: Path, d: str, seconds: int = 75) -> Path:
    out = Path(d) / (path.stem[:40] + ".mp3")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(path), "-t", str(seconds), "-vn", "-ac", "1",
                    "-b:a", "64k", str(out)], check=True)
    return out


def ask(prompt: str, audio: Path, want_json: bool):
    body = {"contents": [{"parts": [{"text": prompt}, {"inline_data": {"mime_type": "audio/mpeg",
                                                                        "data": base64.b64encode(audio.read_bytes()).decode()}}]}],
            "generationConfig": {"temperature": 0.0, **({"responseMimeType": "application/json"} if want_json else {})}}

    def accept(text):
        if not want_json:
            return text
        try:
            return json.loads(text)
        except ValueError:
            return None
    return llm.generate(body, accept)


def total(s: dict) -> int:
    return sum(int(s.get(k, 0)) for k in ("sad", "slow", "melody", "lament_voice", "not_pop"))


def main(mode: str, paths: list[Path]) -> None:
    with tempfile.TemporaryDirectory() as d:
        for p in paths:
            a = _clip(p, d)
            if mode == "describe":
                print(f"== {p.name[:50]}\n{ask(DESCRIBE, a, False)}\n", flush=True)
            else:
                s = ask(SCORE, a, True) or {}
                print(f"{total(s):>3}/50 {p.name}: {json.dumps(s)}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], [Path(x) for x in sys.argv[2:]])
