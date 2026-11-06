"""Sandhills film: everything the narration counts is computed here from public data, and written to facts.json.
2020 Census blocks (Nebraska PL 94-171), EPA Level III ecoregion 44, USGS High Plains aquifer outline."""
import json
import shutil
import zipfile
from pathlib import Path

import numpy as np
import shapefile
from pyproj import Transformer
from shapely import contains_xy, transform as shp_transform
from shapely.geometry import shape
from shapely.ops import unary_union

RAW = Path("C:/projects/idea/story-factory/data/maps/raw/ne")
OUT = Path("C:/projects/idea/story-factory/data/maps/sandhills")
OUT.mkdir(parents=True, exist_ok=True)
SQMI = 2.58998811  # km2
ALBERS = "+proj=aea +lat_1=29.5 +lat_2=45.5 +lat_0=37.5 +lon_0=-96 +datum=NAD83"
to_albers = Transformer.from_crs(4326, ALBERS, always_xy=True)
eco_to_ll = None


def unzip(name):
    d = RAW / name.replace(".zip", "")
    if not d.exists():
        with zipfile.ZipFile(RAW / name) as z:
            z.extractall(d)
    return d


def read(path):
    sf = shapefile.Reader(str(path))
    fields = [f[0] for f in sf.fields[1:]]
    for sr in sf.iterShapeRecords():
        yield dict(zip(fields, sr.record)), shape(sr.shape.__geo_interface__)


# ---------------------------------------------------------------- the region
eco = unzip("eco_l3.zip")
prj = (eco / "us_eco_l3.prj").read_text()
to_ll = Transformer.from_crs(prj, 4326, always_xy=True)
parts = [g for r, g in read(eco / "us_eco_l3.shp") if str(r["US_L3CODE"]) == "44"]
print("ecoregion parts", len(parts))


def ll_of(a):
    x, y = to_ll.transform(a[:, 0], a[:, 1])
    return np.column_stack([x, y])


hills = shp_transform(unary_union(parts).buffer(0), ll_of)


def alb(a):
    x, y = to_albers.transform(a[:, 0], a[:, 1])
    return np.column_stack([x, y])


area_mi = shp_transform(hills, alb).area / 1e6 / SQMI
print("EPA ecoregion 44 area sq mi", round(area_mi))
(OUT / "hills.geojson").write_text(json.dumps(hills.__geo_interface__))

# ---------------------------------------------------------------- the people: every census block in Nebraska
z = zipfile.ZipFile(RAW / "ne2020pl.zip")
pop = {}
for line in z.read("ne000012020.pl").decode("latin1").splitlines():
    p = line.split("|")
    pop[p[4]] = int(p[5])
geo = z.read("negeo2020.pl").decode("latin1").splitlines()
lat, lon, n, places = [], [], [], {}
county = {}
for line in geo:
    p = line.split("|")
    if p[2] == "750":
        lat.append(float(p[92]))
        lon.append(float(p[93]))
        n.append(pop[p[7]])
    elif p[2] == "050":
        county[p[86]] = pop[p[7]]
    elif p[2] == "160":
        places[p[86]] = pop[p[7]]
lat, lon, n = np.array(lat), np.array(lon), np.array(n)
inside = contains_xy(hills, lon, lat)
ne_total, hill_pop = int(n.sum()), int(n[inside].sum())
print("blocks", len(n), "Nebraska", ne_total, "in Sandhills", hill_pop, "share", round(hill_pop / ne_total * 100, 2))
print("density per sq mi (whole region area, Nebraska people)", round(hill_pop / area_mi, 2))
np.savez_compressed(OUT / "blocks.npz", lat=lat[n > 0], lon=lon[n > 0], n=n[n > 0])

# Nebraska's area and how much of it the region covers
st = unzip("cb_state.zip")
states = {r["STUSPS"]: g for r, g in read(st / "cb_2020_us_state_500k.shp")}
ne = states["NE"]
ne_mi = shp_transform(ne, alb).area / 1e6 / SQMI
ne_hills = hills.intersection(ne)
ne_hills_mi = shp_transform(ne_hills, alb).area / 1e6 / SQMI
print("Nebraska sq mi", round(ne_mi), "hills inside Nebraska", round(ne_hills_mi), "share", round(ne_hills_mi / ne_mi * 100, 1))
print("hills-in-Nebraska density", round(hill_pop / ne_hills_mi, 2))
vt_nh = (shp_transform(states["VT"], alb).area + shp_transform(states["NH"], alb).area) / 1e6 / SQMI
print("VT+NH sq mi", round(vt_nh), "CT", round(shp_transform(states["CT"], alb).area / 1e6 / SQMI),
      "MA", round(shp_transform(states["MA"], alb).area / 1e6 / SQMI),
      "WV", round(shp_transform(states["WV"], alb).area / 1e6 / SQMI))

c = unzip("cb_county.zip")
cy = {r["NAME"]: (g, r) for r, g in read(c / "cb_2020_us_county_500k.shp") if r["STUSPS"] == "NE"}
rows = []
for name, (g, r) in cy.items():
    mi = shp_transform(g, alb).area / 1e6 / SQMI
    share = g.intersection(hills).area / g.area
    rows.append((name, round(mi), county.get(name), round(county.get(name, 0) / mi, 2), round(share * 100)))
rows.sort(key=lambda r: -r[4])
print("counties mostly in the region:")
for r in rows[:22]:
    print(" ", r)
core = [r for r in rows if r[4] >= 90]
print("counties >=90% inside:", len(core), "people", sum(r[2] for r in core), "sq mi", sum(r[1] for r in core))
print("places:", {k: places[k] for k in places if any(k.startswith(s) for s in ("Arthur", "Valentine", "Thedford", "Mullen", "Hyannis", "Whitman", "Tryon", "Dunning", "Halsey", "Ainsworth", "Alliance", "Stapleton"))})

aq = unzip("aquifer.zip")
for r, g in read(aq / "hp_bound2010.shp"):
    print("aquifer record", {k: r[k] for k in list(r)[:4]})
    break
print("aquifer prj:", (aq / "hp_bound2010.prj").read_text()[:80] if (aq / "hp_bound2010.prj").exists() else "none")
facts = dict(area_mi=area_mi, ne_hills_mi=ne_hills_mi, hill_pop=hill_pop, ne_total=ne_total, ne_mi=ne_mi, vt_nh=vt_nh)
(OUT / "facts.json").write_text(json.dumps(facts, indent=1))
