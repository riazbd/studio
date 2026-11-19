"""One continuous light model for every moment of the day, driven by sun elevation (degrees) and season.
Effects take their colours from here instead of hard-coded constants, so rain at noon, at dusk and at
midnight carry the right light without anyone tuning them per scene."""
import math

import numpy as np


def kelvin_to_rgb(k):
    """Approximate black-body colour (Tanner Helland fit), normalised so max channel = 1."""
    t = k / 100.0
    r = 255.0 if t <= 66 else 329.698727446 * (t - 60) ** -0.1332047592
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * (t - 60) ** -0.0755148492
    b = 255.0 if t >= 66 else (0.0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    c = np.clip(np.array([r, g, b], np.float32), 0, 255) / 255.0
    return c / c.max()


def _lerp(a, b, u):
    return a + (b - a) * u


def _ramp(x, pts):
    """Piecewise-linear lookup: pts = [(x, value), ...] sorted by x."""
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, v0), (x1, v1) in zip(pts, pts[1:]):
        if x <= x1:
            return _lerp(v0, v1, (x - x0) / (x1 - x0))
    return pts[-1][1]


PHASES = [  # name, upper bound of sun elevation (deg)
    ("deep_night", -18), ("astronomical_twilight", -12), ("nautical_twilight", -6),
    ("blue_hour", -2), ("sunrise_sunset", 2), ("golden_hour", 8), ("morning_afternoon", 40), ("midday", 91),
]


def phase(elev):
    for name, hi in PHASES:
        if elev < hi:
            return name
    return "midday"


def light_at(elev, moon_elev=-10.0, moon_illum=0.5, season="summer", rising=True):
    """Everything an effect needs about the light at this moment."""
    # key light colour temperature: warm near the horizon, neutral high up; moonlight reads cool
    sun_k = _ramp(elev, [(-2, 2000), (2, 2400), (8, 3400), (20, 4800), (45, 5600), (90, 6000)])
    key = kelvin_to_rgb(sun_k) if elev > -2 else kelvin_to_rgb(7500) * np.array([0.85, 0.92, 1.0], np.float32)
    # key intensity (relative, log-ish): full sun 1.0, golden 0.6, twilight -> moon only
    sun_i = _ramp(elev, [(-6, 0.0), (-2, 0.03), (0, 0.15), (6, 0.55), (20, 0.85), (45, 1.0)])
    moon_i = 0.06 * moon_illum * _ramp(moon_elev, [(-2, 0.0), (10, 1.0)]) if elev < 0 else 0.0
    key_i = max(sun_i, moon_i)
    # sky / ambient: deep blue at blue hour, near-black at night, pale blue-white at noon
    # sky light is not black-body: Rayleigh scattering plus ozone (Chappuis) absorption make twilight a deep saturated blue
    sky_pts = [(-30, np.array([0.30, 0.36, 0.60])), (-12, np.array([0.28, 0.36, 0.75])), (-6, np.array([0.30, 0.42, 0.95])),
               (-2, np.array([0.40, 0.50, 0.95])), (2, np.array([0.62, 0.66, 0.90])), (10, np.array([0.70, 0.80, 1.00])),
               (45, np.array([0.74, 0.84, 1.00]))]
    ambient = _ramp(elev, sky_pts).astype(np.float32)
    ambient = ambient / ambient.max()
    amb_i = _ramp(elev, [(-18, 0.02), (-12, 0.04), (-6, 0.10), (-2, 0.22), (2, 0.35), (10, 0.55), (45, 0.75)])
    horizon_glow = kelvin_to_rgb(_ramp(elev, [(-10, 4000), (-4, 2600), (0, 2200), (6, 3000), (15, 6500)]))
    glow_i = _ramp(elev, [(-14, 0.0), (-6, 0.35), (0, 0.9), (6, 0.5), (15, 0.0)])
    stars = _ramp(elev, [(-18, 1.0), (-12, 0.7), (-8, 0.25), (-5, 0.0)])
    p = phase(elev)
    life = []
    if elev < -12:
        life += ["crickets", "night_insects"] + (["fireflies"] if season == "summer" else [])
    if -12 <= elev < 6 and rising:
        life += ["dawn_birdsong", "morning_mist_over_water"] + (["dew_sparkle"] if season in ("autumn", "winter", "spring") else [])
    if -6 <= elev < 4 and not rising:
        life += ["evening_birds", "windows_light_up"]
    if elev >= 45 and season == "summer":
        life += ["heat_haze", "cicadas"]
    if 2 <= elev < 20:
        life += ["dust_in_sunbeams", "long_shadows"]
    return {
        "phase": p,
        "key_rgb": (key * key_i).tolist(), "key_kelvin": sun_k if elev > -2 else 7500,
        "ambient_rgb": (ambient * amb_i).tolist(),
        "horizon_glow_rgb": (horizon_glow * glow_i).tolist(),
        "star_visibility": stars,
        "artificial_lights_on": elev < 3,
        "shadow_length_factor": 1 / max(math.tan(math.radians(max(elev, 1))), 0.05) if elev > 0 else None,
        "life": life,
    }


if __name__ == "__main__":
    for e in (-40, -15, -9, -4, 0, 4, 12, 30, 70):
        L = light_at(e)
        print(f"{e:4d}deg {L['phase']:22s} key={np.round(L['key_rgb'], 2)} amb={np.round(L['ambient_rgb'], 3)} "
              f"stars={L['star_visibility']:.2f} life={L['life']}")
