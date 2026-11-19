"""Climate x season rules, place-agnostic: whatever place the image shows, its OWN climate and season cycle apply.
Gemini identifies the climate class (Koppen-like) and the season within that climate's own cycle; these rules then
say what nature looks, sounds and behaves like there, which effects are plausible, and which are forbidden."""

# Each climate has its own season cycle. Per season: typical max sun elevation (deg, mid-latitude-ish for that climate),
# humidity haze, wind tendency, weather odds, vegetation state, wildlife (day/night), and characteristic effects.
CLIMATES = {
    "temperate": {
        "snow_possible": True,
        "seasons": {
            "spring": dict(max_sun=58, haze=.06, wind=.9, weather={"clear": .45, "cloudy": .35, "rain": .2},
                           plants=["blossoms", "fresh_leaves"], life={"day": ["songbirds", "bees", "butterflies"], "night": ["frogs"]},
                           effects=["petals_drifting", "pollen_motes", "light_showers"]),
            "summer": dict(max_sun=70, haze=.10, wind=.8, weather={"clear": .55, "cloudy": .25, "storm": .12, "rain": .08},
                           plants=["full_green"], life={"day": ["cicadas", "birds"], "night": ["crickets", "fireflies"]},
                           effects=["heat_haze", "thunderstorm", "fireflies", "dust_in_sunbeams"]),
            "autumn": dict(max_sun=45, haze=.10, wind=1.1, weather={"clear": .4, "cloudy": .3, "rain": .2, "fog": .1},
                           plants=["red_orange_leaves", "leaf_fall"], life={"day": ["migrating_birds"], "night": ["crickets"]},
                           effects=["falling_leaves", "morning_mist", "dew_sparkle"]),
            "winter": dict(max_sun=25, haze=.14, wind=.9, weather={"clear": .35, "overcast": .3, "snow": .25, "fog": .1},
                           plants=["bare_trees", "evergreens"], life={"day": ["few_birds"], "night": []},
                           effects=["snowfall", "breath_vapour", "chimney_smoke", "frost_sparkle", "long_low_shadows"]),
        }},
    "tropical_monsoon": {
        "snow_possible": False,
        "seasons": {
            "dry_cool": dict(max_sun=50, haze=.16, wind=.5, weather={"clear": .6, "fog": .3, "cloudy": .1},
                             plants=["dusty_green", "ripe_crops"], life={"day": ["birds"], "night": ["crickets"]},
                             effects=["morning_fog", "dew_sparkle", "dust_in_sunbeams"]),
            "hot_pre_monsoon": dict(max_sun=82, haze=.14, wind=1.0, weather={"clear": .5, "storm": .3, "cloudy": .2},
                                    plants=["flowering_trees", "dry_grass"], life={"day": ["cicadas", "koel"], "night": ["crickets"]},
                                    effects=["heat_haze", "sudden_squall", "dust_gusts"]),
            "monsoon": dict(max_sun=80, haze=.24, wind=1.3, weather={"rain": .5, "overcast": .3, "storm": .15, "cloudy": .05},
                            plants=["wet_glossy_green", "flooded_fields"], life={"day": ["frogs", "egrets"], "night": ["frogs", "fireflies"]},
                            effects=["steady_rain", "puddle_ripples", "wet_sheen", "dripping_eaves", "low_cloud_drift", "fireflies"]),
            "post_monsoon": dict(max_sun=62, haze=.05, wind=.8, weather={"clear": .6, "cloudy": .35, "rain": .05},
                                 plants=["tall_flowering_grass", "lush_green"], life={"day": ["birds"], "night": ["crickets"]},
                                 effects=["white_cumulus_drift", "grass_plumes_swaying"]),
        }},
    "tropical_wet": {
        "snow_possible": False,
        "seasons": {
            "wet_all_year": dict(max_sun=85, haze=.22, wind=.7, weather={"rain": .35, "cloudy": .35, "clear": .2, "storm": .1},
                                 plants=["rainforest_green"], life={"day": ["parrots", "insects"], "night": ["frogs", "insects"]},
                                 effects=["afternoon_downpour", "mist_in_canopy", "dripping_leaves"]),
        }},
    "mediterranean": {
        "snow_possible": False,
        "seasons": {
            "dry_summer": dict(max_sun=72, haze=.08, wind=.9, weather={"clear": .85, "cloudy": .15},
                               plants=["golden_dry_grass", "olive_green"], life={"day": ["cicadas"], "night": ["crickets"]},
                               effects=["heat_haze", "sea_breeze", "dust_in_sunbeams"]),
            "mild_wet_winter": dict(max_sun=32, haze=.08, wind=1.1, weather={"rain": .35, "cloudy": .35, "clear": .3},
                                    plants=["green_hills"], life={"day": ["birds"], "night": []},
                                    effects=["light_rain", "sea_spray", "drifting_clouds"]),
        }},
    "arid": {
        "snow_possible": False,
        "seasons": {
            "hot": dict(max_sun=80, haze=.12, wind=1.0, weather={"clear": .8, "dust": .2},
                        plants=["sparse_shrubs"], life={"day": [], "night": ["crickets"]},
                        effects=["heat_haze", "blowing_sand", "dust_devils"]),
            "cool": dict(max_sun=45, haze=.06, wind=.8, weather={"clear": .9, "cloudy": .1},
                         plants=["sparse_shrubs"], life={"day": ["birds"], "night": []},
                         effects=["crisp_stars", "cold_night_air"]),
        }},
    "subarctic_polar": {
        "snow_possible": True,
        "seasons": {
            "long_winter": dict(max_sun=8, haze=.12, wind=1.1, weather={"snow": .45, "clear": .35, "overcast": .2},
                                plants=["snow_covered_conifers"], life={"day": [], "night": []},
                                effects=["snowfall", "blowing_snow", "aurora", "breath_vapour", "low_sun_glow"]),
            "short_summer": dict(max_sun=45, haze=.05, wind=.7, weather={"clear": .5, "cloudy": .4, "rain": .1},
                                 plants=["tundra_green", "wildflowers"], life={"day": ["birds", "mosquitoes"], "night": []},
                                 effects=["midnight_sun_glow", "drifting_clouds"]),
        }},
    "highland": {
        "snow_possible": True,
        "seasons": {
            "warm": dict(max_sun=70, haze=.04, wind=1.2, weather={"clear": .5, "cloudy": .35, "rain": .15},
                         plants=["alpine_meadow"], life={"day": ["birds"], "night": []},
                         effects=["clouds_over_ridges", "valley_mist"]),
            "cold": dict(max_sun=35, haze=.04, wind=1.4, weather={"snow": .35, "clear": .45, "cloudy": .2},
                         plants=["snow_and_rock"], life={"day": [], "night": []},
                         effects=["snowfall", "blowing_snow", "summit_clouds"]),
        }},
}


def season_info(climate, season):
    c = CLIMATES[climate]
    return c["seasons"][season]


def allowed(climate, season, effect, night=False):
    """Hard physical / ecological rules, independent of any particular place. Returns (ok, reason)."""
    c = CLIMATES[climate]
    s = c["seasons"][season]
    cold_seasons = ("winter", "long_winter", "cold")
    if effect in ("snowfall", "blowing_snow", "frost_sparkle") and (not c["snow_possible"] or season not in cold_seasons):
        return False, f"no snow in {climate}/{season}"
    if effect == "fireflies" and (not night or "fireflies" not in s["life"]["night"]):
        return False, "fireflies only on warm humid nights"
    if effect == "heat_haze" and s["max_sun"] < 60:
        return False, "heat haze needs strong sun"
    if effect == "aurora" and climate not in ("subarctic_polar",):
        return False, "aurora only at high latitudes"
    return True, ""


if __name__ == "__main__":
    tests = [("temperate", "winter", "snowfall", False), ("tropical_monsoon", "dry_cool", "snowfall", False),
             ("tropical_monsoon", "monsoon", "fireflies", True), ("temperate", "winter", "fireflies", True),
             ("subarctic_polar", "long_winter", "aurora", True), ("mediterranean", "dry_summer", "heat_haze", False)]
    for cl, se, ef, n in tests:
        ok, why = allowed(cl, se, ef, n)
        print(f"{ef:10s} {cl:17s} {se:15s} night={n!s:5s} -> {'OK' if ok else 'NO: ' + why}")
