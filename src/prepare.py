"""Turn the raw maps into one set of 8 m rasters (data/raw/layers.npz) and one table of 80 m cells (data/cells.csv)."""
import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject
from scipy.ndimage import distance_transform_edt, gaussian_filter, percentile_filter, uniform_filter
from skimage.morphology import reconstruction

from config import CELL, DATA, EAST, NORTH, PERMANENT, PIXEL, RAW, SOUTH, UTM, WEST, WET, YEARS

GRID = from_origin(WEST, NORTH, PIXEL, PIXEL)
SHAPE = ((NORTH - SOUTH) // PIXEL, (EAST - WEST) // PIXEL)
SIDE = CELL // PIXEL


def warp(source, band=1, how=Resampling.nearest):
    out = np.full(SHAPE, np.nan, "float32")
    with rasterio.open(source) as r:
        reproject(rasterio.band(r, band), out, dst_transform=GRID, dst_crs=UTM, dst_nodata=np.nan, resampling=how)
    return out


def burn(shapes, **kw):
    return rasterize(shapes, SHAPE, transform=GRID, **kw)


def cells(a):
    """Average of each 80 m cell."""
    h, w = SHAPE[0] // SIDE, SHAPE[1] // SIDE
    return np.nanmean(a.reshape(h, SIDE, w, SIDE), axis=(1, 3))


def water_maps():
    views = np.nan_to_num(warp(RAW / "jrc_occurrence.tif"))
    views[views > 100] = 0
    google = gpd.read_file(RAW / "inundation.geojson").to_crs(UTM).set_index("name")
    flood = np.zeros(SHAPE, bool)
    for year, name in {2004: "DFO_2507_From_20040620_to_20041007", 2007: "DFO_3136_From_20070721_to_20071015"}.items():
        flood |= np.nan_to_num(warp(f"/vsizip/{RAW}/gfd{year}.zip/{name}.tif")) > 0
    permanent = views >= PERMANENT
    return {"permanent": permanent, "landsat_5": (views >= WET) & ~permanent, "landsat_1": (views >= 1) & ~permanent,
            "google": (burn([google.geometry["High_risk"]]) > 0) & ~permanent, "modis": flood & ~permanent}


def terrain(built, permanent):
    """Ground height from a surface model that includes roofs: take low values nearby, mostly streets and yards."""
    surface = warp(RAW / "glo30.tif", how=Resampling.bilinear)
    small = cells(surface)
    ground = gaussian_filter(percentile_filter(small, 20, size=3), 1)
    fill = ground.copy()
    fill[1:-1, 1:-1] = ground.max()
    hollow = reconstruction(fill, ground, method="erosion") - ground
    size = 2 * (1000 // CELL) + 1
    relative = ground - uniform_filter(ground, size)
    return {"surface": small, "ground": ground, "relative": relative, "hollow": hollow}


def main():
    areas = gpd.read_file(DATA / "thanas.geojson").to_crs(UTM)
    thana = burn(zip(areas.geometry, areas.area_id), dtype="int16")
    water = water_maps()
    built, height = {}, None
    for year in YEARS:
        with rasterio.open(RAW / "buildings" / f"b{year}.tif") as r:
            built[year] = np.nan_to_num(r.read(3)).clip(0, 1)
            if year == 2023:
                height = np.nan_to_num(r.read(2)).clip(0)
    np.savez_compressed(RAW / "layers.npz", thana=thana, height=height.astype("float32"), **water,
                        **{f"built{y}": b.astype("float32") for y, b in built.items()})

    lines = gpd.read_file(RAW / "waterways.gpkg").to_crs(UTM)
    river = lines[(lines.waterway == "river") | (lines.water == "river")]
    canal = lines[lines.waterway.isin(["canal", "drain", "stream"]) | (lines.water == "canal")]
    far = {k: cells(distance_transform_edt(burn(v.geometry, all_touched=True) == 0) * PIXEL)
           for k, v in {"river_m": river, "canal_m": canal}.items()}

    t = {"thana": thana[SIDE // 2::SIDE, SIDE // 2::SIDE], **terrain(built, water["permanent"]), **far}
    t |= {k: cells(v.astype("float32")) for k, v in water.items()}
    t |= {f"built{y}": cells(b) for y, b in built.items()}
    h, w = t["thana"].shape
    row, col = np.mgrid[:h, :w]
    d = pd.DataFrame({k: np.asarray(v).ravel() for k, v in t.items()})
    d.insert(0, "y", (NORTH - (row + 0.5) * CELL).ravel())
    d.insert(0, "x", (WEST + (col + 0.5) * CELL).ravel())
    d = d[d.thana > 0].round(4)
    d.to_csv(DATA / "cells.csv", index=False)
    print(len(d), "cells"), print(d.describe().T.to_string())


if __name__ == "__main__":
    main()
