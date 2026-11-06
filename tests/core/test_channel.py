from pathlib import Path

import pytest
from conftest import write_channel

from studio.core import channel as ch
from studio.core import runtime
from studio.core.settings import ROOT, Settings


def test_a_folder_is_a_channel(rt):
    write_channel(rt.cfg().channels_dir, "maps-one", audited="true")
    write_channel(rt.cfg().channels_dir, "maps-two")
    got = ch.all_channels()
    assert [c.slug for c in got] == ["maps-one", "maps-two"]
    one = ch.get("maps-one")
    assert one.audited is True and one.voice.name == "Puck" and one.voice.models == ("m-one", "m-two")
    assert ch.get("maps-two").audited is False


def test_each_channel_has_its_own_token_and_data(rt):
    write_channel(rt.cfg().channels_dir, "one")
    write_channel(rt.cfg().channels_dir, "two")
    a, b = ch.get("one"), ch.get("two")
    assert a.token_path != b.token_path and a.data != b.data
    assert a.upload_url.startswith("https://studio.youtube.com/channel/UCtest")


@pytest.mark.parametrize("slug", ["../etc", "Bad", "", "a/b"])
def test_a_bad_slug_is_refused(rt, slug):
    with pytest.raises(ch.ChannelError):
        ch.get(slug)


def test_a_missing_field_names_itself(rt):
    d = rt.cfg().channels_dir / "broken"
    d.mkdir()
    (d / "channel.toml").write_text('[channel]\nname = "x"\n', encoding="utf-8")
    with pytest.raises(ch.ChannelError, match="broken"):
        ch.get("broken")


def test_an_unknown_publish_mode_is_refused(rt):
    d = write_channel(rt.cfg().channels_dir, "odd")
    text = (d / "channel.toml").read_text(encoding="utf-8").replace("audited = false", 'audited = false\nmode = "always"')
    (d / "channel.toml").write_text(text, encoding="utf-8")
    with pytest.raises(ch.ChannelError, match="publish.mode"):
        ch.get("odd")


def test_every_real_channel_in_the_repo_loads():
    runtime.set(cfg=Settings(channels_dir=ROOT / "channels"), ledger=None)
    found = ch.all_channels()
    assert found, "the repo should hold at least one channel"
    from studio import formats
    for c in found:
        assert c.format in formats.REGISTRY, c.slug
        assert Path(ROOT / "channels" / c.slug / "channel.toml").exists()
