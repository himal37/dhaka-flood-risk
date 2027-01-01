# Flood risk and new building in Dhaka

Is Dhaka still building on land that floods, how many people live there, and does the flood map explain the streets that go under water after heavy rain? This project uses satellite water records, yearly building maps from 2016 to 2023, three maps of population, and 84 waterlogged places named in news reports and city lists.

Personal practice project using methods I learned in my MS courses at East West University: Regression Analysis, Machine Learning and spatial analysis.

## Main findings

1. **Building on flood land more than doubled in six years.** It went from 2.1 to 4.5 km², while building elsewhere grew by 9%.
2. **Flooding does not seem to stop building.** Flood land is 33% of the land without buildings, and it took 33% of the new building. Land that was fully open filled up somewhat more slowly if it floods (3.0% against 4.9%).
3. **Four thanas took 70% of it:** Badda, Turag, Hazaribagh and Mohammadpur.
4. **Between 0.6 and 2.8 million people live on flood land,** 6% to 27% of the city. The range is wide because flood maps disagree. Badda has the most in the middle estimate, about 330,000.
5. **Ground height does most of the work in finding flood land.** A rule with no model ("lower ground floods") scores 0.86. The best model scores 0.88.
6. **The flood map does not explain waterlogged streets.** None of the 84 places is in the highest fifth of the flood score. River flooding and rain waterlogging need separate maps and separate plans.

![Flood land and new building](figures/flood_map.png)
![Growth on flood land](figures/growth.png)
![People on flood land](figures/people.png)
![Model tests](figures/tests.png)
![Two kinds of flood](figures/two_floods.png)

## Results

**Building on flood land, with four flood maps (average of 2016 and 2017 to average of 2022 and 2023)**

| Flood land is | Share of city | Built-up area, km² | Growth | Growth elsewhere | Share of new building |
|---|---|---|---|---|---|
| Wet in 5% or more of Landsat views (main) | 28% | 2.1 to 4.5 | 115% | 9% | 33% |
| Wet in 1% or more of Landsat views | 32% | 3.0 to 6.0 | 103% | 8% | 42% |
| Google flood history, high class | 41% | 9.7 to 13.6 | 40% | 7% | 53% |
| Under water in the 2004 or 2007 flood | 36% | 9.7 to 12.3 | 27% | 10% | 36% |

**Finding flood land on open ground (AUC: 0.5 is guessing, 1 is perfect)**

| Model | Random places hidden | Whole 3 km areas hidden (95% range) | 2004 and 2007 floods, areas hidden |
|---|---|---|---|
| Lower ground, no model | 0.86 | 0.86 (0.80 to 0.89) | 0.83 |
| Logistic regression | 0.87 | 0.86 (0.80 to 0.90) | 0.85 |
| Linear discriminant analysis | 0.86 | 0.85 (0.80 to 0.89) | 0.85 |
| Random forest | 0.93 | 0.88 (0.84 to 0.91) | 0.86 |
| Boosted trees | 0.92 | 0.88 (0.84 to 0.91) | 0.86 |

A random forest that knows only the map position, and nothing about the land, scores 0.94 when random places are hidden and 0.84 when whole areas are hidden. This is why random tests make flood models look better than they are.

**Finding the 84 waterlogged places**

| Compared with | Flood score from the model | More built up |
|---|---|---|
| Any other land | 0.13 | 0.80 |
| Places where people live | 0.22 | 0.61 |
| Places where people live, at the same distance from the centre | 0.36 | 0.61 |

Below 0.5 means it points the wrong way.

All thanas are in [thanas.csv](results/thanas.csv).

## Data

| What | Source | Licence |
|---|---|---|
| Water seen by Landsat, 30 m, 1984 to 2021 | [JRC Global Surface Water](https://global-surface-water.appspot.com/) | Free with credit: EC JRC/Google |
| How often land was wet, 128 m, 1999 to 2020 | [Google flood history](https://storage.googleapis.com/flood-forecasting/inundation_history/README.txt) | CC BY 4.0 |
| Floods of 2004 and 2007, 250 m | [Global Flood Database](https://doi.org/10.1038/s41586-021-03695-w) | CC BY-NC 4.0 |
| Buildings each year, 2016 to 2023 | [Google Open Buildings 2.5D Temporal](https://sites.research.google/gr/open-buildings/temporal) | CC BY 4.0 |
| Surface height, 30 m | [Copernicus GLO-30](https://registry.opendata.aws/copernicus-dem/) | Free with credit: Copernicus |
| Rivers, canals and place names | [OpenStreetMap through HDX](https://data.humdata.org/dataset/hotosm_bgd_waterways) | ODbL |
| Population | [Kontur](https://data.humdata.org/dataset/kontur-population-bangladesh), [Meta](https://data.humdata.org/dataset/bangladesh-high-resolution-population-density-maps-demographic-estimates), and [thana estimates](https://data.humdata.org/dataset/cod-ps-bgd) | CC BY, CC BY, CC BY-IGO |
| City totals | 2022 census, Bangladesh Bureau of Statistics | |
| Waterlogged places | News reports and city lists, 2017 to 2026. Every row in [waterlogging_reports.csv](data/waterlogging_reports.csv) has its link | |

## Methods

| Step | Method |
|---|---|
| Flood land | Under water in 5% or more of clear Landsat views, without permanent water (75% or more). Every result repeated with three other maps |
| Building change | Two-year averages at each end, because single years wobble |
| People | Three population maps, each scaled to the 2022 census and placed by building volume, times four flood maps: 12 estimates |
| Ground height | Low values near each cell, to take out most roofs |
| Flood model | 80 m cells. Only open cells are used, because a satellite cannot see water between buildings |
| Model tests | 10-fold, hiding random cells and then whole 3 km squares. Ranges from drawing whole squares again and again |
| Waterlogged places | Located with OpenStreetMap names and kept only if the matches are close together. They were never shown to the model |

## Limits

- **Flood land is a record of the past.** Some of it has since been filled with sand and may no longer flood. Filling can also push water onto neighbours, which this project does not measure.
- **Satellites miss floods in dense areas and under monsoon cloud.** "No flood on record" does not mean dry.
- **Building maps are estimates.** The building figure is the map's confidence added up, not a survey. It falls in 2022, which is likely an error in the map.
- **The height data includes roofs.** The correction is rough, so dense areas may look higher than they are. This could hide some low streets and makes the waterlogging test less fair to height.
- **Drains, pumps, canals in use and embankments are missing,** because no open map of them was found. They probably matter most for waterlogging.
- **News favours busy central roads.** Poor outer areas are under-reported, so the list is not complete. Place names came from summaries of the articles, and only two articles were checked directly.
- **Slum residents are likely undercounted** by all three population maps.
- This is a study of relative risk. It cannot give flood depth or the risk to a single plot.

## Notebooks

| Notebook | Question |
|---|---|
| [1. Building and people](notebooks/01_building_and_people.ipynb) | Who is moving onto flood land? |
| [2. Flood model](notebooks/02_flood_model.ipynb) | Can land features show which places flood? |
| [3. Waterlogging](notebooks/03_waterlogging.ipynb) | Does the flood map explain waterlogged streets? |

The statistical methods follow *An Introduction to Statistical Learning with Python* (James and others, 2023).

## Related work

- [Rentschler and others, 2023](https://link.springer.com/article/10.1038/s41586-023-06468-9) measured building in flood zones across the world.
- [Flood scenarios and road access to hospitals in Dhaka](https://zenodo.org/records/24842417), under review, covers access during floods, so this project leaves it out.

## Run it

The small tables are included, so the model, the waterlogging test and most figures run without the raw maps.

```bash
pip install -r requirements.txt
python src/model.py
python src/waterlogging.py
python src/figures.py
```

To rebuild everything, run `src/download.py` (about 700 MB), `src/places.py`, `src/prepare.py` and `src/analysis.py` first.
