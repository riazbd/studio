import pytest
from conftest import write_channel

from studio.core import channel as ch
from studio.core import runtime
from studio.core.settings import ROOT, Settings


def test_a_folder_is_a_channel(rt):
    write_channel(rt.cfg().channels_dir, "maps-one")
    write_channel(rt.cfg().channels_dir, "maps-two")
    assert [c.slug for c in ch.all_channels()] == ["maps-one", "maps-two"]
    one = ch.get("maps-one")
    assert one.voice.name == "Puck" and one.voice.models == ("m-one", "m-two") and one.category == "27"


def test_each_channel_has_its_own_token_and_data(rt):
    write_channel(rt.cfg().channels_dir, "one")
    write_channel(rt.cfg().channels_dir, "two")
    a, b = ch.get("one"), ch.get("two")
    assert a.token_path != b.token_path and a.data != b.data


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


def test_every_real_channel_in_the_repo_loads_and_its_format_exists():
    runtime.set(cfg=Settings(channels_dir=ROOT / "channels"), ledger=None)
    found = ch.all_channels()
    assert found, "the repo should hold at least one channel"
    from studio.pipeline import steps
    for c in found:
        assert c.format in steps.REGISTRY, c.slug
