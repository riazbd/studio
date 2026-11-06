"""Contact sheets of the film for checking: python atlas/sheet.py name t1 t2 t3 ..."""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path("C:/projects/idea/story-factory/data/maps/sandhills/out")
HERE = Path(__file__).parent
name, ts = sys.argv[1], sys.argv[2:]
subprocess.run([sys.executable, str(HERE / "sandhills_film.py"), "frames", *ts], check=True, stderr=subprocess.DEVNULL)
cols = 3
rows = (len(ts) + cols - 1) // cols
sheet = Image.new("RGB", (640 * cols, 360 * rows))
for i, t in enumerate(ts):
    im = Image.open(OUT / f"f_{t}.jpg").resize((640, 360))
    ImageDraw.Draw(im).text((6, 6), str(t), fill="white")
    sheet.paste(im, (640 * (i % cols), 360 * (i // cols)))
sheet.save(OUT / f"{name}.jpg", quality=85)
