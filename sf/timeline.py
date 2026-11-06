"""Pure timing math for the cut: clip lengths, beat windows from whisper words, stretch/hold, captions, pans."""
import math
import random
import re

WAN_FPS = 16          # Wan 2.2 native frame rate
CLIP_FPS = 32         # after rife2 temporal upsampling
MIN_FRAMES, MAX_FRAMES = 41, 81
MAX_STRETCH = 1.25    # slow a clip down at most this much...
MAX_HOLD = 0.3        # ...then hold its last frame at most this long
LEAD = 0.05           # a beat starts just before its first word


def tokens(text: str) -> list[str]:
    """Words as the beat plan and whisper are compared: lowercase letters and digits only."""
    return re.findall(r"[a-z0-9]+", text.lower())


def frames_for(seconds: float) -> int:
    """Wan frame count (4n+1, 41..81) for a clip of at least `seconds`."""
    n = math.ceil(seconds * WAN_FPS)
    f = n + (-(n - 1)) % 4
    return max(MIN_FRAMES, min(MAX_FRAMES, f))


def clip_seconds(frames: int) -> float:
    return frames / WAN_FPS


def stretch(clip_len: float, window: float) -> float:
    return min(MAX_STRETCH, max(1.0, window / clip_len))


def needs_longer(clip_len: float, window: float) -> bool:
    return clip_len * MAX_STRETCH + MAX_HOLD < window


def motion_frames(window: float) -> int:
    """Frames to render so the clip covers its window with modest slow-down."""
    return frames_for(max(0.0, window - MAX_HOLD) / 1.2)


def frame_index(local_t: float, clip_len: float, window: float, fps: float = CLIP_FPS) -> int | None:
    """Frame of the clip to show at local_t, or None when that would freeze longer than MAX_HOLD."""
    s = stretch(clip_len, window)
    if local_t > clip_len * s + MAX_HOLD + 1e-9:
        return None
    return min(int(local_t / s * fps), int(clip_len * fps) - 1)


def _aligned_starts(words: list[dict], beat_texts: list[str]) -> list[int | None]:
    """Whisper word index where each beat starts, by aligning the plan's words to what whisper heard."""
    from difflib import SequenceMatcher

    plan, starts = [], []
    for t in beat_texts:
        starts.append(len(plan))
        plan += tokens(t)
    heard, owner = [], []
    for wi, w in enumerate(words):
        for tok in tokens(w["word"]):
            heard.append(tok)
            owner.append(wi)
    match = [None] * (len(plan) + 1)
    for a, b, n in SequenceMatcher(None, plan, heard, autojunk=False).get_matching_blocks():
        for k in range(n):
            match[a + k] = owner[b + k]
    out = []
    for p in starts:  # a beat whose first word wasn't heard starts at its next heard word
        out.append(next((match[q] for q in range(p, len(plan)) if match[q] is not None), None))
    return out


def beat_windows(words: list[dict], beat_word_counts: list[int], total: float,
                 beat_texts: list[str] | None = None) -> list[tuple[float, float]]:
    """Beat k starts at the whisper word matching its first plan word: aligned by text when beat_texts is given,
    else by index (scaled if whisper heard more or fewer words)."""
    scale = len(words) / max(1, sum(beat_word_counts))
    aligned = _aligned_starts(words, beat_texts) if beat_texts and words else None
    starts, acc = [], 0
    for k, c in enumerate(beat_word_counts):
        if acc == 0:
            starts.append(0.0)
        else:
            wi = aligned[k] if aligned and aligned[k] is not None else min(len(words) - 1, round(acc * scale))
            starts.append(max(0.0, words[wi]["start"] - LEAD))
        acc += c
    for i in range(1, len(starts)):  # keep order even if whisper timings wobble
        starts[i] = max(starts[i], starts[i - 1] + 0.2)
    ends = starts[1:] + [total]
    return list(zip(starts, ends))


def chunk_captions(words: list[dict], max_words: int = 3, max_chars: int = 16) -> list[tuple[float, float, str]]:
    chunks, group = [], []

    def flush():
        if group:
            chunks.append([group[0]["start"], group[-1]["end"], " ".join(g["word"].strip() for g in group)])
            group.clear()

    for w in words:
        word = w["word"].strip()
        if not word:
            continue
        if group and len(" ".join(g["word"].strip() for g in group) + " " + word) > max_chars:
            flush()
        group.append(w)
        if len(group) == max_words or word[-1:] in ".,?!;:":
            flush()
    flush()
    for k in range(len(chunks) - 1):
        chunks[k][1] = chunks[k + 1][0]
    return [tuple(c) for c in chunks]


def _ease(x: float) -> float:
    return 0.5 - 0.5 * math.cos(math.pi * x)


def pan_path(seconds: float, framing: str, seed: int = 0, fps: int = 30) -> list[tuple[float, float, float]]:
    """A slow Ken Burns move per output frame: (zoom >= 1, crop centre x, crop centre y), centres in 0..1."""
    rng = random.Random(seed)
    n = max(1, round(seconds * fps))
    direction = rng.choice([-1, 1])
    if framing == "wide":      # a slow sideways pan at a fixed small zoom
        z0 = z1 = 1.08
        x0, x1 = 0.5 - 0.03 * direction, 0.5 + 0.03 * direction
        y0 = y1 = 0.5 + rng.uniform(-0.01, 0.01)
    elif framing == "close":   # a gentle push in (or pull out) with a whisper of drift
        z0, z1 = (1.0, 1.06) if direction > 0 else (1.06, 1.0)
        x0, x1 = 0.5, 0.5 + rng.uniform(-0.012, 0.012)
        y0, y1 = 0.5, 0.5 + rng.uniform(-0.012, 0.012)
    else:                      # medium: push in plus a little drift
        z0, z1 = 1.02, 1.09
        x0, x1 = 0.5 - 0.015 * direction, 0.5 + 0.015 * direction
        y0, y1 = 0.5, 0.5 + rng.uniform(-0.01, 0.01)
    path = []
    for i in range(n):
        e = _ease(i / max(1, n - 1))
        path.append((z0 + (z1 - z0) * e, x0 + (x1 - x0) * e, y0 + (y1 - y0) * e))
    return path


CAMERA_MOVES = {  # (zoom start, zoom end, centre x start, centre x end)
    "push_in": (1.0, 1.12, 0.5, 0.5),
    "pull_out": (1.12, 1.0, 0.5, 0.5),
    "pan_left": (1.1, 1.1, 0.56, 0.44),
    "pan_right": (1.1, 1.1, 0.44, 0.56),
    "static": (1.03, 1.05, 0.5, 0.5),  # a held shot still breathes: a frozen picture reads as a glitch
}


def camera_path(seconds: float, camera: str, fps: int = 30) -> list[tuple[float, float, float]] | None:
    """The storyboard's camera move as (zoom, centre x, centre y) per frame; None for a slow pan chosen by the framing."""
    if camera not in CAMERA_MOVES:
        return None
    z0, z1, x0, x1 = CAMERA_MOVES[camera]
    n = max(1, round(seconds * fps))
    return [(z0 + (z1 - z0) * _ease(i / max(1, n - 1)), x0 + (x1 - x0) * _ease(i / max(1, n - 1)), 0.5)
            for i in range(n)]


BUMPER = 2.5        # films open on the logo for this long before the narration starts
END_SCREEN = 20.0   # and hold the last shot this long after it, for YouTube end-screen elements


def offsets(kind: str) -> tuple[float, float]:
    """Seconds before and after the narration: (lead, tail)."""
    return (BUMPER, END_SCREEN) if kind == "long" else (0.0, 0.0)


def segment_at(t: float, lead: float, story: float) -> tuple[str, float]:
    """Which part of the film a time falls in, and the time inside that part."""
    if t < lead:
        return "bumper", t
    if t < lead + story:
        return "story", t - lead
    return "end", t - lead - story
