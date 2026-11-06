"""Public imagery for the Sandhills film: Sentinel-2 true colour (Copernicus), and a list of Commons photos with licences."""
import json
from pathlib import Path

import requests

OUT = Path("C:/projects/idea/story-factory/data/maps/sandhills/media")
OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "map-film-research/1.0"}


def sentinel(name, lon, lat):
    r = requests.post("https://earth-search.aws.element84.com/v1/search", headers=UA, timeout=120, json={
        "collections": ["sentinel-2-l2a"], "intersects": {"type": "Point", "coordinates": [lon, lat]},
        "datetime": "2024-06-01T00:00:00Z/2025-09-15T00:00:00Z", "limit": 100,
        "query": {"eo:cloud_cover": {"lt": 2}}}).json()
    items = [i for i in r["features"] if i["properties"]["datetime"][5:7] in ("06", "07", "08")]
    items.sort(key=lambda i: (i["properties"].get("s2:nodata_pixel_percentage", 100), i["properties"]["eo:cloud_cover"]))
    it = items[0]
    print(name, it["id"], it["properties"]["datetime"][:10], "cloud", it["properties"]["eo:cloud_cover"],
          "nodata", it["properties"].get("s2:nodata_pixel_percentage"), it["properties"]["proj:code"] if "proj:code" in it["properties"] else "")
    href = it["assets"]["visual"]["href"]
    dest = OUT / f"{name}.tif"
    if not dest.exists():
        with requests.get(href, stream=True, timeout=600, headers=UA) as g:
            g.raise_for_status()
            with dest.open("wb") as f:
                for c in g.iter_content(1 << 20):
                    f.write(c)
    (OUT / f"{name}.json").write_text(json.dumps({"id": it["id"], "date": it["properties"]["datetime"], "bbox": it["bbox"],
                                                  "transform": it["assets"]["visual"].get("proj:transform"),
                                                  "epsg": it["properties"].get("proj:epsg") or it["properties"].get("proj:code"),
                                                  "shape": it["assets"]["visual"].get("proj:shape")}))
    print(" saved", dest.stat().st_size // (1 << 20), "MB")


def commons(queries):
    out = {}
    for q in queries:
        r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA, timeout=60, params={
            "action": "query", "format": "json", "generator": "search", "gsrsearch": f"{q} filetype:bitmap", "gsrnamespace": 6,
            "gsrlimit": 30, "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 1600}).json()
        for p in r.get("query", {}).get("pages", {}).values():
            ii = p["imageinfo"][0]
            m = ii["extmetadata"]
            lic = m.get("LicenseShortName", {}).get("value", "")
            if ii["width"] < 1000 or not any(k in lic.lower() for k in ("public domain", "pd", "cc0", "cc by", "cc-by")) or "nc" in lic.lower().split("-"):
                continue
            out[p["title"]] = dict(url=ii["thumburl"], w=ii["width"], h=ii["height"], license=lic, page=ii["descriptionurl"],
                                   artist=m.get("Artist", {}).get("value", "")[:120],
                                   date=m.get("DateTimeOriginal", {}).get("value", "")[:40],
                                   desc=m.get("ImageDescription", {}).get("value", "")[:200], q=q)
    (OUT / "commons.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    return out


if __name__ == "__main__":
    sentinel("halsey", -100.30, 41.87)   # the hand-planted forest among the dunes
    sentinel("cherry", -101.05, 42.55)   # the lake country south of Valentine
    found = commons(["Solomon Butcher sod house Nebraska", "Nebraska homesteaders sod house 1900", "Nebraska Sandhills", "Sand Hills Nebraska cattle",
                     "Kinkaid Nebraska homestead", "Bartlett Richards", "Nebraska National Forest Halsey", "Arthur Nebraska church straw bale",
                     "Valentine National Wildlife Refuge", "Sandhills ranch Nebraska windmill"])
    print(len(found))
    for k, v in found.items():
        print(v["q"][:18], "|", k[5:70], "|", v["w"], "|", v["license"][:18], "|", str(v["date"])[:12])
