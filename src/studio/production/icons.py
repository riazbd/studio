"""The icons drawn scenes may use: Tabler Icons (MIT), vendored in page/icons by scripts/vendor_icons.py. The model
picks from these names; any other name draws the plain circle, never a missing image."""
from pathlib import Path

FOLDER = Path(__file__).parent / "page" / "icons"
VERSION = "3.48.0"
NAMES = ("building-bank", "coins", "cash", "currency-pound", "currency-dollar", "currency-euro", "currency-yen", "chart-line", "chart-bar",
         "trending-up", "trending-down", "users", "user", "briefcase", "building", "building-factory", "home", "ship", "truck", "plane",
         "droplet", "gas-station", "wheat", "world", "flag", "scale", "gavel", "file-text", "news", "lock", "shield", "alert-triangle",
         "arrows-exchange", "arrow-right", "clock", "calendar", "percentage", "receipt", "pig-money", "circle")


def name(raw) -> str:
    """The vendored icon a model's word names; "circle" for anything else."""
    key = "-".join(str(raw or "").strip().lower().split())
    return key if key in NAMES else "circle"


def inline() -> dict[str, str]:
    """Every icon's SVG text, for the page to draw without fetching."""
    return {n: (FOLDER / f"{n}.svg").read_text(encoding="utf-8").strip() for n in NAMES}
