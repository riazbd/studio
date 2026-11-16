from datetime import datetime, timezone

import pytest

from studio.core import slots
from studio.core.channel import ChannelError

MONDAY = datetime(2026, 11, 16, 15, tzinfo=timezone.utc)


def test_every_day_is_a_publishing_day_unless_the_channel_names_some():
    assert all(slots.allowed(MONDAY.replace(day=16 + i), ()) for i in range(7))
    days = ("mon", "wed", "fri")
    assert [slots.allowed(MONDAY.replace(day=16 + i), days) for i in range(7)] == [True, False, True, False, True, False, False]


def test_the_next_slot_skips_to_a_publishing_day():
    days = ("mon", "wed", "fri")
    assert slots.following(MONDAY, days).strftime("%a") == "Wed"
    assert slots.following(MONDAY.replace(day=20), days).strftime("%a") == "Mon"  # Friday to Monday
    assert slots.following(MONDAY, ()).strftime("%a") == "Tue"


def test_a_channel_names_its_publishing_days(tmp_path):
    from conftest import write_channel
    from studio.core import channel, runtime
    d = write_channel(runtime.cfg().channels_dir, "c")
    toml = (d / "channel.toml").read_text(encoding="utf-8").replace('[publish]\n', '[publish]\ndays = ["mon", "wed", "fri"]\n')
    (d / "channel.toml").write_text(toml, encoding="utf-8")
    assert channel.get("c").publish_days == ("mon", "wed", "fri")
    (d / "channel.toml").write_text(toml.replace('"fri"', '"friday"'), encoding="utf-8")
    with pytest.raises(ChannelError):
        channel.get("c")
