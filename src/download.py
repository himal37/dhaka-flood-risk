"""Download the raw maps into data/raw (about 700 MB). None of them needs an account."""
import gzip
import os
import shutil
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import rasterio
import shapely
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.windows import from_bounds

from config import EAST, NORTH, PIXEL, RAW, SOUTH, UTM, WEST, YEARS

os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif", GDAL_HTTP_MAX_RETRY="4")
GOOGLE = "https://storage.googleapis.com"
OSM = "https://production-raw-data-api.s3.amazonaws.com/ISO3/BGD/_layers/osm"
FILES = {
    "glo30.tif": "https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N23_00_E090_00_DEM/Copernicus_DSM_COG_10_N23_00_E090_00_DEM.tif",
    "jrc_occurrence.tif": f"{GOOGLE}/global-surface-water/downloads2021/occurrence/occurrence_90E_30Nv1_4_2021.tif",
    "inundation.geojson": f"{GOOGLE}/flood-forecasting/inundation_history/data/inundation_history_22.601_90.000_25.663_92.460.geojson",
    "gfd2004.zip": f"{GOOGLE}/gfd_v1_4/DFO_2507_From_20040620_to_20041007.zip",
    "gfd2007.zip": f"{GOOGLE}/gfd_v1_4/DFO_3136_From_20070721_to_20071015.zip",
    "kontur.gpkg.gz": "https://geodata-eu-central-1-kontur-public.s3.amazonaws.com/kontur_datasets/kontur_population_BD_20261201.gpkg.gz",
    "meta.zip": "https://data.humdata.org/dataset/8c5e9740-68aa-446e-9e28-9803d5c0b39c/resource/a87a3d80-5563-4e1f-a1b2-5215d216ec1e/download/bgd_general_2020_geotiff.zip",
    **{f"{k}.parquet": f"{OSM}/{k}.parquet" for k in ("waterways", "roads", "points_of_interest", "populated_places")},
}
TILES = ["RVWusgMM8gU", "XYLMruB9JYI", "_9JUMkoNgHw", "d3nzcxhh_oY", "eiN-lJpq7c8", "i7suvMO9dwg", "mouXpD8BZgc", "r2mkka8thzM", "vg9e2Tfi9oQ"]


def fetch(item):
    name, url = item
    if (RAW / name).exists():
        return f"already here: {name}"
    part = RAW / f"{name}.part"
    with urllib.request.urlopen(url, timeout=120) as r, open(part, "wb") as f:
        shutil.copyfileobj(r, f)
    part.rename(RAW / name)
    return f"downloaded: {name}"


def building_tile(job):
    """One tile of one year, read from its small overview so only a few MB are downloaded."""
    year, tile = job
    with rasterio.open(f"/vsicurl/{GOOGLE}/open-buildings-temporal-data/v1/geotiffs/3755c_{year}_06_30/tile_{tile}.tif") as r:
        b = r.bounds
        w, s = max(WEST, np.ceil(b.left / PIXEL) * PIXEL), max(SOUTH, np.ceil(b.bottom / PIXEL) * PIXEL)
        e, n = min(EAST, np.floor(b.right / PIXEL) * PIXEL), min(NORTH, np.floor(b.top / PIXEL) * PIXEL)
        if w >= e or s >= n:
            return None
        a = r.read(window=from_bounds(w, s, e, n, r.transform), out_shape=(3, int((n - s) / PIXEL), int((e - w) / PIXEL)), resampling=Resampling.average)
        return year, int((NORTH - n) / PIXEL), int((w - WEST) / PIXEL), np.where(a == r.nodata, np.nan, a)


def buildings():
    folder = RAW / "buildings"
    folder.mkdir(exist_ok=True)
    if all((folder / f"b{y}.tif").exists() for y in YEARS):
        return
    h, w = (NORTH - SOUTH) // PIXEL, (EAST - WEST) // PIXEL
    out = {y: np.full((3, h, w), np.nan, "float32") for y in YEARS}
    with ThreadPoolExecutor(16) as pool:
        for got in pool.map(building_tile, [(y, t) for y in YEARS for t in TILES]):
            if got:
                year, i, j, a = got
                part = out[year][:, i:i + a.shape[1], j:j + a.shape[2]]
                np.copyto(part, a, where=np.isfinite(a) & ~np.isfinite(part))
    for y, a in out.items():
        with rasterio.open(folder / f"b{y}.tif", "w", driver="GTiff", width=w, height=h, count=3, dtype="float32", crs=UTM,
                           transform=from_origin(WEST, NORTH, PIXEL, PIXEL), compress="deflate") as d:
            d.write(a)


def osm_layer(name, columns):
    """OpenStreetMap features around Dhaka from the national file."""
    d = pq.read_table(RAW / f"{name}.parquet", columns=["id", "name", "name_en", "name_latin", *columns, "bbox", "geom"]).to_pandas()
    b = pd.json_normalize(d.bbox)
    d = d[((b.xmin < 90.52) & (b.xmax > 90.32) & (b.ymin < 23.91) & (b.ymax > 23.66)).values]
    return gpd.GeoDataFrame(d.drop(columns=["bbox", "geom"]), geometry=shapely.from_wkb(d.geom), crs=4326)


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        for line in pool.map(fetch, FILES.items()):
            print(line)
    if not (RAW / "kontur.gpkg").exists():
        with gzip.open(RAW / "kontur.gpkg.gz") as a, open(RAW / "kontur.gpkg", "wb") as b:
            shutil.copyfileobj(a, b)
    with zipfile.ZipFile(RAW / "meta.zip") as z:
        z.extractall(RAW, [n for n in z.namelist() if n.endswith(".tif")])
    osm_layer("waterways", ["waterway", "water"]).to_file(RAW / "waterways.gpkg")
    names = pd.concat([osm_layer(k, []) for k in ("populated_places", "points_of_interest", "roads")])
    names.to_file(RAW / "names.gpkg")
    buildings()
