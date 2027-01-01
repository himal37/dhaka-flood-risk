"""Questions 1 and 2: building on flood land from 2016 to 2023, and how many people live on it."""
import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.ndimage import binary_erosion
from scipy.spatial import cKDTree

from config import CENSUS_2022, DATA, FLOOD_MAPS, MAIN, NORTH, PIXEL, RAW, RESULTS, UTM, WEST, YEARS

KM2 = PIXEL**2 / 1e6
GRID = from_origin(WEST, NORTH, PIXEL, PIXEL)


def growth(L, areas):
    city, years = L["thana"] > 0, list(YEARS)
    size = lambda y, where, cut=None: float((L[f"built{y}"] if cut is None else L[f"built{y}"] > cut)[where].sum() * KM2)
    yearly = pd.DataFrame([{"year": y, "all": size(y, city), **{m: size(y, city & L[m]) for m in FLOOD_MAPS}} for y in years])
    yearly.round(3).to_csv(RESULTS / "building_by_year.csv", index=False)

    rows = []
    def add(name, land, cut=None):
        ends = lambda where, pair: np.mean([size(y, where, cut) for y in pair])
        a, b = ends(city & land, (2016, 2017)), ends(city & land, (2022, 2023))
        c, d = ends(city & ~land, (2016, 2017)), ends(city & ~land, (2022, 2023))
        rows.append({"flood_land": name, "share_of_city": land[city].mean(), "built_start_km2": a, "built_end_km2": b,
                     "growth_on_flood_land": b / a - 1, "growth_elsewhere": d / c - 1, "share_of_new_building": (b - a) / (b - a + d - c)})
    for m in FLOOD_MAPS:
        add(m, L[m])
    add("three or four maps agree", sum(L[m].astype(int) for m in FLOOD_MAPS) >= 3)
    add(f"{MAIN}, at least 40 m from the edge", binary_erosion(L[MAIN], iterations=5))
    add(f"{MAIN}, buildings counted only when more than half sure", L[MAIN], cut=0.5)
    pd.DataFrame(rows).round(4).to_csv(RESULTS / "building_on_flood_land.csv", index=False)

    # Is flood land built on as readily as other land that is still open?
    first, last = ((L[f"built{a}"] + L[f"built{b}"]) / 2 for a, b in ((2016, 2017), (2022, 2023)))
    free, still_open = 1 - first, city & (first < 0.1)
    pace = {m: {"share_of_unbuilt_land": free[city & L[m]].sum() / free[city].sum(), "open_flood_land_built": (last - first)[still_open & L[m]].mean(),
                "open_other_land_built": (last - first)[still_open & ~L[m]].mean()} for m in FLOOD_MAPS}
    pd.DataFrame(pace).T.rename_axis("flood_land").astype(float).round(4).to_csv(RESULTS / "pace_on_open_land.csv")

    t = []
    for a in areas.itertuples():
        here = L["thana"] == a.area_id
        wet = here & L[MAIN]
        t.append({"area_id": a.area_id, "thana": a.area, "city": a.city, "km2": here.sum() * KM2, "flood_share": wet.sum() / here.sum(),
                  "built_flood_start_km2": first[wet].sum() * KM2, "built_flood_end_km2": last[wet].sum() * KM2,
                  "new_km2": (last - first)[here].sum() * KM2, "new_flood_km2": (last - first)[wet].sum() * KM2})
    return yearly, pd.DataFrame(rows), pd.DataFrame(t)


def spread(zone, people, weight):
    """Share each zone's people between its pixels by building volume. Zones with no building share by area."""
    n = len(people)
    ok = zone >= 0
    total = np.bincount(zone[ok], weight[ok], n)
    count = np.bincount(zone[ok], minlength=n)
    w = np.where(total[zone] > 0, weight / np.where(total[zone] > 0, total[zone], 1), 1 / np.maximum(count[zone], 1))
    return np.where(ok, people[zone] * w, 0)


def population(L, areas):
    """Three maps of people, each scaled to the 2022 census total of each city corporation."""
    thana, volume = L["thana"], L["built2023"] * L["height"]
    city = pd.Series(areas.city.values, areas.area_id).reindex(range(areas.area_id.max() + 1)).to_numpy(object)
    out = {}
    people = np.zeros(areas.area_id.max() + 1)
    people[areas.area_id] = areas.people
    out["buildings"] = spread(np.where(thana > 0, thana, -1).astype(int), people, volume)

    k = gpd.read_file(RAW / "kontur.gpkg", bbox=tuple(areas.to_crs(3857).total_bounds)).to_crs(UTM)
    zone = rasterize(zip(k.geometry, range(len(k))), thana.shape, transform=GRID, fill=-1, dtype="int32")
    out["kontur"] = spread(zone, k.population.values.astype(float), volume)

    w, s, e, n = areas.to_crs(4326).total_bounds
    with rasterio.open(next(RAW.glob("bgd_general_2020*.tif"))) as r:
        win = r.window(w, s, e, n).round()
        a, at = np.nan_to_num(r.read(1, window=win)), r.window_transform(win)
    row, col = np.nonzero(a > 0)
    lon, lat = rasterio.transform.xy(at, row, col)
    pt = gpd.GeoSeries(gpd.points_from_xy(lon, lat), crs=4326).to_crs(UTM)
    r_, c_ = np.nonzero(thana > 0)
    d, i = cKDTree(np.c_[pt.x, pt.y]).query(np.c_[WEST + (c_ + .5) * PIXEL, NORTH - (r_ + .5) * PIXEL], distance_upper_bound=22)
    zone = np.full(thana.shape, -1)
    zone[r_, c_] = np.where(np.isfinite(d), i, -1)
    out["meta"] = spread(zone, a[row, col].astype(float), volume)

    which = np.where(thana > 0, city[thana], None)
    for m in out.values():
        for c, total in CENSUS_2022.items():
            here = which == c
            m[here] *= total / m[here].sum()
        m[thana == 0] = 0
    return out


def main():
    areas = gpd.read_file(DATA / "thanas.geojson").to_crs(UTM)
    L = dict(np.load(RAW / "layers.npz"))
    yearly, rows, t = growth(L, areas)
    P = population(L, areas)
    exposed = pd.DataFrame([{"people_map": p, "flood_land": m, "people": a[L[m]].sum(), "share": a[L[m]].sum() / a.sum()}
                            for p, a in P.items() for m in FLOOD_MAPS])
    exposed.round(4).to_csv(RESULTS / "people_on_flood_land.csv", index=False)

    n = areas.area_id.max() + 1
    lab = L["thana"].ravel()
    by = lambda a: np.bincount(lab, a.ravel(), n)[t.area_id]
    runs = np.array([[by(a * L[m]) / by(a) for m in FLOOD_MAPS] for a in P.values()]).reshape(-1, len(t))
    heads = np.array([by(a * L[m]) for a in P.values() for m in FLOOD_MAPS])
    rank = (-heads).argsort(1).argsort(1) < 10
    t["people"] = np.mean([by(a) for a in P.values()], axis=0)
    t["exposed_middle"], t["exposed_low"], t["exposed_high"] = np.median(heads, 0), heads.min(0), heads.max(0)
    t["share_middle"], t["share_low"], t["share_high"] = np.median(runs, 0), runs.min(0), runs.max(0)
    t["top10_runs"] = rank.sum(0)
    t.round(4).to_csv(RESULTS / "thanas.csv", index=False)
    cells = np.mean(list(P.values()), axis=0)
    s = 10
    h, w = cells.shape
    small = cells.reshape(h // s, s, w // s, s).sum((1, 3))
    c = pd.read_csv(DATA / "cells.csv")
    c["people"] = small[((NORTH - c.y) // 80).astype(int), ((c.x - WEST) // 80).astype(int)].round(2)
    c.to_csv(DATA / "cells.csv", index=False)

    pd.set_option("display.width", 220, "display.max_columns", 30)
    print(yearly.round(2).to_string(), rows.round(3).to_string(), exposed.round(3).to_string(), sep="\n\n")
    print(t.sort_values("exposed_middle", ascending=False).round(2).to_string())


if __name__ == "__main__":
    main()
