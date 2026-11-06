"""Map films: narrated explainers drawn from real data, satellite images and public photographs. Picture tools load only inside
the heavy steps, so the VPS can run the engine without them."""
from studio.formats import register
from studio.formats.base import Format, Step


def _prepare(store, p):
    from studio.formats.map_film import steps
    return steps.prepare(store, p)


def _voice(store, p):
    from studio.formats.map_film import voice
    return voice.run(store, p)


def _score(store, p):
    from studio.formats.map_film import steps
    return steps.score(store, p)


def _picture(store, p):
    from studio.formats.map_film import steps
    return steps.picture(store, p)


def _check(store, p):
    from studio.formats.map_film import check
    return check.run(store, p)


def _package(store, p):
    from studio.formats.map_film import steps
    return steps.package(store, p)


FORMAT = register(Format("map_film", (
    Step("prepare", _prepare, heavy=True),
    Step("voice", _voice),
    Step("score", _score),
    Step("picture", _picture, heavy=True),
    Step("check", _check, heavy=True),
    Step("package", _package, heavy=True),
)))
