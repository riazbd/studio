"""Turn (story intent for the shot) + (Gemini's physical reading of the image) into physics parameters.
No scene names, no per-scene numbers: everything comes from general rules, so it works for any future scene.

intent (from the story plan):  {"weather": "clear|cloudy|overcast|fog|drizzle|rain|downpour|storm|snow|blizzard",
                                "time": "<phase name>" or "sun_elev": deg, "season": str, "climate": str}
desc   (from scene_understand.py on the actual image)
"""
import math

from lightmodel import light_at                     # local-import
from seasonmodel import CLIMATES, allowed            # local-import

TIME_TO_ELEV = {"deep_night": -40, "night": -25, "late_night": -50, "midnight": -55, "pre_dawn": -14, "blue_hour": -4,
                "sunrise": 1, "golden_hour": 5, "morning": 22, "midday": 60, "afternoon": 30, "sunset": 1,
                "dusk": -3, "evening": -8}
WEATHER = {  # precipitation intensity, wind floor (Beaufort-ish 0-3), cloud cover, haze
    "clear": (0.0, 0, 0.1, 0.03), "cloudy": (0.0, 0.5, 0.5, 0.05), "overcast": (0.0, 0.7, 1.0, 0.08),
    "fog": (0.0, 0.2, 1.0, 0.35), "drizzle": (0.35, 0.6, 1.0, 0.10), "rain": (0.8, 1.0, 1.0, 0.12),
    "downpour": (1.25, 1.4, 1.0, 0.18), "storm": (1.45, 2.4, 1.0, 0.16), "snow": (0.7, 0.5, 1.0, 0.10),
    "blizzard": (1.4, 2.6, 1.0, 0.30),
}
WIND_PX = [15, 70, 170, 320]        # mean near-ground wind on screen (px/s) for strength 0..3


def derive(intent, desc):
    p = {}
    # ---- time and light
    elev = intent.get("sun_elev")
    if elev is None:
        elev = TIME_TO_ELEV.get(intent.get("time") or desc.get("time_of_day"), desc.get("sun_elevation_deg", 20))
    rising = intent.get("time") in ("pre_dawn", "blue_hour", "sunrise", "morning") or desc.get("time_of_day") in ("pre_dawn", "sunrise", "morning")
    climate = intent.get("climate") or desc.get("climate") or "temperate"
    climate = climate if climate in CLIMATES else "temperate"
    season = intent.get("season") or desc.get("season")
    if season not in CLIMATES[climate]["seasons"]:
        season = next(iter(CLIMATES[climate]["seasons"]))
    light = light_at(elev, season={"summer": "summer"}.get(season, season), rising=rising)
    p.update(sun_elev=elev, light=light, climate=climate, season=season)

    # ---- weather and wind
    weather = intent.get("weather") or desc.get("weather_visible") or "clear"
    precip, wind_floor, cover, haze = WEATHER.get(weather, WEATHER["clear"])
    s = CLIMATES[climate]["seasons"][season]
    seen = (desc.get("wind") or {}).get("strength", 0) or 0
    strength = max(wind_floor, seen) * s["wind"]
    direction = (desc.get("wind") or {}).get("direction", "none")
    if direction == "none":
        direction = "right"                                   # any consistent direction; the whole scene shares it
    lo = min(int(strength), 2)                                   # interpolate the Beaufort-like table
    speed = WIND_PX[lo] + (WIND_PX[lo + 1] - WIND_PX[lo]) * min(1.0, strength - lo)
    p["wind"] = dict(direction=direction, speed=round(speed, 1), gustiness=round(0.3 + 0.2 * min(strength, 3), 2))
    p["haze"] = haze + s["haze"] * 0.5
    p["cloud_cover"] = cover

    # ---- precipitation type follows physics: snow needs a snow climate and a cold season
    kind = None
    if precip > 0:
        kind = "snow" if weather in ("snow", "blizzard") else "rain"
        ok, why = allowed(climate, season, "snowfall" if kind == "snow" else "steady_rain")
        if not ok:                                               # the story asked for something nature would not do here
            kind = None
            p.setdefault("notes", []).append("story/intent conflict: " + why)
    p["precip"] = dict(kind=kind, intensity=precip) if kind else None
    p["lightning"] = weather == "storm"

    # ---- geometry from the image
    behind_glass = bool(desc.get("camera_behind_glass")) or desc.get("setting") == "indoor"
    p["behind_glass"] = behind_glass
    p["flames"] = [l for l in desc.get("light_sources", []) if l.get("kind") == "flame"]       # these flicker
    p["steady_lights"] = [l for l in desc.get("light_sources", []) if l.get("kind") in ("electric", "window", "screen")]
    night = elev < -6
    life = []
    for e in light["life"]:
        ok, _ = allowed(climate, season, e, night=night)
        if ok and (e != "fireflies" or "fireflies" in s["life"]["night"]):
            life.append(e)
    if night and precip == 0 and "fireflies" in s["life"]["night"] and not behind_glass:
        life.append("fireflies")
    p["life"] = sorted(set(life))
    p["stars"] = light["star_visibility"] * (1 - cover) if not behind_glass else 0.0
    p["dust_in_beams"] = 0 <= elev < 25 and precip == 0 and cover < 0.6
    p["cloud_shadows"] = elev > 8 and 0.2 < cover < 0.8 and not behind_glass
    return p


if __name__ == "__main__":
    import json
    storm_desc = {"setting": "outdoor", "camera_behind_glass": False, "wind": {"direction": "left", "strength": 1},
                  "light_sources": [{"kind": "window", "label": "attic"}], "climate": "temperate"}
    for intent in ({"weather": "storm", "time": "dusk", "season": "autumn", "climate": "temperate"},
                   {"weather": "snow", "time": "evening", "season": "dry_cool", "climate": "tropical_monsoon"},
                   {"weather": "clear", "time": "night", "season": "monsoon", "climate": "tropical_monsoon"},
                   {"weather": "clear", "time": "golden_hour", "season": "autumn", "climate": "temperate"}):
        r = derive(intent, storm_desc)
        print(intent["weather"], intent["time"], intent["season"], "->", json.dumps({k: r[k] for k in ("wind", "precip", "lightning", "life", "stars", "dust_in_beams", "cloud_shadows")} | {"notes": r.get("notes")}, default=str))
