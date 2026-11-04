"""Final assembly (runs in the Modal cut container): beats timed to the narration's words, clips stretched within
limits, slow pans for still beats, captions for Shorts, chapter dissolves and crossfaded music for long videos."""
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from sf import timeline as tl
from sf.timeline import tokens

FPS = 30
SIZES = {"short": (1080, 1920), "long": (1920, 1080)}
FONT = "/fonts/Poppins-SemiBold.ttf"
DISSOLVE = 0.4
MUSIC_GAIN = 0.3     # before ducking: about 0.13 under the narrator, fuller in pauses
XFADE = 2.0
DUCK_DEPTH = 0.55
BED_GAIN, SPOT_GAIN = 0.14, 0.35
BED_LEAD, BED_TAIL = 0.5, 0.3  # J-cut: the next scene's ambience starts before its picture
SFX_ROOT = Path("/models/sfx")


def grade_lut() -> np.ndarray:
    """One shared, gentle grade: a soft S-curve, lifted blacks and warm highlights (BGR LUT for cv2.LUT)."""
    x = np.arange(256) / 255.0
    s = 0.5 + (x - 0.5) * 1.06 - 0.03 * np.sin(2 * np.pi * x)   # gentle S
    s = 0.03 + s * 0.97                                          # lifted blacks
    warm = {0: -0.025, 1: 0.0, 2: 0.03}                          # B, G, R in the highlights
    lut = np.stack([np.clip(s + warm[c] * x ** 2, 0, 1) for c in range(3)], axis=-1)
    return np.round(np.maximum.accumulate(lut, axis=0) * 255).astype(np.uint8)[None]


def vignette(size, strength: float = 0.22) -> np.ndarray:
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2) / np.sqrt(2)
    return (1 - strength * np.clip((r - 0.35) / 0.65, 0, 1) ** 2)[:, :, None].astype(np.float32)


def _mono(path: Path, sr: int | None = None):
    a, r = sf.read(str(path), dtype="float32")
    a = a.mean(axis=1) if a.ndim > 1 else a
    if sr and r != sr:
        from scipy.signal import resample_poly
        a = resample_poly(a, sr, r).astype(np.float32)
        r = sr
    return a, r


def _env(n: int, sr: int, fade_in: float, fade_out: float) -> np.ndarray:
    i = np.arange(n)
    return np.clip(np.minimum(i / max(1, sr * fade_in), (n - i) / max(1, sr * fade_out)), 0, 1).astype(np.float32)


def chapter_starts(plan: dict, windows) -> list[float]:
    starts, seen = [], set()
    for b, (s, _) in zip(plan["beats"], windows):
        if b.get("chapter", 0) not in seen:
            seen.add(b.get("chapter", 0))
            starts.append(s)
    return starts


def duck(voice: np.ndarray, sr: int, depth: float = DUCK_DEPTH, attack: float = 0.15, release: float = 0.4,
         thresh: float = 0.02) -> np.ndarray:
    """Gain for music and ambience: 1 in silence, 1 - depth while the narrator speaks (smooth attack/release)."""
    if not len(voice):
        return np.ones(0, np.float32)
    win = max(1, int(sr * 0.02))
    env = np.sqrt(np.convolve(voice.astype(np.float32) ** 2, np.ones(win, np.float32) / win, mode="same"))
    on = (env > thresh * (np.abs(voice).max() + 1e-9)).astype(np.float32)
    hop = max(1, int(sr * 0.01))
    steps = on[::hop]
    out = np.empty_like(steps)
    ka, kr = 1 - np.exp(-hop / (sr * attack)), 1 - np.exp(-hop / (sr * release))
    g = 0.0
    for i, x in enumerate(steps):
        g += (x - g) * (ka if x > g else kr)
        out[i] = g
    return (1 - depth * np.repeat(out, hop)[:len(voice)]).astype(np.float32)


def _loop(a: np.ndarray, n: int, sr: int, xf: float = 1.0) -> np.ndarray:
    """Extend a bed to n samples by repeating it with a crossfade."""
    if len(a) >= n or not len(a):
        return a[:n]
    k = min(int(xf * sr), len(a) // 3)
    out = a.copy()
    ramp = np.linspace(0, 1, k, dtype=np.float32)
    while len(out) < n:
        out = np.concatenate([out[:len(out) - k], out[len(out) - k:] * (1 - ramp) + a[:k] * ramp, a[k:]])
    return out[:n]


def _sound(d: Path, sr: int, n: int, sfx_root: Path) -> tuple[np.ndarray, np.ndarray]:
    """Ambience beds (ducked later) and spot effects from sound.json; silence when there is none."""
    beds, spots = np.zeros(n, np.float32), np.zeros(n, np.float32)
    p = d / "sound.json"
    if not p.exists():
        return beds, spots
    cues = json.loads(p.read_text())
    for c in cues.get("beds", []):
        try:
            a, _ = _mono(sfx_root / c["file"], sr)
        except (OSError, RuntimeError):
            continue
        i0 = max(0, int((c["start"] - BED_LEAD) * sr))
        i1 = min(n, int((c["end"] + BED_TAIL) * sr))
        if i1 <= i0:
            continue
        seg = _loop(a / (np.abs(a).max() + 1e-9) * BED_GAIN, i1 - i0, sr)
        beds[i0:i0 + len(seg)] += seg * _env(len(seg), sr, 0.8, 0.8)
    for c in cues.get("spots", []):
        try:
            a, _ = _mono(sfx_root / c["file"], sr)
        except (OSError, RuntimeError):
            continue
        i0 = int(c["at"] * sr)
        seg = (a / (np.abs(a).max() + 1e-9) * SPOT_GAIN)[:max(0, n - i0)]
        spots[i0:i0 + len(seg)] += seg * _env(len(seg), sr, 0.01, 0.3)
    return beds, spots


def mix_audio(d: Path, voice: np.ndarray, sr: int, plan: dict, kind: str, windows, total: float,
              sfx_root: Path = SFX_ROOT) -> np.ndarray:
    n = int(total * sr)
    mix = np.zeros(n, np.float32)
    mix[:len(voice)] = voice[:n] / (np.abs(voice).max() + 1e-9) * 0.9
    tracks = sorted(d.glob("music_*.flac"), key=lambda p: int(p.stem.split("_")[1]))
    beds, spots = _sound(d, sr, n, Path(sfx_root))
    if not tracks and not beds.any() and not spots.any():
        return mix
    music = np.zeros(n, np.float32)
    starts = chapter_starts(plan, windows) if kind == "long" else [0.0]
    for k, path in enumerate(tracks[:len(starts)]):
        bed, _ = _mono(path, sr)
        bed = bed / (np.abs(bed).max() + 1e-9) * MUSIC_GAIN
        a = max(0.0, starts[k] - (XFADE / 2 if k else 0))
        b = total if k == len(starts) - 1 else starts[k + 1] + XFADE / 2
        seg = bed[:int((b - a) * sr)]
        seg = seg * _env(len(seg), sr, XFADE if k else 1.0, XFADE if k < len(starts) - 1 else 1.5)
        i0 = int(a * sr)
        music[i0:i0 + len(seg)] += seg[:n - i0]
    gain = np.ones(n, np.float32)
    g = duck(mix[:min(n, len(voice))], sr)
    gain[:len(g)] = g
    return mix + (music + beds) * gain + spots


def _cover(img: np.ndarray, w: int, h: int, zoom: float = 1.0, cx: float = 0.5, cy: float = 0.5) -> np.ndarray:
    """Crop the largest w:h window of img (shrunk by zoom) around (cx, cy), resized to w x h."""
    ih, iw = img.shape[:2]
    cw, ch = (iw, iw * h / w) if iw / ih < w / h else (ih * w / h, ih)
    cw, ch = cw / zoom, ch / zoom
    x0 = min(max(0, cx * iw - cw / 2), iw - cw)
    y0 = min(max(0, cy * ih - ch / 2), ih - ch)
    crop = img[int(y0):int(y0 + ch), int(x0):int(x0 + cw)]
    interp = cv2.INTER_AREA if crop.shape[1] >= w else cv2.INTER_CUBIC
    return cv2.resize(crop, (w, h), interpolation=interp)


PARALLAX_AMP = 0.025   # near pixels travel up to 2.5% of the width over a beat
PARALLAX_ZOOM = (1.06, 1.09)


def parallax_maps(depth: np.ndarray, p: float, amp: float = PARALLAX_AMP, direction: int = 1):
    """cv2.remap maps for a 2.5D camera move at progress p (0..1): a slow zoom plus a sideways slide in which
    near pixels (depth 1) move amp * width and far pixels (depth 0) stay."""
    h, w = depth.shape[:2]
    z = PARALLAX_ZOOM[0] + (PARALLAX_ZOOM[1] - PARALLAX_ZOOM[0]) * p
    xs = (np.arange(w, dtype=np.float32) - w / 2) / z + w / 2
    ys = (np.arange(h, dtype=np.float32) - h / 2) / z + h / 2
    map_x = np.broadcast_to(xs[None, :], (h, w)) - direction * amp * w * p * depth.astype(np.float32)
    map_y = np.broadcast_to(ys[:, None], (h, w)).copy()
    return map_x.astype(np.float32), map_y.astype(np.float32)


class BeatSource:
    def __init__(self, d: Path, beat: dict, window: tuple[float, float], size, seed: int):
        self.w, self.h = size
        self.len = window[1] - window[0]
        self.frames, self.fps = [], tl.CLIP_FPS
        clip = d / "clips" / f"{beat['id']}.mp4"
        if clip.exists() and beat.get("animate", True):
            cap = cv2.VideoCapture(str(clip))
            self.fps = cap.get(cv2.CAP_PROP_FPS) or tl.CLIP_FPS
            while True:
                ok, f = cap.read()
                if not ok:
                    break
                self.frames.append(f if f.shape[1] == self.w and f.shape[0] == self.h else _cover(f, self.w, self.h))
        self.clip_len = len(self.frames) / self.fps if self.frames else 0.0
        self.overflow = bool(self.frames) and tl.needs_longer(self.clip_len, self.len)
        self.still = None
        if not self.frames:
            for p in (d / "stills" / f"{beat['id']}.png", d / "keys" / f"{beat['id']}.png"):
                if p.exists():
                    self.still = cv2.imread(str(p))
                    break
            if self.still is None:
                self.still = np.zeros((self.h, self.w, 3), np.uint8)
            camera = beat.get("camera", "")
            self.depth = None
            dp = d / "depth" / f"{beat['id']}.png"
            if camera == "parallax" and dp.exists():
                dm = cv2.imread(str(dp), cv2.IMREAD_UNCHANGED)
                if dm is not None:
                    dm = cv2.resize(dm.astype(np.float32), (self.still.shape[1], self.still.shape[0]))
                    self.depth = (dm - dm.min()) / max(1e-6, float(dm.max() - dm.min()))
                    self.direction = 1 if seed % 2 else -1
            self.pan = tl.camera_path(self.len + 0.5, camera, fps=FPS) or tl.pan_path(
                self.len + 0.5, beat.get("framing", "medium"), seed=seed, fps=FPS)

    def frame(self, local: float) -> np.ndarray:
        if self.frames:
            idx = tl.frame_index(local, self.clip_len, self.len, self.fps)
            if idx is not None:
                return self.frames[idx]
            # past the clip's covered time: keep moving with a slow push on the last frame, never a long freeze
            covered = self.clip_len * tl.stretch(self.clip_len, self.len) + tl.MAX_HOLD
            return _cover(self.frames[-1], self.w, self.h, 1.0 + 0.025 * (local - covered))
        if self.depth is not None:
            mx, my = parallax_maps(self.depth, min(1.0, local / max(0.1, self.len)), direction=self.direction)
            warped = cv2.remap(self.still, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            return _cover(warped, self.w, self.h)
        z, cx, cy = self.pan[min(len(self.pan) - 1, int(local * FPS))]
        return _cover(self.still, self.w, self.h, z, cx, cy)


class Captions:
    def __init__(self, chunks, size, font_px=54, y_frac=0.64):
        self.chunks, (self.w, self.h) = chunks, size
        self.font = ImageFont.truetype(FONT, font_px)
        self.y = int(self.h * y_frac)
        self.band_h = font_px * 3
        self.cache = {}

    def _band(self, txt):
        if txt not in self.cache:
            layer = Image.new("RGBA", (self.w, self.band_h), (0, 0, 0, 0))
            ld = ImageDraw.Draw(layer)
            x, y = (self.w - ld.textlength(txt, font=self.font)) / 2, self.band_h // 3
            ld.text((x + 3, y + 4), txt, font=self.font, fill=(0, 0, 0, 200))
            layer = layer.filter(ImageFilter.GaussianBlur(6))
            ImageDraw.Draw(layer).text((x, y), txt, font=self.font, fill=(255, 255, 255, 255))
            a = np.asarray(layer).astype(np.float32)
            self.cache[txt] = (a[:, :, 2::-1], a[:, :, 3:] / 255.0)  # BGR, alpha
        return self.cache[txt]

    def draw(self, frame: np.ndarray, t: float) -> np.ndarray:
        txt = next((c[2] for c in self.chunks if c[0] <= t < c[1]), "").strip(" ,.;:")
        if not txt:
            return frame
        rgb, alpha = self._band(txt)
        y0 = self.y - self.band_h // 3
        region = frame[y0:y0 + self.band_h].astype(np.float32)
        out = frame.copy()
        out[y0:y0 + self.band_h] = (region * (1 - alpha) + rgb * alpha).astype(np.uint8)
        return out


CINZEL = "/fonts/Cinzel.ttf"
LOGO = "/brand/logo.png"
CARD_S, CARD_FADE = 3.5, 0.6
BG = (52, 24, 26)  # deep indigo (BGR) behind the bumper logo
END_DIM = 0.55


def card_alpha(local: float, dur: float = CARD_S, fade: float = CARD_FADE) -> float:
    if local <= 0 or local >= dur:
        return 0.0
    return float(min(1.0, local / fade, (dur - local) / fade))


def chapter_cards(plan: dict, windows) -> list[tuple[float, int, str]]:
    """(start, chapter number, title) for the story chapters; the prologue and epilogue get no card."""
    titles = plan.get("chapters") or []
    out = []
    for c, start in enumerate(chapter_starts(plan, windows)):
        if 0 < c < len(titles) and titles[c] not in ("Prologue", "Epilogue"):
            out.append((start, c, titles[c]))
    return out


def _font(path: str, px: int, variation: str | None = None):
    try:
        f = ImageFont.truetype(path, px)
        if variation:
            f.set_variation_by_name(variation)
        return f
    except OSError:
        try:
            return ImageFont.truetype(FONT, px)
        except OSError:
            return ImageFont.load_default(px)


class TextCard:
    """Centered text with a soft shadow, rendered once, alpha-blended onto frames."""

    def __init__(self, lines: list[tuple[str, int]], size, y_frac: float, font_path: str = CINZEL,
                 color=(255, 246, 228), scrim: bool = False):
        w, h = size
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        y = int(h * y_frac)
        placed = []
        for text, px in lines:
            f = _font(font_path, px, "Bold" if px > 40 else "Regular")
            x = (w - ld.textlength(text, font=f)) / 2
            placed.append((x, y, text, f))
            y += int(px * 1.45)
        if scrim:  # a soft dark band behind the words, so they read on bright snow or sky
            top_y, bottom_y = placed[0][1] - lines[0][1] * 0.6, y + lines[-1][1] * 0.2
            ld.rectangle((w * 0.12, top_y, w * 0.88, bottom_y), fill=(10, 8, 30, 120))
            layer = layer.filter(ImageFilter.GaussianBlur(int(h * 0.04)))
            ld = ImageDraw.Draw(layer)
        for x, y0, text, f in placed:
            ld.text((x + 3, y0 + 4), text, font=f, fill=(10, 8, 30, 190))
        layer = layer.filter(ImageFilter.GaussianBlur(7))
        top = ImageDraw.Draw(layer)
        for x, y0, text, f in placed:
            top.text((x, y0), text, font=f, fill=color + (255,))
        a = np.asarray(layer).astype(np.float32)
        self.rgb, self.alpha = a[:, :, 2::-1], a[:, :, 3:] / 255.0

    def draw(self, frame: np.ndarray, strength: float) -> np.ndarray:
        if strength <= 0:
            return frame
        al = self.alpha * strength
        return (frame.astype(np.float32) * (1 - al) + self.rgb * al).astype(np.uint8)


def bumper_frame(size) -> np.ndarray:
    w, h = size
    frame = np.full((h, w, 3), BG, np.uint8)
    try:
        logo = Image.open(LOGO).convert("RGB")
        side = int(h * 0.42)
        logo = logo.resize((side, side), Image.LANCZOS)
        mask = Image.new("L", (side * 4, side * 4), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, side * 4, side * 4), fill=255)
        mask = np.asarray(mask.resize((side, side), Image.LANCZOS)).astype(np.float32)[:, :, None] / 255
        x0, y0 = (w - side) // 2, int(h * 0.16)
        region = frame[y0:y0 + side, x0:x0 + side].astype(np.float32)
        frame[y0:y0 + side, x0:x0 + side] = (region * (1 - mask) + np.asarray(logo)[:, :, ::-1] * mask).astype(np.uint8)
    except OSError:
        pass
    return TextCard([("FADING LIGHT TALES", int(h * 0.065))], size, 0.66).draw(frame, 1.0)


def assemble(d: Path, plan: dict, kind: str, opts: dict) -> dict:
    W, H = SIZES[kind]
    meta = json.loads((d / "voice.json").read_text())
    voice, sr = _mono(d / "voice.wav")
    total = len(voice) / sr + 0.6
    lead, tail = tl.offsets(kind)
    beats = plan["beats"]
    windows = tl.beat_windows(meta["words"], [max(1, len(tokens(b["words"]))) for b in beats], total,
                              [b["words"] for b in beats])
    mix = mix_audio(d, voice, sr, plan, kind, windows, total + tail, sfx_root=Path(opts.get("sfx_root", SFX_ROOT)))
    mix = np.concatenate([np.zeros(int(lead * sr), np.float32), mix])
    sf.write(str(d / "mix.wav"), np.clip(mix, -1, 1), sr)
    caps = Captions(tl.chunk_captions(meta["words"]), (W, H)) if opts.get("captions", kind == "short") else None
    first_of_chapter = {i for i, b in enumerate(beats) if i and b.get("chapter", 0) != beats[i - 1].get("chapter", 0)}
    cards = [(s, TextCard([(f"Chapter {c}", int(H * 0.034)), (title, int(H * 0.058))], (W, H), 0.70, scrim=True))
             for s, c, title in chapter_cards(plan, windows)] if kind == "long" else []
    end_card = TextCard([(opts["end_card"], int(H * 0.034))], (W, H), 0.42) if opts.get("end_card") else None
    bumper = bumper_frame((W, H)) if lead else None
    out = d / "final.mp4"
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-i", str(d / "mix.wav"), "-c:v", "libx264", "-preset",
                            "slow" if kind == "short" else "medium", "-crf", "18" if kind == "short" else "20",
                            "-pix_fmt", "yuv420p", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-ac", "2",
                            "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    graded = opts.get("grade", True)  # adopted in the section 5 A/B (docs/quality-results.md)
    lut = grade_lut() if graded else None
    vig = vignette((W, H)) if graded else None
    # seconds of cross-dissolve at every beat change: hard cuts for Shorts, soft for long videos
    scene_dissolve = float(opts.get("dissolve", 0.25 if kind == "long" else 0.0))
    src, cur, prev_last, overflow, last = None, -1, None, [], None
    for k in range(int((lead + total + tail) * FPS)):
        part, tp = tl.segment_at(k / FPS, lead, total)
        if part == "bumper":
            a = min(1.0, tp / 0.5, (lead - tp) / 0.6)
            enc.stdin.write(np.ascontiguousarray((bumper * max(0.0, a)).astype(np.uint8)).tobytes())
            continue
        t = tp if part == "story" else total + tp
        i = max(j for j, (s, _) in enumerate(windows) if s <= min(t, total - 1e-6) + 1e-9)
        if i != cur:
            if src is not None:
                prev_last = last
            src, cur = BeatSource(d, beats[i], windows[i], (W, H), seed=i), i
            if src.overflow:
                overflow.append(beats[i]["id"])
        local = t - windows[i][0]
        frame = src.frame(local)
        fade = DISSOLVE if i in first_of_chapter else scene_dissolve
        if i and prev_last is not None and local < fade:
            frame = cv2.addWeighted(prev_last, 1 - local / fade, frame, local / fade, 0)
        last = frame
        if lut is not None:
            frame = (cv2.LUT(frame, lut) * vig).astype(np.uint8)
        if part == "end":
            frame = (frame * (1 - (1 - END_DIM) * min(1.0, tp / 2.0))).astype(np.uint8)
        for s0, card in cards:
            frame = card.draw(frame, card_alpha(t - s0))
        if end_card is not None and part == "story":
            frame = end_card.draw(frame, card_alpha(t - (total - 2.4), dur=2.4, fade=0.3))
        if caps and part == "story":
            frame = caps.draw(frame, t)
        enc.stdin.write(np.ascontiguousarray(frame).tobytes())
    enc.stdin.close()
    if enc.wait():
        raise RuntimeError("ffmpeg failed")
    return {"path": "final.mp4", "seconds": round(lead + total + tail, 2), "lead": lead, "story": round(total, 2),
            "overflow": overflow, "beats": [round(e - s, 2) for s, e in windows]}
