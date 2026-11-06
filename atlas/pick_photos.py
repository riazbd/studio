"""Download the candidate photos and lay them out for choosing. python pick_photos.py"""
import json
import time
from pathlib import Path

import requests
from PIL import Image, ImageDraw

M = Path("C:/projects/idea/story-factory/data/maps/sandhills/media")
UA = {"User-Agent": "map-film-research/1.0"}
c = json.loads((M / "commons.json").read_text(encoding="utf-8"))
WANT = ["J.C. Cram sod house", "Sylvester Rawding", "Isadore Haumont", "Mitchell sod house", "Reyner sod house", "Frederic Schreyer",
        "Alkaline Lakes Area, Nebraska Sandhills 01", "Alkaline Lakes Area, Nebraska Sandhills 06", "Alkaline Lakes Area, Nebraska Sandhills 10",
        "Sand Hills Grassland Near Seneca, Nebraska 02", "Sand Hills Grassland Near Seneca, Nebraska 04", "Sand Hills Grassland Near Seneca, Nebraska 06",
        "Nebraska Sandhills NE97 Hooker County 1", "Nebraska Sandhills NE97 Hooker County 3", "Hyannis, Nebraska downtown 3",
        "Arthur Pilgrim Holiness Church from SW 1", "Arthur Pilgrim Holiness Church from S.", "Nebraska National Forest, Bessey Ranger District, no. 1",
        "Nebraska National Forest, Bessey Ranger District, no. 3", "Nebraska National Forest, Bessey Ranger District, no. 5",
        "Valentine National Wildlife Refuge (40183935343)", "Valentine National Wildlife Refuge (47096645132)",
        "Valentine National Wildlife Refuge (32227261117)", "Fort Niobrara National Wildlife Refuge (51535322291)"]
picked = {}
for w in WANT:
    t = next((k for k in c if w in k and not k.endswith(".tif")), None)
    if not t:
        print("none", w)
        continue
    dest = M / (t[5:].rsplit(".", 1)[0][:70].replace("/", "_") + ".jpg")
    if not dest.exists():
        r = requests.get(c[t]["url"], headers=UA, timeout=120)
        if r.status_code != 200:
            print("fail", r.status_code, t)
            continue
        dest.write_bytes(r.content)
        time.sleep(1)
    picked[dest.name] = {"title": t, "license": c[t]["license"], "page": c[t]["page"], "artist": c[t]["artist"], "date": c[t]["date"]}
(M / "picked.json").write_text(json.dumps(picked, indent=1, ensure_ascii=False))
cols, w, h = 5, 384, 256
names = list(picked)
sheet = Image.new("RGB", (cols * w, h * ((len(names) + cols - 1) // cols)), "black")
for i, n in enumerate(names):
    im = Image.open(M / n).convert("RGB")
    im.thumbnail((w, h))
    sheet.paste(im, (w * (i % cols), h * (i // cols)))
    ImageDraw.Draw(sheet).text((w * (i % cols) + 4, h * (i // cols) + 4), f"{i} {n[:44]}", fill="yellow")
sheet.save(M / "sheet.jpg", quality=85)
print(len(names))
