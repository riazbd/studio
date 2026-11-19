"""Pick the cleanest candidate: no painted precipitation/lightning, no anatomy faults, no paper border.
Usage: python judge.py <img1> <img2> ..."""
import json, sys
from scene_understand import ask_prompt
P = """Inspect this illustration strictly. JSON only:
{"painted_rain": true|false, "painted_snowflakes_in_air": true|false, "painted_lightning": true|false,
 "paper_border_or_vignette": true|false, "anatomy_or_object_faults": "none" or short description,
 "overall_quality_1_10": n}
painted_snowflakes_in_air means falling flakes drawn in the air (not snow lying on the ground or roofs, and not stars)."""
res = {}
for im in sys.argv[1:]:
    try:
        r = ask_prompt(im, P)
    except Exception as e:
        r = {"error": str(e)[:100]}
    res[im] = r
    print(im, json.dumps(r), flush=True)
json.dump(res, open("out/judge_results.json", "w"), indent=1)
