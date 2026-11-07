"""The narration step: the channel's voice reads each chapter in chunks, a second ear checks each one, Modal masters and times them.
Finished chunks stay on disk, so running out of quota halfway only means waiting."""
import json
import re

from studio.core import jsonio
from studio.core.errors import CheckFailed, LLMError
from studio.providers import modal_client, speech

MAX_WORDS = 170
GAP = 0.55
CHAPTER_GAP = 1.6
TRIES = 3


def split(text: str, max_words: int = MAX_WORDS) -> list[str]:
    """Chunks of whole sentences."""
    out, cur, n = [], [], 0
    for s in re.split(r"(?<=[.?!])\s+", " ".join(text.split())):
        w = len(s.split())
        if cur and n + w > max_words:
            out.append(" ".join(cur))
            cur, n = [], 0
        cur.append(s)
        n += w
    return out + ([" ".join(cur)] if cur else [])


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
    """Reads what isn't read yet. A chunk whose text changed is read again; one the ear doubts is never kept."""
    folder.mkdir(parents=True, exist_ok=True)
    files = []
    for i, text in enumerate(chunks):
        wav, tag = folder / f"{i:03d}.wav", folder / f"{i:03d}.wav.txt"
        files.append(f"vo/{wav.name}")
        if wav.exists() and tag.exists() and tag.read_text(encoding="utf-8") == text:
            continue
        for _ in range(TRIES):
            data, _model = speech.synth(text, voice)
            if speech.heard_right(data, text):
                break
            print(wav.name, "read wrong, reading again", flush=True)
        else:
            raise LLMError(f"{wav.name} keeps reading wrong; trying again later")
        wav.write_bytes(data)
        tag.write_text(text, encoding="utf-8")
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
