"""Ask Gemini (vision) for a physical description of a still image, as JSON the effects engine can follow.
Usage: python scene_understand.py <image> [model]"""
import base64, json, sys, time, urllib.request, urllib.error
from env import load                                # local-import

SCHEMA_PROMPT = """You are the physics supervisor for turning a single still illustration into a subtly animated shot.
Look at the image and describe ONLY what is physically there. Answer as JSON with exactly these keys:
{
 "setting": "indoor" | "outdoor" | "mixed",
 "camera_behind_glass": true|false,            // are we looking out through a window pane?
 "time_of_day": "deep_night"|"pre_dawn"|"blue_hour"|"sunrise"|"golden_hour"|"morning"|"midday"|"afternoon"|"sunset"|"dusk"|"evening"|"night",
 "sun_elevation_deg": -60..90,                 // best estimate from light colour, shadow length, sky; negative = below horizon
 "sun_azimuth": "left"|"right"|"behind_camera"|"in_front"|"overhead"|"unknown",
 "moon": {"visible": true|false, "phase": "new"|"crescent"|"half"|"gibbous"|"full"|"unknown"},
 "place_type": "...",                           // e.g. "temperate mountain village", "tropical coast", "desert town" - no specific country needed
 "climate": "temperate"|"tropical_monsoon"|"tropical_wet"|"mediterranean"|"arid"|"subarctic_polar"|"highland",
 "season": "...",                               // within THAT climate's own cycle: temperate spring|summer|autumn|winter; tropical_monsoon dry_cool|hot_pre_monsoon|monsoon|post_monsoon; tropical_wet wet_all_year; mediterranean dry_summer|mild_wet_winter; arid hot|cool; subarctic_polar long_winter|short_summer; highland warm|cold
 "season_evidence": "...",                      // what in the image tells you the season
 "weather_visible": "clear"|"cloudy"|"overcast"|"fog"|"rain"|"storm"|"snow",
 "painted_precipitation": true|false,          // are rain streaks, snowflakes or lightning bolts PAINTED into the image?
 "wind": {"direction": "left"|"right"|"none", "strength": 0-3},   // judge from bending grass/trees/hair, else 0
 "sun_or_moon": {"visible": true|false, "x": 0-1, "y": 0-1},       // normalised image position if visible
 "light_sources": [{"kind": "flame"|"electric"|"window"|"screen"|"lightning", "x": 0-1, "y": 0-1, "label": "..."}],
 "regions": [ // every distinct visible thing that matters for motion, with a rough box (x0,y0,x1,y1 normalised)
   {"label": "...", "material": "grass"|"leaves"|"tree_trunk"|"water_still"|"water_flowing"|"sea"|"sky"|"cloud"|"glass"|"fabric"|"hair"|"fur"|"smoke_source"|"steam_source"|"fire"|"light_shaft"|"animal"|"rigid", 
    "box": [x0,y0,x1,y1], "open_to_sky_above": true|false, "upward_facing_surface": true|false, "can_move": true|false}
 ],
 "rigid_must_not_move": ["people", "animals", "buildings", "furniture", ...],   // labels that must stay perfectly still
 "plausible_effects": ["..."],    // effects a careful animator would add here, e.g. "rain behind glass", "steam from tea cup", "fireflies over grass"
 "implausible_effects": ["..."]   // things that would break realism here, e.g. "rain inside the room", "flicker on electric lamp"
}
"light_shaft" = a visible beam/ray of light through air (sunbeams, god rays, light through a window); "animal" = any animal body (use "fur" only for fur that could move in wind).
"can_move" = could THIS thing really move a little right now: a living creature breathing, hair, loose cloth, leaves, grass, water, smoke = true; walls, furniture, frames, machines, glass, and anything dead, stuffed, mounted, carved, painted or a statue = false.
For every "animal" or "fur" region also add "alive": true|false (false for taxidermy, specimens, statues, toys, pictures, carcasses).
Be literal and conservative. Output JSON only."""

def ask(image_path, model=None):
    try:
        d = ask_prompt(image_path, SCHEMA_PROMPT, model)
        for r in d.get("regions", []):                            # Gemini sometimes answers on its 0..1000 grid
            b = r.get("box")
            if isinstance(b, list) and len(b) == 4 and max(b) > 1.5:
                r["box"] = [min(1.0, max(0.0, x / 1000)) for x in b]
        return d
    except Exception as e:
        if "ask_local" in globals():                              # on Kaggle: the local backup model
            print("gemini unavailable, using local VLM:", str(e)[:100], flush=True)
            return ask_local(image_path, SCHEMA_PROMPT)
        raise


def ask_video(video_path, prompt, model=None):
    """Same as ask_prompt but with a short mp4 (< 20 MB) inline."""
    return ask_prompt(video_path, prompt, model, mime="video/mp4")


MODELS = ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash"]   # separate quotas


_DOWN = {"until": 0.0}                                               # Gemini unreachable: stop trying for a while


def ask_prompt(image_path, prompt, model=None, mime="image/png"):
    if time.time() < _DOWN["until"]:
        raise RuntimeError("gemini marked unavailable")
    env = load()
    img = base64.b64encode(open(image_path, "rb").read()).decode()
    body = {"contents": [{"parts": [{"inline_data": {"mime_type": mime, "data": img}}, {"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1}}
    last = None
    for attempt in range(1 if "ask_local" in globals() else 6):
     for m in ([model] if model else MODELS):
      for key in env["GEMINI_KEYS"]:
        req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                                     data=json.dumps(body).encode(), headers={"x-goog-api-key": key, "Content-Type": "application/json"})
        try:
            r = json.load(urllib.request.urlopen(req, timeout=200))
            return json.loads(r["candidates"][0]["content"]["parts"][0]["text"])
        except urllib.error.HTTPError as e:
            last = f"{e.code} {e.read()[:200]!r}"
            if e.code in (429, 403, 500, 503):
                continue
            raise
        except (TimeoutError, OSError) as e:
            last = repr(e)
            continue
     time.sleep(65)
    _DOWN["until"] = time.time() + 1200                                   # don't stall every later call
    raise RuntimeError("all keys failed: " + str(last))

if __name__ == "__main__":
    t = time.time()
    out = ask(sys.argv[1], *(sys.argv[2:3]))
    print(json.dumps(out, indent=1)[:4000]); print(f"[{time.time() - t:.0f}s]")
