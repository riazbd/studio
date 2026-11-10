"""The world's countries from Natural Earth: which of them are named on a map."""
from studio.providers import earth


def _feature(admin, sovereign, kind):
    return {"type": "Feature", "properties": {"ADMIN": admin, "NAME": admin, "SOVEREIGNT": sovereign, "TYPE": kind, "ADM0_A3": admin[:3].upper(),
                                              "LABEL_X": 0, "LABEL_Y": 0, "LABELRANK": 4},
            "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]}}


def test_a_dependency_is_not_named_as_a_country(monkeypatch):
    """The tenth pilot named the Isle of Man over Northern Ireland: Natural Earth types it "Country", like Denmark."""
    monkeypatch.setattr(earth, "_load", lambda: {"features": [_feature("Isle of Man", "United Kingdom", "Country"), _feature("Denmark", "Denmark", "Country"),
                                                              _feature("Ireland", "Ireland", "Sovereign country")]})
    earth.countries.cache_clear()
    try:
        assert {c["name"]: c["sovereign"] for c in earth.countries()} == {"Isle of Man": False, "Denmark": True, "Ireland": True}
    finally:
        earth.countries.cache_clear()


def test_a_point_is_found_in_its_country(monkeypatch):
    """The sovereign rule's comment once swallowed the rest of its line, and with it every country's outline."""
    monkeypatch.setattr(earth, "_load", lambda: {"features": [_feature("Denmark", "Denmark", "Country")]})
    earth.countries.cache_clear()
    try:
        assert earth.country_at(0.5, 0.25)["name"] == "Denmark" and earth.country_at(5, 5) is None
    finally:
        earth.countries.cache_clear()
