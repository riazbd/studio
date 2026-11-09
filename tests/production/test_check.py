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
