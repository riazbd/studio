"""Build the natural-sound library from Freesound, CC0 (public domain) only, with provenance recorded.
Each category is a physical sound source; the audio engine mixes them by the shot's physics.
Usage: python sfx_library.py [per_category]"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "sfx")
CATS = {
    "rain_on_glass": ["rain on window interior", "rain hitting window"],
    "rain_on_water": ["rain on lake", "rain on pond water surface", "rain puddle"],
    "rain_on_leaves": ["rain forest leaves", "rain on trees"],
    "rain_on_roof": ["rain on roof interior", "rain on tin roof"],
    "rain_light": ["light rain drizzle outdoor", "gentle rain ambience"],
    "rain_heavy": ["heavy rain downpour", "torrential rain"],
    "thunder_near": ["thunder crack close", "thunder clap"],
    "thunder_far": ["distant thunder rumble", "thunder rolling far"],
    "wind_gentle": ["gentle breeze grass", "light wind field"],
    "wind_strong": ["strong wind gusts storm", "howling wind"],
    "wind_trees": ["wind in trees leaves rustling", "wind through forest"],
    "sea_calm": ["calm sea waves shore", "gentle ocean waves"],
    "sea_rough": ["rough sea waves crashing storm", "stormy ocean"],
    "lake_lapping": ["lake water lapping shore", "gentle water lapping"],
    "stream": ["small stream brook", "creek water flowing"],
    "crickets": ["crickets night", "field crickets summer night"],
    "night_insects": ["summer night ambience insects", "night insects ambience"],
    "frogs": ["frogs night pond", "frogs croaking"],
    "birds_dawn": ["dawn chorus birds", "morning birds"],
    "birds_day": ["songbirds forest day", "birds singing park"],
    "birds_evening": ["evening birds dusk", "blackbird evening"],
    "owl": ["owl hooting night", "tawny owl"],
    "fire": ["fireplace crackling", "campfire crackle"],
    "room_tone": ["quiet room tone", "room ambience quiet"],
    "cat_purr": ["cat purring", "cat purr close"],
    "snow_ambience": ["winter snow ambience quiet", "snowfall ambience"],
    "village_evening": ["village evening ambience distant", "rural evening ambience"],
}


BAD = r"interweb|starship|desk|classroom|coffee|office|bowl|bat|footstep|walking|running|splash|flounder|simulation|aircraft|donkey|city|urban|distortion|lightning 4-30|parabolic|nighthawk|kookaburra|suburban|twister|polyethylene|indoors? wind|inside house|hurricane|typhoon"
NAME_NEED = {"rain_on_glass": "window|glass", "rain_on_water": "rain", "rain_heavy": "rain|downpour", "rain_light": "rain|drizzle", "rain_on_leaves": "rain", "wind_trees": "wind|breeze|rustl", "wind_gentle": "wind|breeze|meadow|grass", "room_tone": "room|quiet|silence", "snow_ambience": "winter|snow", "night_insects": "cricket|insect|night", "birds_day": "bird", "birds_evening": "bird|evening|dusk", "thunder_far": "thunder", "rain_on_roof": "roof"}


def key():
    for line in open(os.path.join(ROOT, "..", "..", ".env"), encoding="utf-8"):
        if line.startswith("FREESOUND_API_KEY="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("FREESOUND_API_KEY missing in .env")


def search(q, tok):
    params = {"query": q, "filter": 'license:"Creative Commons 0" duration:[15 TO 900]',
              "fields": "id,name,duration,license,username,url,num_downloads,avg_rating,previews,tags",
              "sort": "score", "page_size": 30, "token": tok}
    for attempt in range(3):
        try:
            return json.load(urllib.request.urlopen("https://freesound.org/apiv2/search/?" + urllib.parse.urlencode(params), timeout=60))["results"]
        except Exception as e:
            time.sleep(3)
    return []


def main(per=3):
    tok = key()
    manifest_path = os.path.join(ROOT, "manifest.json")
    manifest = json.load(open(manifest_path)) if os.path.exists(manifest_path) else {}
    for cat, queries in CATS.items():
        os.makedirs(os.path.join(ROOT, cat), exist_ok=True)
        have = [m for m in manifest.values() if m["category"] == cat]
        if len(have) >= per:
            continue
        seen, picks = {m["id"] for m in manifest.values()}, []
        for q in queries:
            for r in search(q, tok):
                if r["id"] in seen or "zero" not in r["license"]:
                    continue
                text = (r["name"] + " " + " ".join(r.get("tags", []))).lower()
                nm = r["name"].lower()
                if re.search(r"music|song|beat|synth|voice|talk|people|traffic|siren|game|sci-?fi|design", text):
                    continue                                          # nature only: no music, voices, traffic, designed fx
                if re.search(BAD, nm) or (cat in NAME_NEED and not re.search(NAME_NEED[cat], nm)):
                    continue                                          # the name itself must say what it is
                if r.get("avg_rating") and r["avg_rating"] < 3.5:
                    continue
                picks.append(r); seen.add(r["id"])
                if len(picks) + len(have) >= per:
                    break
            if len(picks) + len(have) >= per:
                break
        for r in picks:
            url = r["previews"].get("preview-hq-mp3")
            fn = re.sub(r"[^A-Za-z0-9_.-]+", "_", f"{r['id']}_{r['name']}")[:80]
            fn = fn if fn.endswith(".mp3") else fn + ".mp3"
            path = os.path.join(ROOT, cat, fn)
            try:
                urllib.request.urlretrieve(url, path)
            except Exception as e:
                print("  download failed", r["id"], e); continue
            manifest[str(r["id"])] = {"id": r["id"], "category": cat, "file": f"{cat}/{fn}", "name": r["name"],
                                      "author": r["username"], "license": r["license"], "source": r["url"],
                                      "duration": r["duration"]}
            print(f"{cat:16s} {r['duration']:6.1f}s  {r['name'][:60]}  ({r['username']})", flush=True)
        json.dump(manifest, open(manifest_path, "w"), indent=1)
    print("library:", len(manifest), "sounds")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
