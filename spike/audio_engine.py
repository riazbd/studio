"""Natural sound for a shot, synthesised from the same physics that drives the picture, so it can never disagree
with it: wind loudness follows the very gusts that bend the grass, rain follows the rain intensity, thunder arrives
distance / 343 m/s after its flash, crickets chirp at the rate their temperature sets (Dolbear's law).
Output: 48 kHz stereo WAV. Everything is procedural (no recordings, no licences)."""
import json
import math
import sys
import wave

import numpy as np

SR = 48000


def _noise(n, rng, color="white"):
    x = rng.standard_normal(n)
    if color == "white":
        return x
    f = np.fft.rfftfreq(n, 1 / SR)
    f[0] = f[1]
    X = np.fft.rfft(x) / (f ** (0.5 if color == "pink" else 1.0))
    y = np.fft.irfft(X, n)
    return y / (np.abs(y).max() + 1e-9)


def _band(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.ones_like(f)
    if lo:
        g *= 1 / (1 + (lo / np.maximum(f, 1)) ** 4)
    if hi:
        g *= 1 / (1 + (f / hi) ** 4)
    return np.fft.irfft(X * g, len(x))


def _env(series, fps, n):
    """Per-frame values -> per-sample envelope."""
    t = np.arange(n) / SR
    return np.interp(t, np.arange(len(series)) / fps, series)


def _pan(mono, x):
    """x in 0..1 (screen position) -> equal-power stereo."""
    a = x * math.pi / 2
    return np.stack([mono * math.cos(a), mono * math.sin(a)], 1)


def wind_sound(n, gust, rng, indoor):
    """Wind is turbulence: a broadband rumble whose level and brightness rise with speed; strong wind whistles
    around edges. Indoors you hear it through the walls: low-passed and quiet."""
    v = _env(gust, 30, n) / 320.0                                      # 0 calm .. 1 gale
    base = _band(_noise(n, rng, "brown"), 60, 900) * (0.15 + 0.85 * v)
    hiss = _band(_noise(n, rng, "pink"), 800, 4000) * np.clip(v - 0.2, 0, 1) * 0.6
    whistle = np.zeros(n)
    if v.max() > 0.6:                                                   # vortex shedding around edges
        f = 380 + 260 * v
        wob = _band(_noise(n, rng), 0, 3)
        whistle = np.sin(2 * math.pi * np.cumsum(f) / SR) * np.clip(v - 0.6, 0, 1) * 0.08 * (0.5 + 0.5 * wob / (np.abs(wob).max() + 1e-9))
    y = base * 0.35 + hiss * 0.12 + whistle
    if indoor:
        y = _band(y, 0, 400) * 0.35
    other = _band(_noise(n, rng, "brown"), 60, 900) * (0.15 + 0.85 * v) * 0.35
    if indoor:
        other = _band(other, 0, 400) * 0.35
    return np.stack([y, other], 1)                                      # decorrelated left/right = wide


def rain_sound(n, intensity, rng, behind_glass):
    """Rain = countless drop impacts: a dense bed of filtered noise (far drops) plus individual near drops.
    Through a closed window the bed is muffled and the drops striking the pane itself are crisp."""
    out = np.zeros((n, 2))
    for ch in range(2):
        bed = _band(_noise(n, rng, "pink"), 400, 9000) * (0.25 * intensity)
        drops = np.zeros(n)
        for _ in range(int(n / SR * 60 * intensity)):
            i = rng.integers(0, n - 2000)
            L = int(SR * rng.uniform(0.004, 0.015))
            tt = np.arange(L) / SR
            drops[i:i + L] += np.sin(2 * math.pi * rng.uniform(1500, 5000) * tt) * np.exp(-tt / 0.003) * rng.uniform(0.05, 0.3)
        if behind_glass:
            bed = _band(bed, 0, 1500) * 0.55
            drops = _band(drops, 0, 2500) * 0.4
            for _ in range(int(n / SR * 6 * intensity)):               # drops striking the glass: close and dry
                i = rng.integers(0, n - 1000)
                tt = np.arange(600) / SR
                drops[i:i + 600] += np.sin(2 * math.pi * rng.uniform(2500, 4500) * tt) * np.exp(-tt / 0.0015) * 0.25
        out[:, ch] = bed + drops * 0.8
    return out * 0.6


def thunder(n, events, rng, indoor):
    """Each flash: a visible bolt is near, sheet lightning far. Sound travels 343 m/s, so the clap arrives d/343 s
    after the flash. Near: a sharp crack, then rolling rumble; far: only a low rumble (air absorbs the highs).
    The rolling comes from different parts of the long channel reaching us at different times."""
    out = np.zeros((n, 2))
    for e in events:
        d = rng.uniform(800, 2500) if e.get("bolt") else rng.uniform(4000, 11000)
        i0 = int((e["t0"] + d / 343.0) * SR)
        if i0 >= n:
            continue                                                    # heard in the next shot
        L = min(n - i0, int(SR * rng.uniform(4, 7)))
        tt = np.arange(L) / SR
        rumble = np.zeros(L)
        for _ in range(rng.integers(4, 9)):
            c, w = rng.uniform(0, 2.5), rng.uniform(0.3, 1.2)
            rumble += np.exp(-((tt - c) / w) ** 2) * rng.uniform(0.4, 1)
        body = _band(_noise(L, rng, "brown"), 25, 250 if d < 3000 else 120) * rumble * np.exp(-tt / 3)
        crack = np.zeros(L)
        if d < 3000:
            m = min(L, int(0.25 * SR))
            crack[:m] = _band(_noise(m, rng), 300, 6000) * np.exp(-np.arange(m) / SR / 0.05) * 0.9
        y = body * (1.2 if d < 3000 else 0.7) * (2000 / d) ** 0.5 + crack
        if indoor:
            y = _band(y, 0, 300) * 0.6                                  # walls pass the lows
        out[i0:i0 + L] += _pan(y, e.get("x", 0.5))
    return out


def crickets(n, rng, temp_c=21, count=5):
    """Field crickets: chirps of 3-4 pulses near 4.5 kHz; the chirp rate rises with temperature (Dolbear)."""
    out = np.zeros((n, 2))
    rate = (40 + (temp_c * 9 / 5 + 32 - 40) * 4) / 60.0 / 4             # chirps per second
    for _ in range(count):
        f, dist, x = rng.uniform(4200, 4900), rng.uniform(0.3, 1.0), rng.uniform(0.1, 0.9)
        y = np.zeros(n)
        t = rng.uniform(0, 1)
        L = int(0.014 * SR)
        tt = np.arange(L) / SR
        pulse = np.sin(2 * math.pi * f * tt) * np.sin(math.pi * tt / tt[-1])
        while t < n / SR:
            for p in range(rng.integers(3, 5)):
                i = int((t + p * 0.022) * SR)
                if i + L < n:
                    y[i:i + L] += pulse
            t += 1 / rate * rng.uniform(0.9, 1.1)
            if rng.random() < 0.05:
                t += rng.uniform(1, 3)                                  # pauses
        out += _pan(y * 0.02 / dist ** 1.2, x)
    return out


def sea(n, rng, strength):
    """Surf: a wave breaks every ~6-10 s, a swelling roar that drains away; louder in wind."""
    y = np.zeros(n)
    t = rng.uniform(0, 3)
    while t < n / SR:
        i = int(t * SR)
        L = min(int(SR * rng.uniform(3.5, 5.5)), n - i)
        tt = np.arange(L) / SR
        env = (tt / 0.8).clip(0, 1) * np.exp(-np.maximum(tt - 0.8, 0) / 1.5)
        y[i:i + L] += _band(_noise(L, rng, "pink"), 100, 3000) * env
        t += rng.uniform(6, 10)
    return _pan(y * 0.12 * (0.5 + strength), 0.35)


def flames(n, rng):
    """Fire: a soft roar plus random crackles (resin pockets bursting)."""
    y = _band(_noise(n, rng, "brown"), 80, 600) * 0.05
    for _ in range(int(n / SR * 4)):
        i, L = rng.integers(0, n - 500), rng.integers(60, 400)
        y[i:i + L] += rng.standard_normal(L) * np.exp(-np.arange(L) / (L / 4)) * rng.uniform(0.05, 0.25)
    return _pan(y, 0.5)


def mix(ev, seconds, seed=0):
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    indoor = ev.get("indoor", False)
    out = wind_sound(n, ev.get("gust") or [ev.get("wind_speed", 30)] * 2, rng, indoor)
    precip = ev.get("precip")
    if precip and precip["kind"] == "rain":
        out += rain_sound(n, precip["intensity"], rng, ev.get("behind_glass", False))
    if ev.get("lightning"):
        out += thunder(n, ev["lightning"], rng, indoor)
    if {"crickets", "night_insects"} & set(ev.get("life", [])):
        out += crickets(n, rng, ev.get("temp_c", 21)) * (0.3 if indoor else 1)
    if ev.get("sea"):
        out += sea(n, rng, min(1, ev.get("wind_speed", 30) / 250)) * (0.4 if indoor else 1)
    if ev.get("flames"):
        out += flames(n, rng)
    if precip and precip["kind"] == "snow":
        out *= 0.6                                                      # fresh snow absorbs sound: a hushed world
    k = np.arange(n)
    out = out * np.minimum(1, np.minimum(k, n - k) / (0.5 * SR))[:, None]
    # one loudness for every shot (the mix with music and voice happens later); quiet scenes stay quieter
    target = 0.05 if (precip or ev.get("lightning") or ev.get("sea")) else 0.03
    out = out * (target / (np.sqrt((out ** 2).mean()) + 1e-9))
    return out / max(1.0, np.abs(out).max() / 0.95)


def write_wav(path, x):
    y = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(y.tobytes())


if __name__ == "__main__":
    ev = json.load(open(sys.argv[1]))
    write_wav(sys.argv[2], mix(ev, ev.get("seconds", 10), seed=1))
    print("wrote", sys.argv[2])


# ================================================================ real recordings, mixed by physics
import os as _os
import subprocess as _sp


def _decode(path, ffmpeg="ffmpeg"):
    raw = _sp.run([ffmpeg, "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


class Library:
    def __init__(self, root, ffmpeg="ffmpeg"):
        self.root, self.ffmpeg = root, ffmpeg
        mp = _os.path.join(root, "manifest.json")
        self.items = json.load(open(mp)) if _os.path.exists(mp) else {}
        self.cache = {}

    def has(self, cat):
        return any(v["category"] == cat for v in self.items.values())

    FALLBACK = {"rain_light": "rain_on_leaves", "rain_heavy": "rain_on_leaves", "rain_on_water": "rain_on_leaves",
                "rain_on_roof": "rain_on_glass", "rain_on_leaves": "rain_light", "room_tone": None, "village_evening": "crickets",
                "birds_day": "birds_dawn", "birds_evening": "birds_day", "wind_trees": "wind_gentle", "sea_rough": "sea_calm"}

    def take(self, cat, n, rng):
        if not self.has(cat) and self.FALLBACK.get(cat) and self.has(self.FALLBACK[cat]):
            cat = self.FALLBACK[cat]                                    # the nearest real recording we have
        """n samples of a random recording from the category, from a random point, looped with crossfades,
        normalised to a common loudness (RMS 0.1) so the mix gains mean the same for every file."""
        files = [v["file"] for v in self.items.values() if v["category"] == cat]
        if not files:
            return None
        f = files[rng.integers(len(files))]
        if f not in self.cache:
            a = _decode(_os.path.join(self.root, f), self.ffmpeg)
            a = a / (np.sqrt((a ** 2).mean()) + 1e-9) * 0.1
            self.cache[f] = a
        a = self.cache[f]
        if len(a) < SR:
            return None
        xf = int(0.8 * SR)
        pos = int(rng.integers(0, max(1, len(a) - min(n, len(a) - SR))))
        out = a[pos:pos + n].copy()
        while len(out) < n:                                              # loop with an equal-power crossfade
            p2 = int(rng.integers(0, max(1, len(a) - SR * 4)))
            nxt = a[p2:p2 + (n - len(out)) + xf].copy()
            k = min(xf, len(nxt), len(out))
            ramp = np.linspace(0, 1, k)[:, None]
            out[-k:] = out[-k:] * np.sqrt(1 - ramp) + nxt[:k] * np.sqrt(ramp)
            out = np.concatenate([out, nxt[k:]])
        return out[:n].astype(np.float32)


def _lp(x, hi):
    return np.stack([_band(x[:, 0], 0, hi), _band(x[:, 1], 0, hi)], 1)


def _onset(a):
    """First moment the recording gets loud (for thunder: the clap arrives here)."""
    env = np.convolve(np.abs(a).mean(1), np.ones(480) / 480, "same")
    thr = env.max() * 0.25
    idx = np.nonzero(env > thr)[0]
    return int(idx[0]) if len(idx) else 0


def mix_real(ev, seconds, lib, seed=0):
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    out = np.zeros((n, 2), np.float32)
    indoor, glass = ev.get("indoor", False), ev.get("behind_glass", False)
    labels = " ".join(ev.get("labels", [])).lower()
    precip = ev.get("precip")
    wind = float(ev.get("wind_speed", 30))
    gust = _env(ev.get("gust") or [wind, wind], 30, n)
    gust_rel = np.clip(gust / max(wind, 20), 0.4, 1.8)
    sun = float(ev.get("sun_elev", 20))
    life = set(ev.get("life", []))
    walls = (lambda x: _lp(x, 1200) * 0.45) if indoor else (lambda x: x)   # what reaches us through walls/glass

    def add(cat, gain, through_walls=True, env=None):
        a = lib.take(cat, n, rng)
        if a is None:
            return False
        if through_walls:
            a = walls(a)
        if env is not None:
            a = a * env[:, None]
        out[:] += a * gain
        return True

    # rain: a bed chosen by intensity, plus what the drops are hitting
    if precip and precip["kind"] == "rain":
        I = float(precip["intensity"])
        add("rain_heavy" if I > 1.0 else "rain_light", 0.5 + 0.5 * min(I, 1.5))
        if glass:
            add("rain_on_glass", 0.9 * min(1.2, I + 0.3), through_walls=False)     # the pane is right here
            add("rain_on_roof", 0.35 * I, through_walls=False)
        else:
            if ev.get("has_water") or ev.get("sea"):
                add("rain_on_water", 0.7 * I)
            if ev.get("has_trees"):
                add("rain_on_leaves", 0.5 * I)
    # wind follows the very gusts that move the grass
    wcat = "wind_strong" if wind > 160 else "wind_gentle"
    add(wcat, (0.25 + 0.6 * min(wind / 250, 1.2)) * (0.5 if indoor else 1), env=gust_rel)
    if ev.get("has_trees") and not indoor:
        add("wind_trees", 0.3 + 0.4 * min(wind / 250, 1), env=gust_rel)
    # water bodies
    if ev.get("sea"):
        add("sea_rough" if wind > 160 else "sea_calm", 0.6 + 0.4 * min(wind / 250, 1))
    elif ev.get("has_water") and not precip:
        add("lake_lapping", 0.35)
    # living things, only when time, season and weather allow
    heavy = precip and precip["intensity"] > 0.6
    if not heavy and wind < 200:
        if {"crickets", "night_insects"} & life:
            add("crickets", 0.45); add("night_insects", 0.3)
        if "frogs" in life:
            add("frogs", 0.3)
        if sun > 2 and ({"songbirds", "birdsong", "dawn_chorus"} & life or (sun > 8 and not precip and not indoor)):
            add("birds_dawn" if 0 < sun < 12 and "morning" in labels else "birds_day", 0.3)
        if "evening_birds" in life:
            add("birds_evening", 0.3)
        if sun < -10 and not indoor and rng.random() < 0.4:
            add("owl", 0.15)
    if precip and precip["kind"] == "snow":
        add("snow_ambience", 0.5)
        out *= 0.7                                                       # snow absorbs sound: a hushed world
    if any(w in labels for w in ("fireplace", "campfire", "hearth", "bonfire", "stove fire")):
        add("fire", 0.5, through_walls=False)
    if indoor:
        add("room_tone", 0.25, through_walls=False)
        if "cat" in labels and not ev.get("lightning"):
            add("cat_purr", 0.12, through_walls=False)
    # thunder: the clap arrives distance / 343 m/s after its flash
    for e in ev.get("lightning", []):
        near = e.get("bolt")
        d = rng.uniform(800, 2500) if near else rng.uniform(4000, 11000)
        arrive = int((e["t0"] + d / 343.0) * SR)
        if arrive >= n:
            continue
        a = lib.take("thunder_near" if near else "thunder_far", int(SR * 9), rng)
        if a is None:
            continue
        a = a[_onset(a):]
        if indoor:
            a = _lp(a, 400) * 0.7
        L = min(len(a), n - arrive)
        g = (1.4 if near else 0.8) * (2000 / d) ** 0.5
        pan = e.get("x", 0.5)
        out[arrive:arrive + L, 0] += a[:L, 0] * g * (1.2 - pan * 0.4)
        out[arrive:arrive + L, 1] += a[:L, 1] * g * (0.8 + pan * 0.4)
    if not out.any():
        return mix(ev, seconds, seed)                                    # no library yet: synthesised fallback
    k = np.arange(n)
    out *= np.minimum(1, np.minimum(k, n - k) / (0.5 * SR))[:, None]
    target = 0.06 if (precip or ev.get("lightning") or ev.get("sea")) else 0.035
    out *= target / (np.sqrt((out ** 2).mean()) + 1e-9)
    return out / max(1.0, np.abs(out).max() / 0.95)
