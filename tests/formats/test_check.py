import subprocess

import imageio_ffmpeg
import pytest

from studio.core.errors import CheckFailed
from studio.formats.map_film import check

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
