"""Public source data for this film, downloaded once into data/shared/geo/."""
import os
import zipfile
from pathlib import Path

import requests

RAW = Path(os.environ["STUDIO_RAW"])
NE = RAW / "ne"
NE.mkdir(parents=True, exist_ok=True)
NE_GEO = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson"
FILES = {
    NE / "cb_county.zip": "https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_county_500k.zip",
    NE / "cb_state.zip": "https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_state_500k.zip",
    NE / "co_est.csv": "https://www2.census.gov/programs-surveys/popest/datasets/2020-2023/counties/totals/co-est2023-alldata.csv",
    NE / "ne2020pl.zip": "https://www2.census.gov/programs-surveys/decennial/2020/data/01-Redistricting_File--PL_94-171/Nebraska/ne2020.pl.zip",
    NE / "eco_l3.zip": "https://dmap-prod-oms-edc.s3.us-east-1.amazonaws.com/ORD/Ecoregions/us/us_eco_l3.zip",
    NE / "aquifer.zip": "https://water.usgs.gov/GIS/dsdl/ds543.zip",
    RAW / "NE2_50M_SR.zip": "https://naturalearth.s3.amazonaws.com/50m_raster/NE2_50M_SR.zip",
    RAW / "ne_50m_admin_0_countries.geojson": f"{NE_GEO}/ne_50m_admin_0_countries.geojson",
}
for dest, url in FILES.items():
    if dest.exists():
        continue
    print("downloading", dest.name, flush=True)
    with requests.get(url, stream=True, timeout=600) as r:
        r.raise_for_status()
        with dest.open("wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
if not (RAW / "NE2_50M_SR").exists():
    zipfile.ZipFile(RAW / "NE2_50M_SR.zip").extractall(RAW)
