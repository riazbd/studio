"""A look per film (visuals v3, 10 Nov 2026): YouTube penalises mass-produced films that differ by little, so each film
draws its palette and type from fixed sets, never the palette of the last two films nor the whole look of the last six."""
from conftest import TOPIC

from studio.core import jsonio
from studio.production import look


def past(*pairs):
    return [look.look(p, t) for p, t in pairs]


def test_a_look_never_repeats_the_last_two_palettes_or_the_last_six_looks():
    history = []
    for i in range(40):
        got = look.choose(history, f"film-{i}")
        assert got["palette"] not in {h["palette"] for h in history[-2:]}
        assert (got["palette"], got["type"]) not in {(h["palette"], h["type"]) for h in history[-6:]}
        history.append(got)
    assert len({(h["palette"], h["type"]) for h in history}) >= 10


def test_the_first_film_gets_a_look_with_every_token_and_font():
    got = look.choose([], "first")
    assert got["palette"] in look.PALETTES and got["type"] in look.TYPES
    assert {"--accent", "--accent2", "--dark1", "--dark2", "--dark3", "--sea", "--land", "--border", "--lit2", "--sans", "--serif"} <= set(got["tokens"])
    assert got["tokens"]["--accent"] == "#f2a31c"  # the brand colour never changes


def test_the_look_is_the_same_on_a_rerun():
    h = past(("harbour", "classic"), ("slate", "press"))
    assert look.choose(h, "a-film") == look.choose(h, "a-film")


def test_past_looks_come_from_the_channels_other_films_oldest_first(store):
    a, b, me = (store.create(x, TOPIC, "T") for x in ("film-a", "film-b", "me"))
    for p, l in ((a, ("harbour", "classic")), (b, ("plum", "modern")), (me, ("rust", "press"))):
        jsonio.write(store.workdir(p) / "shots.json", {"look": look.look(*l), "shots": []})
    assert [x["palette"] for x in look.past_looks(store, me)] == ["harbour", "plum"]
