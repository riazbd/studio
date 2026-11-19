"""Build shots.json: each shot = image + story intent + Gemini's physical reading of that image."""
import json, re
def desc(n):
    t = open(f"out/understand/{n}.json", encoding="utf-8").read()
    return json.loads(t[:t.rindex("}") + 1])
S = {
 "storm":     ("storm3_s1.png", "storm3_s1", {"weather": "storm", "time": "dusk", "season": "autumn", "climate": "temperate"}),
 "snow":      ("snow3_s1.png", "snow3_s1", {"weather": "clear", "time": "evening", "season": "winter", "climate": "temperate"}),
 "night":     ("night_fireflies_s1.png", "night_fireflies_s1", {"weather": "clear", "time": "night", "season": "summer", "climate": "temperate"}),
 "autumn":    ("autumn_s1.png", "autumn_s1", {"weather": "clear", "time": "sunset", "season": "autumn", "climate": "temperate"}),
 "interior":  ("interior2_s1.png", "interior2_s1", {"weather": "rain", "time": "afternoon", "season": "autumn", "climate": "temperate"}),
 "snowfall":  ("snowfall_s2.png", "snowfall_s2", {"weather": "snow", "time": "afternoon", "season": "winter", "climate": "temperate"}),
 "sunshower": ("sunshower2_s1.png", "sunshower2_s1", {"weather": "rain", "sun_elev": 35, "season": "summer", "climate": "temperate"}),
}
shots = {}
for k, (img, d, intent) in S.items():
    try:
        dd = desc(d)
    except Exception:
        dd = None                                   # the kernel will ask Gemini itself
    shots[k] = {"image": img, "intent": intent, "desc": dd, "seconds": 10}
    print(k, "desc" if dd else "desc on kaggle")
json.dump(shots, open("shots.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(list(shots))
