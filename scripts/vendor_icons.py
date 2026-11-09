"""Fetches the Tabler outline icons named in studio.production.icons, at the pinned version, into the page's icons
folder with the MIT licence. Run once when the list changes: PYTHONPATH=src python scripts/vendor_icons.py"""
import sys

import requests

from studio.production import icons

BASE = f"https://cdn.jsdelivr.net/npm/@tabler/icons@{icons.VERSION}"


def main() -> int:
    icons.FOLDER.mkdir(parents=True, exist_ok=True)
    missing = []
    for n in icons.NAMES:
        r = requests.get(f"{BASE}/icons/outline/{n}.svg", timeout=60)
        if r.status_code != 200:
            missing.append(n)
            continue
        (icons.FOLDER / f"{n}.svg").write_text(r.text, encoding="utf-8", newline="\n")
    lic = requests.get(f"{BASE}/LICENSE", timeout=60)
    lic.raise_for_status()
    (icons.FOLDER / "LICENSE").write_text(lic.text, encoding="utf-8", newline="\n")
    print("missing:", missing or "none")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
