import subprocess

import imageio_ffmpeg
import pytest

from studio.core.errors import CheckFailed
from studio.production import check

FF = imageio_ffmpeg.get_ffmpeg_exe()


def test_a_transcribers_habit_is_not_a_fault():
    assert check.faults("In nineteen oh one he left.", "In nineteen hundred and one he left.") == []


def test_a_repeated_passage_is_a_fault():
    text = "Togo leaps across a gap of black water pulling the line."
    assert check.faults(text, text + " " + text)


def test_a_skipped_sentence_is_a_fault():
    assert check.faults("One dog ran. A long sentence that went missing from this reading today. The end.", "One dog ran. The end.")


def film(path, color="gray", gain_db=-15, seconds=5):
    subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c={color}:s=320x180:r=10:d={seconds}",
                    "-f", "lavfi", "-i", f"sine=f=440:d={seconds}", "-af", f"loudnorm=I={gain_db}", "-ar", "48000", "-shortest", "-c:v", "libx264", "-c:a", "aac", str(path)], check=True)
    return path


def test_a_good_film_passes(tmp_path):
    got = check.picture_and_sound(film(tmp_path / "a.mp4"))
    assert -17 <= got["lufs"] <= -13 and got["seconds"] > 4


def test_a_quiet_film_is_held(tmp_path):
    with pytest.raises(CheckFailed, match="loudness"):
        check.picture_and_sound(film(tmp_path / "a.mp4", gain_db=-30))


def test_a_long_black_screen_is_held(tmp_path):
    with pytest.raises(CheckFailed, match="black"):
        p = tmp_path / "a.mp4"
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=gray:s=320x180:r=10:d=3", "-f", "lavfi", "-i", "color=c=black:s=320x180:r=10:d=4",
                        "-f", "lavfi", "-i", "color=c=gray:s=320x180:r=10:d=5", "-f", "lavfi", "-i", "sine=f=440:d=12", "-filter_complex", "[0][1][2]concat=n=3:v=1[v]",
                        "-map", "[v]", "-map", "3:a", "-af", "loudnorm=I=-15", "-ar", "48000", "-shortest", "-c:v", "libx264", "-c:a", "aac", str(p)], check=True)
        check.picture_and_sound(p)


def test_numbers_read_right_are_not_a_fault_whatever_the_transcriber_writes(tmp_path, monkeypatch):
    """The first film was held because the final ear wrote numbers in words ("two point nine five") against the script's
    digits (DM 2.95); it now listens the way the voice step's ear does, in digits."""
    import wave
    from studio.providers import speech
    with wave.open(str(tmp_path / "001.wav"), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(24000), w.writeframes(b"\0\0" * 2400)
    (tmp_path / "001.wav.txt").write_text("The floor was DM 2.773, and at 10:30 am the cost hit £3.14 billion.", encoding="utf-8")
    heard = []
    monkeypatch.setattr(speech, "transcribe", lambda wav: heard.append(wav[:4]) or "The floor was DM 2.773, and at 10:30 a.m. the cost hit £3.14 billion.")
    assert check.reading(tmp_path) == 1 and heard == [b"RIFF"]


# 9 Nov 2026: the first film held one coffee-mug shot for about a minute. Fast documentary channels change the picture
# 13-15 times a minute (median shot 4-5 s); nothing may sit still for more than 20 s.

def cuts(path, every=4, n=6):
    colors = ["white", "darkblue", "yellow", "darkgreen"]  # changes big enough for any scene detector
    ins = sum([["-f", "lavfi", "-i", f"color=c={colors[i % len(colors)]}:s=320x180:r=10:d={every}"] for i in range(n)], [])
    subprocess.run([FF, "-y", "-loglevel", "error", *ins, "-f", "lavfi", "-i", f"sine=f=440:d={every * n}",
                    "-filter_complex", "".join(f"[{i}]" for i in range(n)) + f"concat=n={n}:v=1[v]", "-map", "[v]", "-map", f"{n}:a",
                    "-af", "loudnorm=I=-15", "-ar", "48000", "-shortest", "-c:v", "libx264", "-c:a", "aac", str(path)], check=True)
    return path


def test_a_film_cutting_every_4s_measures_15_per_minute(tmp_path):
    from studio.production import render
    got = render.measure(cuts(tmp_path / "c.mp4"))
    assert abs(got["cuts_per_min"] - 15) < 3 and abs(got["median_shot"] - 4) < 0.6 and got["frozen"] == []


def test_a_25s_still_fails_the_check(tmp_path):
    with pytest.raises(CheckFailed, match="still"):
        check.pace(film(tmp_path / "still.mp4", seconds=25))
    check.pace(cuts(tmp_path / "ok.mp4", every=4, n=8))


def test_a_film_that_lets_its_scenes_breathe_is_not_held_for_its_cut_rate(tmp_path):
    """A photograph carried through three sentences cuts every 9-10 s; the measured channels' 4-5 s is a description of
    them, not a rule (visuals v5, the owner, 15 Nov 2026: "do not equate fast editing with engaging editing")."""
    check.pace(cuts(tmp_path / "slow.mp4", every=10, n=7))



def _faults(store, monkeypatch, misread=False, quiet=False, still=False):
    from conftest import TOPIC
    p = store.create("a-film", TOPIC, "T")
    film(store.workdir(p) / "final.mp4")

    def boom(msg):
        raise CheckFailed(msg)
    monkeypatch.setattr(check, "reading", lambda f: boom("the narrator misread: x") if misread else 3)
    monkeypatch.setattr(check, "picture_and_sound", lambda f: boom("loudness -30 LUFS is outside") if quiet else {"lufs": -14})
    monkeypatch.setattr(check, "pace", lambda f: boom("the picture holds still for 20 s") if still else {})
    monkeypatch.setattr(check, "alike", lambda *a: {})
    return p


@pytest.mark.parametrize("kw,redo", [({"misread": True}, "voice"), ({"quiet": True}, "render"), ({"still": True}, "shots"),
                                     ({"quiet": True, "still": True, "misread": True}, "voice")])
def test_a_measured_fault_never_stops_the_film(store, monkeypatch, kw, redo):
    """The owner, 11 Nov 2026: each step builds to its rules; the last look measures and shows, it never stops a film."""
    p = _faults(store, monkeypatch, **kw)
    got = check.run(store, p)
    assert len(got["measured_faults"]) == len(kw)


def test_a_misread_piece_of_the_voice_is_named_and_kept(tmp_path, monkeypatch):
    import wave
    for name in ("001.wav", "002.wav"):
        with wave.open(str(tmp_path / name), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(24000), w.writeframes(bytes(4800))
    (tmp_path / "001.wav.txt").write_text("Rates rose to fifteen percent that morning in London.", encoding="utf-8")
    (tmp_path / "002.wav.txt").write_text("The pound fell.", encoding="utf-8")
    monkeypatch.setattr(check, "_transcribe", lambda wav: "Cats sat on a mat all day long, nothing more." if wav.name == "001.wav" else "The pound fell.")
    with pytest.raises(CheckFailed):
        check.reading(tmp_path)
    assert (tmp_path / "001.wav").exists() and (tmp_path / "002.wav").exists()  # the voice step's own ear checked each take
