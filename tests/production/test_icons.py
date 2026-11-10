"""Drawn scenes tell an action with icons (visuals v3): a vetted open set kept in the repo, so a page never fetches
anything and a name the model invents can never draw a missing image."""
from studio.production import icons
from studio.production.render import PAGE


def test_every_name_has_its_svg_and_the_licence_is_kept():
    folder = PAGE / "icons"
    assert (folder / "LICENSE").read_text(encoding="utf-8").startswith("MIT License")
    for name in icons.NAMES:
        svg = (folder / f"{name}.svg").read_text(encoding="utf-8")
        assert svg.lstrip().startswith("<svg") and "<path" in svg, name


def test_an_unknown_icon_falls_back_to_the_circle():
    assert icons.name("rocket-ship-of-money") == "circle" and icons.name("Building Bank") == "building-bank" and icons.name(None) == "circle"


def test_the_page_gets_every_icon_inline():
    got = icons.inline()
    assert set(got) == set(icons.NAMES) and all(v.startswith("<svg") for v in got.values())
