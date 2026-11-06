"""Narration and score for the Sandhills film. Puck reads each chapter in chunks; any chunk the ear doubts is read again."""
import json
import os
import re
import sys
import time
from pathlib import Path

os.environ["SF_DATA_DIR"] = "data/maps/state"
os.environ["SF_ENV"] = ".env"
sys.path.insert(0, str(Path(__file__).parent))
from sandhills_script import CHAPTERS  # noqa: E402
from sf import render_local, speech  # noqa: E402

OUT = Path("data/maps/sandhills/audio")
(OUT / "vo").mkdir(parents=True, exist_ok=True)
VID = "atlas-sandhills"
MODEL = ("gemini-3.1-flash-tts-preview",)  # the reading the owner heard and approved in the map sample
MAX = 170


def split(text):
    """Chunks of whole sentences; a chapter never shares a chunk with the next one."""
    out, cur, n = [], [], 0
    for s in re.split(r"(?<=[.?!])\s+", " ".join(text.split())):
        w = len(s.split())
        if cur and n + w > MAX:
            out.append(" ".join(cur))
            cur, n = [], 0
        cur.append(s)
        n += w
    return out + ([" ".join(cur)] if cur else [])


chunks, gaps, marks = [], [], []
for i, (title, body) in enumerate(CHAPTERS):
    marks.append({"title": title, "first_chunk": len(chunks)})
    for j, c in enumerate(split(body)):
        chunks.append(c)
        gaps.append(0.55)
    gaps[-1] = 1.6
words_total = sum(len(c.split()) for c in chunks)
print("chunks", len(chunks), "words", words_total, "at 134 wpm minutes", round(words_total / 134, 1))
text = " ".join(chunks)
(OUT / "script.txt").write_text(text, encoding="utf-8")
(OUT / "marks.json").write_text(json.dumps(marks))
files = [f"vo/{i:03d}.wav" for i in range(len(chunks))]
for f, c in zip(files, chunks):
    tag = OUT / (f + ".txt")
    if (OUT / f).exists() and tag.exists() and tag.read_text(encoding="utf-8") == c:
        continue
    for attempt in range(3):
        for wait in range(40):  # 503s pass within minutes; the daily quota comes back too
            try:
                wav, m = speech.synth(c, MODEL)
                break
            except speech.LLMError as e:
                print(f, "waiting:", str(e)[:120].replace("\n", " "), flush=True)
                time.sleep(300)
        else:
            raise SystemExit(f"{f}: no voice available")
        if speech.heard_right(wav, c):
            break
        print(f, "read wrong, again", attempt, flush=True)
    else:
        raise SystemExit(f"{f} keeps reading wrong")
    (OUT / f).write_bytes(wav)
    tag.write_text(c, encoding="utf-8")
    print(f, "ok", m, flush=True)
render_local.upload_files(VID, {f: OUT / f for f in files})
res = render_local.narrate(VID, files, gaps, text)
(OUT / "words.json").write_text(json.dumps(res))
print("seconds", res["seconds"], "cov", min(speech.coverage(chunks, res["words"])), "extra", max(speech.extras(chunks, res["words"])))
render_local.download(VID, "voice.wav", OUT / "voice.wav")
CUES = [("music_a", "minimal documentary score, sparse felt piano and warm low strings, open prairie, curious, slow, instrumental, no drums, no vocals", 11),
        ("music_b", "documentary score, plucked strings and soft pulse, quiet tension, old west history feeling without cliche, restrained, instrumental, no vocals", 22),
        ("music_c", "documentary score, wistful solo piano and gentle strings, wide open landscape, hopeful ending, slow, instrumental, no drums, no vocals", 33)]
for name, caption, seed in CUES:
    render_local.music(VID, caption, 240, seed=seed, name=name)
    render_local.download(VID, f"{name}.flac", OUT / f"{name}.flac")
    print(name, "ok", flush=True)
print("done")
