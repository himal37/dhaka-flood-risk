"""Draw the README figures."""
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, ListedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.patheffects import withStroke
from scipy.ndimage import uniform_filter

from config import DATA, EAST, FIGURES, FLOOD_MAPS, MAIN, NORTH, RAW, RESULTS, SOUTH, UTM, WEST

NAVY, RED, GOLD = "#2f4fa8", "#d22f2f", "#b58a00"
NAVY_LIGHT = "#cfd6ec"
NAVIES = LinearSegmentedColormap.from_list("navies", ["#f7f4ec", "#cfd6ec", "#8fa0d2", "#5570b9", "#2f4fa8", "#16265c"])
INK, MUTED, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
WATER, LAND, OTHER = "#a9b6dd", "#f3efe4", "#8d887c"
HALO = [withStroke(linewidth=2.5, foreground="white")]
NOTE = "Water: JRC Global Surface Water (Landsat, 1984 to 2021). Buildings: Google Open Buildings 2.5D Temporal."
PEOPLE = {"buildings": "Thana totals, spread by building volume", "kontur": "Kontur grid", "meta": "Meta grid"}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": AXIS, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.axisbelow": True, "legend.frameon": False, "xtick.major.size": 0, "ytick.major.size": 0,
})


def finish(fig, title, subtitle, name, top=0.86, note=NOTE):
    fig.text(0.02, 0.985, title, fontsize=13, fontweight="bold", va="top")
    fig.text(0.02, 0.985 - 0.32 / fig.get_figheight(), subtitle, color=MUTED, va="top")
    fig.text(0.02, 0.01, note, color=MUTED, fontsize=7.5, va="bottom")
    fig.tight_layout(rect=(0, 0.04, 1, top), h_pad=2.5)
    fig.savefig(FIGURES / name, dpi=160, facecolor="white")
    plt.close(fig)


def base_map(ax, areas, image, colours):
    ax.imshow(image, extent=(WEST, EAST, SOUTH, NORTH), cmap=ListedColormap(colours), vmin=-0.5, vmax=len(colours) - 0.5, interpolation="nearest")
    areas.boundary.plot(ax=ax, color="white", linewidth=0.6)
    w, s, e, n = areas.total_bounds
    ax.set(xlim=(w - 300, e + 300), ylim=(s - 300, n + 300))
    ax.set_axis_off()


def label(ax, areas, names):
    for a in areas[areas["area"].isin(names)].itertuples():
        p = a.geometry.representative_point()
        ax.annotate(a.area, (p.x, p.y), ha="center", fontsize=8, path_effects=HALO)


def flood_map(areas, L):
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 8.3))
    city = L["thana"] > 0
    first, last = (L["built2016"] + L["built2017"]) / 2, (L["built2022"] + L["built2023"]) / 2
    image = np.where(city, 1, 0) + np.where(city & L[MAIN], 1, 0)
    base_map(axes[0], areas, image, ["white", LAND, WATER])
    new = city & (uniform_filter(last - first, 5) > 0.12)          # 40 m average, so single odd pixels do not show
    image2 = np.where(new, np.where(L[MAIN], 4, 3), image)
    base_map(axes[1], areas, image2, ["white", LAND, WATER, OTHER, RED])
    for ax in axes:
        label(ax, areas, ["Badda", "Hazaribagh", "Mohammadpur", "Turag", "Khilgaon", "Demra", "Uttar Khan", "Khilkhet"])
    axes[0].set_title("Land that floods", fontsize=10.5, loc="left", y=0.98)
    axes[1].set_title("New building, 2016-17 to 2022-23", fontsize=10.5, loc="left", y=0.98)
    fig.legend(handles=[Patch(color=WATER, label="Flood land"), Patch(color=RED, label="New building on flood land"), Patch(color=OTHER, label="New building elsewhere")],
               loc="lower center", bbox_to_anchor=(0.5, 0.03), ncol=3)
    finish(fig, "Dhaka is building on land that used to hold water", "Flood land was under water in 5% or more of clear satellite views, without permanent water", "flood_map.png", top=0.91)


def growth():
    y = pd.read_csv(RESULTS / "building_by_year.csv").set_index("year")
    r = pd.read_csv(RESULTS / "building_on_flood_land.csv").set_index("flood_land").loc[list(FLOOD_MAPS)]
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 4.4), width_ratios=(1, 1.25))
    wet, dry = y[MAIN], y["all"] - y[MAIN]
    for s, c, t in ((wet, RED, "Flood land"), (dry, MUTED, "Other land")):
        v = s / s.iloc[0] * 100
        a.plot(v.index, v, color=c, lw=2.2, marker="o", ms=4)
        a.annotate(f"{t}\n{s.iloc[0]:.1f} to {s.iloc[-1]:.1f} km²", (2023, v.iloc[-1]), xytext=(6, 0), textcoords="offset points", color=c, va="center", fontsize=9)
    a.set(xlim=(2015.7, 2025.9), ylim=(80, 270), xticks=[2016, 2018, 2020, 2022])
    a.set_title("Built-up area, 2016 = 100", fontsize=10.5, loc="left")
    pos = np.arange(len(r))[::-1]
    for p, (i, v) in zip(pos, r.iterrows()):
        b.plot([v.growth_elsewhere * 100, v.growth_on_flood_land * 100], [p, p], color=GRID, lw=3, zorder=1)
        b.scatter(v.growth_elsewhere * 100, p, color=MUTED, s=48, zorder=2), b.scatter(v.growth_on_flood_land * 100, p, color=RED, s=48, zorder=2)
        b.annotate(f"+{v.growth_on_flood_land * 100:.0f}%", (v.growth_on_flood_land * 100, p), xytext=(7, 0), textcoords="offset points", va="center", fontsize=9)
        b.annotate(f"+{v.growth_elsewhere * 100:.0f}%", (v.growth_elsewhere * 100, p), xytext=(-7, 0), textcoords="offset points", va="center", ha="right", fontsize=9, color=MUTED)
    b.set_yticks(pos, [FLOOD_MAPS[i].replace(" in the", "\nin the").replace(" of Landsat", "\nof Landsat").replace(", high", ",\nhigh") for i in r.index]), b.set(xlim=(-12, 138), ylim=(-0.6, 3.6))
    b.xaxis.set_major_formatter(lambda v, _: f"{v:.0f}%"), b.grid(axis="y", visible=False)
    b.set_title("Growth from 2016-17 to 2022-23, with four flood maps", fontsize=10.5, loc="left")
    b.legend(handles=[Line2D([], [], marker="o", ls="", color=RED, label="On flood land"), Line2D([], [], marker="o", ls="", color=MUTED, label="Elsewhere")], loc="lower right")
    finish(fig, "Built-up area grows much faster on flood land, whichever flood map is used", "Flood land starts almost empty, so its growth rate is high. It took about a third of all new building", "growth.png", top=0.84,
           note=NOTE + " Flood maps: also Google and Global Flood Database.")


def people():
    e = pd.read_csv(RESULTS / "people_on_flood_land.csv")
    t = pd.read_csv(RESULTS / "thanas.csv").sort_values("exposed_middle").tail(12)
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 5.2), width_ratios=(1, 1.1))
    for i, (k, n) in enumerate(list(FLOOD_MAPS.items())[::-1]):
        g = e[e.flood_land == k]
        a.plot([g.people.min() / 1e6, g.people.max() / 1e6], [i, i], color=GRID, lw=3, zorder=1)
        for m, c in zip(PEOPLE, (NAVY, RED, GOLD)):
            a.scatter(g[g.people_map == m].people / 1e6, i, color=c, s=45, zorder=2, label=PEOPLE[m] if i == 0 else None)
    a.set_yticks(range(4), [n.replace(" in the", "\nin the").replace(" of Landsat", "\nof Landsat").replace(", high", ",\nhigh") for n in list(FLOOD_MAPS.values())[::-1]])
    a.set(xlim=(0, 3), ylim=(-0.5, 4.3), xlabel="Million people"), a.grid(axis="y", visible=False)
    a.legend(loc="upper right", fontsize=8.5, title="Map of people", title_fontsize=8.5, alignment="left")
    a.set_title("Whole city", fontsize=10.5, loc="left")
    y = np.arange(len(t))
    b.hlines(y, t.exposed_low / 1e3, t.exposed_high / 1e3, color=NAVY_LIGHT, lw=6)
    b.scatter(t.exposed_middle / 1e3, y, color=NAVY, s=40, zorder=3)
    b.set_yticks(y, t.thana), b.set(xlabel="Thousand people", xlim=(0, None)), b.grid(axis="y", visible=False)
    b.set_title("Top 12 thanas: middle and range of 12 estimates", fontsize=10.5, loc="left")
    finish(fig, "Between 0.6 and 2.8 million people live on flood land", "The answer depends on the flood map and the map of people, but Badda comes first in the middle estimate", "people.png", top=0.86,
           note="People: 2022 census totals, spread with Kontur, Meta and building volume. Flood maps: JRC, Google and Global Flood Database.")


def tests():
    t = pd.read_csv(RESULTS / "model_tests.csv").iloc[::-1].reset_index(drop=True)
    w = pd.read_csv(RESULTS / "waterlogging_test.csv")
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 4.6), width_ratios=(1, 1))
    for i, r in t.iterrows():
        a.hlines(i, r.low, r.high, color=NAVY_LIGHT, lw=6)
        a.scatter(r.random, i, facecolor="white", edgecolor=RED, s=48, lw=1.8, zorder=3), a.scatter(r.hidden, i, color=NAVY, s=42, zorder=4)
    a.set_yticks(range(len(t)), t.model.str.replace(" (no model)", "\n(no model)")), a.set(xlim=(0.5, 1), ylim=(-0.6, 7.4), xlabel="AUC: 0.5 is guessing, 1 is perfect"), a.grid(axis="y", visible=False)
    a.legend(handles=[Line2D([], [], marker="o", ls="", mfc="white", mec=RED, mew=1.8, label="Random places hidden"), Line2D([], [], marker="o", ls="", color=NAVY, label="Whole 3 km areas hidden,\nwith 95% range")], loc="upper left", fontsize=8.5)
    a.set_title("Finding river and lowland flooding", fontsize=10.5, loc="left")
    g = w[w.compared_with == "where people live, same distance from centre"].iloc[::-1].reset_index(drop=True)
    b.axvline(0.5, color=AXIS, lw=1.2)
    for i, r in g.iterrows():
        c = RED if "model" in r.feature else MUTED
        b.hlines(i, r.low, r.high, color=c, alpha=0.35, lw=5), b.scatter(r.auc, i, color=c, s=42, zorder=3)
    b.set_yticks(range(len(g)), g.feature.str.replace(" from the model", "\nfrom the model")), b.set(xlim=(0.25, 0.75), xlabel="AUC against other lived-in places"), b.grid(axis="y", visible=False)
    b.set_title("Finding 84 waterlogged places", fontsize=10.5, loc="left")
    finish(fig, "The flood model works for lowland flooding but not for waterlogged streets", "Left of 0.5 on the right-hand chart means the feature points the wrong way", "tests.png", top=0.85,
           note="Waterlogged places: news reports and city lists, 2017 to 2026, located with OpenStreetMap names.")


def two_floods(areas):
    c = pd.read_csv(DATA / "scores.csv")
    p = pd.read_csv(DATA / "waterlogged_places.csv")
    fig, ax = plt.subplots(figsize=(7.6, 8.2))
    img = np.full(((NORTH - SOUTH) // 80, (EAST - WEST) // 80), np.nan)
    img[((NORTH - c.y) // 80).astype(int), ((c.x - WEST) // 80).astype(int)] = c.score
    m = ax.imshow(img, extent=(WEST, EAST, SOUTH, NORTH), cmap=NAVIES, vmin=0, vmax=1, interpolation="nearest")
    areas.boundary.plot(ax=ax, color="white", linewidth=0.6)
    w, s, e, n = areas.total_bounds
    ax.set(xlim=(w - 300, e + 300), ylim=(s - 300, n + 300)), ax.set_axis_off()
    ax.scatter(p.x, p.y, s=14 + 9 * p.storms, color=RED, edgecolor="white", lw=0.7, zorder=4)
    off = {"Green Road": (0, -15, "center"), "Shewrapara": (9, -4, "left"), "Kazipara": (9, 0, "left"), "Shantinagar": (9, 3, "left"), "Kalshi": (9, -3, "left"), "Jurain": (8, 0, "left"), "Dakshinkhan": (8, 2, "left")}
    for r in p[p.place.isin(off)].itertuples():
        dx, dy, ha = off[r.place]
        ax.annotate(r.place, (r.x, r.y), xytext=(dx, dy), textcoords="offset points", fontsize=8.5, ha=ha, path_effects=HALO)
    cb = fig.colorbar(m, ax=ax, shrink=0.45, pad=0.01, label="Flood score from the model")
    cb.outline.set_visible(False)
    ax.legend(handles=[Line2D([], [], marker="o", ls="", color=RED, mec="white", ms=s, label=t) for s, t in ((5, "Waterlogged place, on a list only"), (10, "Named in eight of nine storms"))], loc="lower left", fontsize=8.5)
    finish(fig, "Two different floods", "Lowland flooding is at the edges. Waterlogged streets in the news are in the dense middle", "two_floods.png", top=0.92,
           note="Waterlogged places: news reports and city lists, 2017 to 2026. News covers busy central roads more than poor outer areas.")


if __name__ == "__main__":
    areas = gpd.read_file(DATA / "thanas.geojson").to_crs(UTM)
    growth(), people(), tests(), two_floods(areas)
    if (RAW / "layers.npz").exists():
        flood_map(areas, dict(np.load(RAW / "layers.npz")))
    print(*sorted(p.name for p in FIGURES.glob("*.png")), sep="\n")
