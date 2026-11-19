"""Nature audit: ask Gemini what would really move, change or be heard in this exact scene, then compare with
what the engine can do. Anything we cannot do yet goes into a growing backlog - so missing realism is found
automatically, scene after scene, instead of relying on anyone remembering it.
Usage: python nature_audit.py <image> '<intent json>'"""
import json, sys
from scene_understand import ask_prompt

CAPABILITIES = {  # what the engine can render today (grows over time)
    "wind_in_grass", "wind_in_leaves", "branch_sway", "cloud_drift", "cloud_billowing", "camera_parallax",
    "rain", "rain_splashes", "rain_ripples_on_water", "rain_behind_glass", "drops_on_window", "drops_running_down_glass",
    "snowfall", "fireflies", "stars_twinkle", "shooting_star", "lightning_bolt", "sheet_lightning", "flame_flicker",
    "fog_drift", "haze", "god_rays", "dust_motes", "cloud_shadows", "water_ripples_wind", "water_glints", "falling_leaves",
}

AUDIT_PROMPT = """You are both a field naturalist and a film cinematographer. This still image will become a short, slow,
realistic cinemagraph. The story says this shot is: {intent}.
List EVERY natural phenomenon that would really be moving, changing, glinting or audible in this exact place and moment,
from big to tiny (air, water, light, plants, animals, people's hair/clothes, smoke/steam, sounds). Be specific to what is
visible. For each give: name (snake_case), where (short), how it behaves physically, importance 1-5 (5 = viewers would
notice its absence), and the sound if any.
Also list things that must NOT happen here (physically wrong).
JSON only: {{"phenomena":[{{"name":"","where":"","behaviour":"","importance":1,"sound":""}}], "must_not":[""]}}"""


def audit(image, intent):
    res = ask_prompt(image, AUDIT_PROMPT.format(intent=json.dumps(intent)))
    have, missing = [], []
    for ph in res.get("phenomena", []):
        (have if ph["name"] in CAPABILITIES else missing).append(ph)
    return res, have, missing


if __name__ == "__main__":
    res, have, missing = audit(sys.argv[1], json.loads(sys.argv[2]))
    print("CAN DO   :", [p["name"] for p in have])
    print("MISSING  :", [(p["name"], p["importance"]) for p in sorted(missing, key=lambda p: -p["importance"])])
    print("MUST NOT :", res.get("must_not"))
    json.dump(res, open(sys.argv[1].rsplit(".", 1)[0] + "_audit.json", "w"), indent=1)
