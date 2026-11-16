"""The sheets' drawings on Kaggle's free T4 (16 Nov 2026: the owner chose Kaggle over Modal), with the line's own kernel
code (studio.providers.kaggle) in a kernel of their own, so a sheet never takes the line's run. Needs KAGGLE_USERNAME and
KAGGLE_API_TOKEN in .env:

    uv run python scripts/kaggle_draw.py   (or import draw())
"""
from pathlib import Path

from studio.providers import kaggle

SLUG = "studio-draw"
PATIENCE_S = 6 * 3600  # a T4 can sit hours in Kaggle's queue (16 Nov 2026: over an hour queued)


def draw(asks: list[dict], out: Path, refs: dict[str, Path] | None = None) -> list[Path]:
    """Each ask {name, prompt, width, height, seed, refs?} drawn to out/<name>.png. refs: the reference pictures an ask
    may name, so one person keeps one face across poses and places."""
    return kaggle.draw(asks, out, refs=refs, slug=SLUG, patience_s=PATIENCE_S)


def _api():
    from studio.core import runtime, settings
    return settings.kaggle_client(runtime.cfg())
