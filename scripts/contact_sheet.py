"""A contact sheet of a planned film, drawn by the film's own page exactly as the render draws it: two stills of every
scene (a third in and two thirds in), in order, each labelled with its time, kind and frame. For looking at the whole
film before it is rendered, not at chosen frames. Usage: python scripts/contact_sheet.py <production folder> <out folder>"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

from studio.production import render

W, H, COLS = 384, 216, 6  # one still a fifth of the frame wide; six to a row


def stills(wd: Path, out: Path) -> list[tuple[Path, str]]:
    from playwright.sync_api import sync_playwright

    plan = json.loads((wd / "shots.json").read_text(encoding="utf-8"))
    evidence = json.loads((wd / "evidence.json").read_text(encoding="utf-8"))
    pack = evidence.get("facts", evidence) if isinstance(evidence, dict) else evidence
    page_file = render.build_page(wd, plan, pack)
    out.mkdir(parents=True, exist_ok=True)
    got, errors = [], []
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, args=["--disable-gpu", "--allow-file-access-from-files"])
        page = b.new_page(viewport={"width": 1920, "height": 1080})
        page.on("pageerror", lambda e: errors.append(str(e)[:200]))
        page.goto(page_file.as_uri(), timeout=120000)
        page.evaluate("window.ready")
        for i, s in enumerate(plan["shots"]):
            for part in (1, 2):
                t = s["start"] + (s["end"] - s["start"]) * part / 3
                page.evaluate(f"window.seek({t})")
                f = out / f"{i:03d}_{part}.jpg"
                page.screenshot(path=str(f), type="jpeg", quality=80)
                label = f"{i} {int(t // 60)}:{t % 60:04.1f} {s['kind']}" + (f" {s['frame']}" if s.get("frame") else "") + (f" {s['move']}" if s.get("move") and part == 1 else "")
                got.append((f, label))
        b.close()
    if errors:
        print("page errors:", errors[:5])
    return got


def sheets(got: list[tuple[Path, str]], out: Path, per: int = 48) -> list[Path]:
    made = []
    for n in range(0, len(got), per):
        part = got[n:n + per]
        rows = (len(part) + COLS - 1) // COLS
        sheet = Image.new("RGB", (COLS * W, rows * (H + 18)), "white")
        d = ImageDraw.Draw(sheet)
        for j, (f, label) in enumerate(part):
            x, y = (j % COLS) * W, (j // COLS) * (H + 18)
            sheet.paste(Image.open(f).resize((W, H)), (x, y + 18))
            d.text((x + 4, y + 3), label, fill="black")
        path = out / f"sheet_{n // per + 1:02d}.jpg"
        sheet.save(path, quality=85)
        made.append(path)
    return made


if __name__ == "__main__":
    wd, dst = Path(sys.argv[1]), Path(sys.argv[2])
    for p in sheets(stills(wd, dst / "stills"), dst):
        print(p)
