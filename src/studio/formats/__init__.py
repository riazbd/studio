"""Every way of making a video. Add a package here and register its FORMAT."""
from studio.formats.base import Format, Step

REGISTRY: dict[str, Format] = {}


def register(fmt: Format) -> Format:
    REGISTRY[fmt.name] = fmt
    return fmt


def get(name: str) -> Format:
    if name not in REGISTRY:
        raise KeyError(f"unknown format: {name}")
    return REGISTRY[name]


__all__ = ["Format", "Step", "REGISTRY", "register", "get"]

from studio.formats import map_film  # noqa: E402,F401  (registers itself)
