"""Paths and choices shared by every script."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW, DATA = ROOT / "data" / "raw", ROOT / "data"
RESULTS, FIGURES = ROOT / "results", ROOT / "figures"
for folder in (RAW, RESULTS, FIGURES):
    folder.mkdir(parents=True, exist_ok=True)

UTM = "EPSG:32646"                                   # metres, zone 46N
WEST, SOUTH, EAST, NORTH = 224000, 2616000, 250000, 2646000
PIXEL = 8                                            # metres, for maps of buildings and water
CELL = 80                                            # metres, for the model
YEARS = range(2016, 2024)                            # years with yearly building maps

WET, PERMANENT = 5, 75                               # % of clear satellite views with water
FLOOD_MAPS = {                                       # four ways to say "this land floods"
    "landsat_5": "Wet in 5% or more of Landsat views",
    "landsat_1": "Wet in 1% or more of Landsat views",
    "google": "Google flood history, high class",
    "modis": "Under water in the 2004 or 2007 flood",
}
MAIN = "landsat_5"

CENSUS_2022 = {"Dhaka North": 5_979_537, "Dhaka South": 4_299_345}   # Bangladesh Bureau of Statistics
SEED = 1
