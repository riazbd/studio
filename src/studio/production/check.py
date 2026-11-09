"""The last gate before a film can go out. Any fault here holds the production until a person looks."""
import re
import subprocess
from difflib import SequenceMatcher

from studio.core.errors import CheckFailed
from studio.providers import speech

MAX_DIFF_WORDS = 3  # "nineteen oh one" heard as "nineteen hundred and one" is a transcriber's habit; more is a fault
LOUD_LOW, LOUD_HIGH = -17.0, -13.0


def _ff() -> str:
    import imageio_ffmpeg  # only the machines that render have it
    return imageio_ffmpeg.get_ffmpeg_exe()


def _norm(s: str) -> list[str]:
    return [t for t in (re.sub(r"[^a-z0-9]", "", w.lower()) for w in s.replace("-", " ").split()) if t]


def faults(want: str, said: str) -> list[str]:
    """Differences too big to be a transcriber's habit: added passages, skipped sentences."""
    a, b = _norm(want), _norm(said)
    out = []
    for op, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal" and max(i2 - i1, j2 - j1) > MAX_DIFF_WORDS:
            out.append(f"script: {' '.join(a[i1:i2])[:80]} | heard: {' '.join(b[j1:j2])[:80]}")
    return out


def _transcribe(wav) -> str:
    """The reading as the voice step's own ear hears it, numbers in digits like the script."""
    small = subprocess.run([_ff(), "-loglevel", "error", "-i", str(wav), "-ac", "1", "-ar", "16000", "-f", "wav", "-"], capture_output=True, check=True).stdout
    return speech.transcribe(small)


def reading(folder) -> int:
    bad = []
    wavs = sorted(folder.glob("*.wav"))
    for wav in wavs:
        bad += [f"{wav.name}: {f}" for f in faults((folder / (wav.name + ".txt")).read_text(encoding="utf-8"), _transcribe(wav))]
    if bad:
        raise CheckFailed("the narrator misread: " + "; ".join(bad)[:600])
    return len(wavs)


def picture_and_sound(film) -> dict:
    err = subprocess.run([_ff(), "-hide_banner", "-i", str(film), "-af", "loudnorm=print_format=summary", "-vf", "blackdetect=d=1.0:pix_th=0.06",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.search(r"Input Integrated:\s+(-?[\d.]+) LUFS", err)
    if not m:
        raise CheckFailed("could not measure the film's loudness")
    lufs = float(m.group(1))
    if not LOUD_LOW <= lufs <= LOUD_HIGH:
        raise CheckFailed(f"loudness {lufs} LUFS is outside {LOUD_LOW} to {LOUD_HIGH}")
    starts = [float(x) for x in re.findall(r"black_start:([\d.]+)", err)]
    duration = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    length = int(duration.group(1)) * 3600 + int(duration.group(2)) * 60 + float(duration.group(3))
    black = [s for s in starts if 1.0 < s < length - 3]  # the fades at the very start and end are meant
    if black:
        raise CheckFailed(f"black screen at {black[:5]} seconds")
    return {"lufs": lufs, "seconds": round(length, 2)}


PACE = (2.5, 6.0)  # median seconds between picture changes; the fast documentary channels measure 4.1-5.0
PACE_FROM = 60  # seconds: a shorter film is too short to judge its pace


def pace(film) -> dict:
    """A film whose picture sits still for 20 s, or that changes far slower than the measured channels, goes back."""
    from studio.production import render
    got = render.measure(film)
    if got["frozen"]:
        raise CheckFailed(f"the picture holds still for 20 s or more at {got['frozen'][:3]} seconds")
    if got["median_shot"] and _length(film) >= PACE_FROM and not PACE[0] <= got["median_shot"] <= PACE[1]:
        raise CheckFailed(f"the picture changes every {got['median_shot']} s at the median; the measured channels change every 4-5 s")
    return got


def _length(film) -> float:
    import re
    err = subprocess.run([_ff(), "-hide_banner", "-i", str(film)], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


def run(store, p) -> dict:
    wd = store.workdir(p)
    film = wd / "final.mp4"
    if not film.exists():
        raise CheckFailed("the finished film is missing")
    return {"chunks_checked": reading(wd / "audio" / "vo"), **picture_and_sound(film), **pace(film)}
