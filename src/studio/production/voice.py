"""The narration step: the channel's voice reads each chapter in chunks, a second ear checks each one, Modal masters and times them.
Finished chunks stay on disk, so running out of quota halfway only means waiting."""
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import replace

from studio.core import jsonio
from studio.core.errors import CheckFailed, LLMError, QuotaExhausted
from studio.providers import modal_client, speech

MAX_CHARS = 1200  # Gemini 3.8 drifts into another voice about every 1,900 characters of one request (forum, Nov 2026)
# words a minute of a take. 140-190 (PolyMatter to Wendover, research 9 Nov 2026) sounded hurried to the owner (14 Nov):
# Gemini's takes ran 182 while speaking. Now the calm end, as PolyMatter and Kurzgesagt are heard.
PACE = (125, 160)
DENSE_PACE = (110, 145)  # a chunk thick with numbers is read slower (its digits are spoken as several words)
DRIFT = 0.22  # a take whose median pitch is this far from the film's voice print is another voice. 0.15 took a
# livelier chapter's delivery for another voice once each chapter had its own (Charon, 15 Nov 2026); a real swap moves far more
GAP = 0.55
CHAPTER_GAP = 1.6
TRIES = 3
CLIPPED = 0.001  # share of samples at full scale: past it a take sounds harsh
LONG_PAUSE = 1.6  # seconds of silence inside one chunk: the sentence breaks between chunks are the master's (GAP)
MOST_WPM = 165  # no line, however lively, is asked faster: the owner found 182 hurried (14 Nov 2026)
LAND_PACE = 0.94  # a line that must land is read this much slower than its chapter
LAND_GAP = 1.0  # seconds of room after it
JUMP = 0.18  # neighbouring takes whose pace differs this much more than their lines were directed to: kept for the ear
LOUDER = 6.0  # dB of speech loudness from the film's first take: the master evens a little, never a jump


ABBREVIATION = re.compile(r"(?:\b(?:[A-Za-z]\.){2,}|(?<![A-Za-z])[A-Z]\.|\b(?:Mr|Mrs|Ms|Dr|St|Jr|Sr|No|vs|Inc|Ltd|Co|Corp|Gen|Lt|Col|Sgt|Prof|Rev|Mt|Ft|approx|etc|e\.g|i\.e)\.)$")


def sentences(text: str) -> list[str]:
    """Whole sentences, never cut after an abbreviation: "the U.S." read alone was finished by the voice with "the US
    Congress" (the dollar's sample, 16 Nov 2026). In doubt two sentences stay one: a fragment is the harm, not a long line."""
    out = []
    for piece in re.split(r"(?<=[.?!])\s+", " ".join(text.split())):
        if out and ABBREVIATION.search(out[-1]):
            out[-1] += " " + piece
        elif piece:
            out.append(piece)
    return out


def split(text: str, max_chars: int = MAX_CHARS) -> list[str]:
    """Chunks of whole sentences, each under the length at which the voice starts to drift."""
    out, cur, n = [], [], 0
    for s in sentences(text):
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


def flawed(print_: dict, ref: dict | None) -> str | None:
    """A take that would sound wrong in the film: clipped (harsh, distorted), a dead pause inside it, or much louder or
    quieter than the film's first take (16 Nov 2026; the owner: "check generated audio for ... unnatural pauses ...
    clipping and distortion ... inconsistent loudness"). A print without these measures passes."""
    if (print_.get("clipped") or 0) > CLIPPED:
        return f"{print_['clipped']:.1%} of it clipped"
    if (print_.get("pause") or 0) > LONG_PAUSE:
        return f"a dead pause of {print_['pause']:.1f} s inside it"
    if ref and ref.get("rms_db") is not None and print_.get("rms_db") is not None and abs(print_["rms_db"] - ref["rms_db"]) > LOUDER:
        return f"{print_['rms_db'] - ref['rms_db']:+.1f} dB from the film's first take"
    return None


def _off_pace(wpm: float, lo_hi: tuple[int, int]) -> float:
    lo, hi = lo_hi
    return lo - wpm if wpm < lo else wpm - hi if wpm > hi else 0.0


SPEED = re.compile(r"(calm )?unhurried( pace)?|speaking (a little |a bit )?(faster|slowly)|slower, letting this line land|"
                   r"with (lively|steady) momentum|lively|calm|slowly", re.I)  # words in a style that set the speed


def _paced(voice, wpm: float, lo_hi: tuple[int, int]):
    """The next take is asked to speed up or slow down: the words that asked for the old speed go, so the style never
    asks for two speeds at once, and it stays one short line."""
    if lo_hi[0] <= wpm <= lo_hi[1]:
        return voice
    rest = [x.strip(" ,") for x in re.split(r"[;,]", SPEED.sub("", voice.style))]
    rest = ", ".join(x for x in rest if x)
    how = "speaking a little faster, with steady momentum" if wpm < lo_hi[0] else "speaking slowly"
    return replace(voice, style=", ".join(x for x in (rest, how) if x))


def plan(chapters: list[tuple[str, str]]) -> tuple[list[str], list[float]]:
    """A chapter never shares a chunk with the next, and a longer pause turns the page."""
    chunks, gaps = [], []
    for _, body in chapters:
        for c in split(body):
            chunks.append(c)
            gaps.append(GAP)
        gaps[-1] = CHAPTER_GAP
    return chunks, gaps


def _sentences(body: str) -> list[str]:
    return sentences(body)


def _norm(text: str) -> list[str]:
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).split()


def _lands(sentence: str, lands) -> bool:
    words = _norm(sentence)
    return any(w and words[:len(w)] == w for w in (_norm(x) for x in lands or ()))


def _manner(look: str, pace: float, land: bool) -> str:
    """The chunk's delivery: the chapter's, and a few words on its speed. Gemini 3.8 TTS takes no speed setting; its
    speed follows the style line, and every take is measured against what it was asked."""
    how = "slower, letting this line land" if land else "unhurried" if pace <= 0.95 else "with lively momentum" if pace >= 1.05 else "at a steady pace"
    look = ", ".join(x for x in (y.strip(" ,") for y in re.split(r"[;,]", SPEED.sub("", look))) if x)  # the pace alone sets the speed
    return "; ".join(x for x in (look, how) if x)


def directed(chapters: list[tuple[str, str]], steer: dict, base_style: str) -> list[dict]:
    """The film as the voice director reads it (16 Nov 2026; the owner: "no fixed global speaking speed"): each chapter at
    its own pace (direction.paces, which never jumps between chapters), each line the director says must land read on
    its own, a little slower, with room after it; a livelier chapter breathes shorter between chunks, a slower one longer,
    and every chapter ends with a turn of the page. Without a direction it is plan(chapters) at the channel's pace.
    [{"text", "chapter", "pace", "land", "gap", "style"}]"""
    from studio.production import direction
    cues = (steer or {}).get("chapters") or []
    pace = direction.paces(steer, len(chapters))
    looks = direction.deliveries(steer, base_style, len(chapters))
    out = []
    for i, (_, body) in enumerate(chapters):
        lands = cues[i].get("land") if i < len(cues) else []
        runs, cur = [], []
        for x in _sentences(body):
            if lands and _lands(x, lands):
                runs += [(" ".join(cur), False)] if cur else []
                runs.append((x, True))
                cur = []
            else:
                cur.append(x)
        runs += [(" ".join(cur), False)] if cur else []
        for text, land in runs:
            p = round(max(direction.PACES[0], pace[i] * LAND_PACE), 3) if land else pace[i]
            for c in ([text] if land else split(text)):
                out.append({"text": c, "chapter": i, "pace": p, "land": land, "gap": LAND_GAP if land else round(GAP / pace[i], 2),
                            "style": _manner(looks[i], p, land)})
        if out and out[-1]["chapter"] == i:
            out[-1]["gap"] = round(max(out[-1]["gap"], min(1.9, max(1.2, CHAPTER_GAP / pace[i]))), 2)
    return out


def spoken_by(voice, steer: dict):
    """The channel's voice with the film's own pronunciations after the channel's (direction "say")."""
    extra = tuple((w, s) for w, s in (steer or {}).get("say") or [] if w not in dict(voice.say))
    return replace(voice, say=tuple(voice.say) + extra)


def target(text: str, pace: float) -> tuple[int, int]:
    """The words a minute a line is asked for: the channel's band (slower when thick with numbers), times its pace."""
    lo, hi = band(text)
    hi = min(MOST_WPM, round(hi * pace))
    return min(round(lo * pace), hi - 10), hi


def owners(chapters: list[tuple[str, str]]) -> list[int]:
    """The chapter each chunk of plan(chapters) belongs to, in the same order."""
    return [i for i, (_, body) in enumerate(chapters) for _ in split(body)]


def chapters(store, p) -> list[tuple[str, str]]:
    """The writing stage leaves script.json in the production's folder."""
    script = jsonio.read(store.workdir(p) / "script.json", None)
    if not script:
        raise CheckFailed("the script is missing")
    return [(c["title"], c["text"]) for c in script["chapters"]]


def _kept(folder, i: int, text: str) -> bool:
    wav, tag = folder / f"{i:03d}.wav", folder / f"{i:03d}.wav.txt"
    return wav.exists() and tag.exists() and tag.read_text(encoding="utf-8") == text


def _read_one(voice, text: str, i: int, folder, style: str, ref: dict | None, lo_hi: tuple[int, int] | None = None) -> dict:
    """One chunk read until a take is right: heard back whole, in the film's voice, nearest the pace band; kept on disk
    at once, so nothing finished is ever read again."""
    wav = folder / f"{i:03d}.wav"
    mine = replace(voice, style=style) if style else voice  # the chapter's delivery
    lo_hi, asked, best, began, tries = lo_hi or band(text), mine, None, time.time(), 0
    for _ in range(TRIES):
        tries += 1
        data, model = speech.synth(speech.spoken(text, asked.say), asked)  # the channel's pronunciations; the ear checks the script
        if not speech.heard_right(data, text):
            print(wav.name, "read wrong, reading again", flush=True)
            continue
        vp = speech.voice_print(data, len(text.split()))
        why = drifted(vp, ref) or flawed(vp, ref)
        if why:
            print(wav.name, "drifted:", why, flush=True)
            continue
        off = _off_pace(vp["wpm"], lo_hi)
        if best is None or off < best[0]:
            best = (off, data, vp, model)
        if off == 0:
            break
        asked = _paced(mine, vp["wpm"], lo_hi)
    if best is None:
        raise LLMError(f"{wav.name} keeps reading wrong or in another voice; trying again later")
    wav.write_bytes(best[1])
    (folder / f"{i:03d}.wav.txt").write_text(text, encoding="utf-8")
    return {"chunk": i, "seconds": round(time.time() - began, 2), "tries": tries, "model": best[3], "wpm": best[2].get("wpm"),
            "target": list(lo_hi), "print": best[2]}


def _jumps(takes: list[dict]) -> list[dict]:
    """Neighbouring takes whose pace differs more than their lines were directed to differ: the ear checks them."""
    out = []
    for a, b in zip(takes, takes[1:]):
        if b["chunk"] != a["chunk"] + 1 or not a.get("wpm") or not b.get("wpm"):
            continue
        meant = (sum(b["target"]) / 2) / (sum(a["target"]) / 2) if a.get("target") and b.get("target") else 1.0
        if abs((b["wpm"] / a["wpm"]) / meant - 1) > JUMP:
            out.append({"chunk": b["chunk"], "wpm": round(b["wpm"]), "after": round(a["wpm"])})
    return out


def read_chunks(voice, chunks: list[str], folder, styles: list[str] | None = None, targets: list | None = None, first: int = 0) -> list[str]:
    """Reads what isn't read yet. A chunk whose text changed is read again. A take the ear doubts, or one in another
    voice, is never kept. Pace is asked for, not demanded: of the right takes, the one nearest the band is kept.

    The first chunk of a film is read alone: its model and voice print hold for every other chunk, so takes read at
    the same time never mix voices or models. The rest are read at once, as many as there are keys free for the voice
    (16 Nov 2026; the owner: "Do not process 50 narration segments sequentially"). A chunk that cannot be read now
    leaves every other take kept; only it is read later. How it went is kept in reading.json."""
    folder.mkdir(parents=True, exist_ok=True)
    ref_path = folder / "ref.json"
    ref = json.loads(ref_path.read_text(encoding="utf-8")) if ref_path.exists() else None
    style = lambda i: styles[i] if styles and i < len(styles) and styles[i] else ""  # noqa: E731
    aim = lambda i: tuple(targets[i]) if targets and i < len(targets) and targets[i] else None  # noqa: E731
    todo = [i for i, text in enumerate(chunks) if not _kept(folder, i, text)]
    began, takes, workers = time.time(), [], 1
    if todo and ref is None:  # the film's voice print, from a plain line (first): not one read slower and weightier to land
        lead = first if first in todo else todo[0]
        take = _read_one(voice, chunks[lead], lead, folder, style(lead), None, aim(lead))
        ref = {**take["print"], "model": take["model"]}
        ref_path.write_text(json.dumps(ref), encoding="utf-8")
        takes.append(take)
        todo = [i for i in todo if i != lead]
    pinned = replace(voice, models=(ref["model"],)) if ref and ref.get("model") else voice
    faults = []
    if todo:
        workers = max(1, min(len(todo), speech.workers(pinned.models[0])))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            jobs = [pool.submit(_read_one, pinned, chunks[i], i, folder, style(i), ref, aim(i)) for i in todo]
            for job in as_completed(jobs):
                try:
                    takes.append(job.result())
                except Exception as e:  # noqa: BLE001 - every other chunk is still read and kept; the fault is raised after
                    faults.append(e)
    done = sorted(({k: v for k, v in t.items() if k != "print"} for t in takes), key=lambda t: t["chunk"])
    (folder / "reading.json").write_text(json.dumps({
        "chunks": len(chunks), "read": len(takes), "failed": len(faults), "workers": workers, "seconds": round(time.time() - began, 2),
        "takes": done, "jumps": _jumps(done)}), encoding="utf-8")
    if faults:
        spent = [e for e in faults if isinstance(e, QuotaExhausted)]
        if spent:
            raise QuotaExhausted(str(spent[0]), retry_at=min((e.retry_at for e in spent if e.retry_at), default=None))
        raise faults[0]
    return [f"vo/{i:03d}.wav" for i in range(len(chunks))]


def run(store, p) -> dict:
    """The film is directed before it is read (direction.run, once): each chapter in the channel's voice, with the
    delivery its feeling asks for."""
    from studio.production import direction
    chs = chapters(store, p)
    steer = direction.run(store, p)
    segs = directed(chs, steer, store.channel.voice.style)  # each chapter's pace, the lines that land, the breaths between
    chunks, gaps = [s["text"] for s in segs], [s["gap"] for s in segs]
    audio = store.workdir(p) / "audio"
    files = read_chunks(spoken_by(store.channel.voice, steer), chunks, audio / "vo", [s["style"] for s in segs], [target(s["text"], s["pace"]) for s in segs],
                        next((i for i, s in enumerate(segs) if not s["land"]), 0))
    text = " ".join(chunks)
    (audio / "script.txt").write_text(text, encoding="utf-8")
    remote = f"{store.channel.slug}--{p.id}"
    modal_client.upload_files(remote, {f: audio / f for f in files})
    res = modal_client.narrate(remote, files, gaps, text)
    (audio / "words.json").write_text(json.dumps(res))
    modal_client.download(remote, "voice.wav", audio / "voice.wav")
    return {"seconds": res["seconds"], "words": len(text.split()), "chunks": len(chunks)}
