"""The narration step: the channel's voice reads each chapter in chunks, a second ear checks each one, Modal masters and times them.
Finished chunks stay on disk, so running out of quota halfway only means waiting."""
import json
import re
from dataclasses import replace

from studio.core import jsonio
from studio.core.errors import CheckFailed, LLMError
from studio.providers import modal_client, speech

MAX_CHARS = 1200  # Gemini 3.8 drifts into another voice about every 1,900 characters of one request (forum, Nov 2026)
# words a minute of a take. 140-190 (PolyMatter to Wendover, research 9 Nov 2026) sounded hurried to the owner (14 Nov):
# Gemini's takes ran 182 while speaking. Now the calm end, as PolyMatter and Kurzgesagt are heard.
PACE = (125, 160)
DENSE_PACE = (110, 145)  # a chunk thick with numbers is read slower (its digits are spoken as several words)
DRIFT = 0.15  # a take whose median pitch is this far from the film's first take is another voice
GAP = 0.55
CHAPTER_GAP = 1.6
TRIES = 3


def split(text: str, max_chars: int = MAX_CHARS) -> list[str]:
    """Chunks of whole sentences, each under the length at which the voice starts to drift."""
    out, cur, n = [], [], 0
    for s in re.split(r"(?<=[.?!])\s+", " ".join(text.split())):
        if cur and n + len(s) + 1 > max_chars:
            out.append(" ".join(cur))
            cur, n = [], 0
        cur.append(s)
        n += len(s) + 1
    return out + ([" ".join(cur)] if cur else [])


def band(text: str) -> tuple[int, int]:
    words = len(text.split())
    return DENSE_PACE if len(re.findall(r"\d[\d,.]*", text)) * 40 >= 3 * max(words, 1) else PACE


def drifted(print_: dict, ref: dict | None) -> str | None:
    """Another voice: the pitch moved too far from the film's first take."""
    if ref and ref.get("f0") and print_.get("f0") and abs(print_["f0"] - ref["f0"]) / ref["f0"] > DRIFT:
        return f'pitch {print_["f0"]:.0f} Hz against {ref["f0"]:.0f} Hz'
    return None


def _off_pace(wpm: float, lo_hi: tuple[int, int]) -> float:
    lo, hi = lo_hi
    return lo - wpm if wpm < lo else wpm - hi if wpm > hi else 0.0


def _paced(voice, wpm: float, lo_hi: tuple[int, int]):
    """The next take is asked to speed up or slow down; the style stays one short line."""
    if wpm < lo_hi[0]:
        return replace(voice, style=f"{voice.style}, speaking a bit faster".strip(", "))
    if wpm > lo_hi[1]:
        return replace(voice, style=f"{voice.style}, speaking slowly".strip(", "))
    return voice


def plan(chapters: list[tuple[str, str]]) -> tuple[list[str], list[float]]:
    """A chapter never shares a chunk with the next, and a longer pause turns the page."""
    chunks, gaps = [], []
    for _, body in chapters:
        for c in split(body):
            chunks.append(c)
            gaps.append(GAP)
        gaps[-1] = CHAPTER_GAP
    return chunks, gaps


def chapters(store, p) -> list[tuple[str, str]]:
    """The writing stage leaves script.json in the production's folder."""
    script = jsonio.read(store.workdir(p) / "script.json", None)
    if not script:
        raise CheckFailed("the script is missing")
    return [(c["title"], c["text"]) for c in script["chapters"]]


def read_chunks(voice, chunks: list[str], folder) -> list[str]:
    """Reads what isn't read yet. A chunk whose text changed is read again. A take the ear doubts, or one in another
    voice, is never kept. Pace is asked for, not demanded: of the right takes, the one nearest the band is kept."""
    folder.mkdir(parents=True, exist_ok=True)
    ref_path = folder / "ref.json"
    ref = json.loads(ref_path.read_text(encoding="utf-8")) if ref_path.exists() else None
    files = []
    for i, text in enumerate(chunks):
        wav, tag = folder / f"{i:03d}.wav", folder / f"{i:03d}.wav.txt"
        files.append(f"vo/{wav.name}")
        if wav.exists() and tag.exists() and tag.read_text(encoding="utf-8") == text:
            continue
        lo_hi, asked, best = band(text), voice, None
        for _ in range(TRIES):
            data, _model = speech.synth(text, asked)
            if not speech.heard_right(data, text):
                print(wav.name, "read wrong, reading again", flush=True)
                continue
            vp = speech.voice_print(data, len(text.split()))
            why = drifted(vp, ref)
            if why:
                print(wav.name, "drifted:", why, flush=True)
                continue
            off = _off_pace(vp["wpm"], lo_hi)
            if best is None or off < best[0]:
                best = (off, data, vp)
            if off == 0:
                break
            asked = _paced(voice, vp["wpm"], lo_hi)
        if best is None:
            raise LLMError(f"{wav.name} keeps reading wrong or in another voice; trying again later")
        wav.write_bytes(best[1])
        tag.write_text(text, encoding="utf-8")
        if ref is None:
            ref = best[2]
            ref_path.write_text(json.dumps(ref), encoding="utf-8")
    return files


def run(store, p) -> dict:
    chunks, gaps = plan(chapters(store, p))
    audio = store.workdir(p) / "audio"
    files = read_chunks(store.channel.voice, chunks, audio / "vo")
    text = " ".join(chunks)
    (audio / "script.txt").write_text(text, encoding="utf-8")
    remote = f"{store.channel.slug}--{p.id}"
    modal_client.upload_files(remote, {f: audio / f for f in files})
    res = modal_client.narrate(remote, files, gaps, text)
    (audio / "words.json").write_text(json.dumps(res))
    modal_client.download(remote, "voice.wav", audio / "voice.wav")
    return {"seconds": res["seconds"], "words": len(text.split()), "chunks": len(chunks)}
