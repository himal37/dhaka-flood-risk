"""Question 4: do the flood maps point to the streets that news reports call waterlogged after heavy rain?"""
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from sklearn.metrics import roc_auc_score

from config import DATA, MAIN, RESULTS, SEED

NEAR = 250          # metres: a place name covers a neighbourhood, not a point
TIMES = 300


def main():
    c = pd.read_csv(DATA / "cells.csv").merge(pd.read_csv(DATA / "scores.csv")[["x", "y", "score"]], on=["x", "y"])
    p = pd.read_csv(DATA / "waterlogged_places.csv")
    tree = cKDTree(c[["x", "y"]])
    cols = ["ground", "relative", "hollow", "canal_m", "river_m", MAIN, "modis", "built2023", "score"]
    around = lambda xy: np.array([c[cols].values[i].mean(0) if i else np.full(len(cols), np.nan) for i in tree.query_ball_point(xy, NEAR)])
    named = pd.DataFrame(around(p[["x", "y"]].values), columns=cols).assign(place=p.place, storms=p.storms)

    rng = np.random.default_rng(SEED)
    far = cKDTree(p[["x", "y"]]).query(c[["x", "y"]])[0] > 500
    centre = p[["x", "y"]].median()
    from_centre = lambda q: np.hypot(q.x - centre.x, q.y - centre.y)
    groups = {}
    pool = c[far]
    groups["anywhere"] = pool.sample(3000, random_state=SEED)
    groups["where people live"] = pool.sample(3000, weights="people", random_state=SEED)
    edges = np.quantile(from_centre(p), np.linspace(0, 1, 6)); edges[0], edges[-1] = 0, 1e9
    w = pool.people.copy()                                   # people, and the same mix of distances from the centre as the named places
    band, mine = pd.cut(from_centre(pool), edges, labels=False), pd.cut(from_centre(p), edges, labels=False)
    for b in range(5):
        w[band == b] *= (mine == b).mean() / w[band == b].sum()
    groups["where people live, same distance from centre"] = pool.sample(3000, weights=w, replace=True, random_state=SEED)

    flip = {"ground": -1, "relative": -1, "canal_m": -1, "river_m": -1}
    label = {"ground": "Lower ground", "relative": "Lower than land within 1 km", "hollow": "Deeper hollow", "canal_m": "Closer to a canal or drain",
             "river_m": "Closer to a river", MAIN: "More land wet in satellite views", "modis": "Flooded in 2004 or 2007", "built2023": "More built up", "score": "Higher flood score from the model"}
    rows = []
    for g, q in groups.items():
        other = pd.DataFrame(around(q[["x", "y"]].values), columns=cols)
        for k in cols:
            a, b = named[k].values * flip.get(k, 1), other[k].values * flip.get(k, 1)
            auc = lambda u, v: roc_auc_score(np.r_[np.ones(len(u)), np.zeros(len(v))], np.r_[u, v])
            boot = [auc(rng.choice(a, len(a)), rng.choice(b, len(b))) for _ in range(TIMES)]
            lo, hi = np.percentile(boot, [2.5, 97.5])
            rows.append({"compared_with": g, "feature": label[k], "auc": auc(a, b), "low": lo, "high": hi, "named_middle": np.median(named[k]), "other_middle": np.median(other[k])})
    t = pd.DataFrame(rows).round(3)
    t.to_csv(RESULTS / "waterlogging_test.csv", index=False)
    top = c.score.quantile(0.8)
    print(t.to_string(), len(p), "places; in the highest fifth of the flood score:", (named.score > top).mean(), "any Landsat flood land within 250 m:", (named[MAIN] > 0.1).mean(), sep="\n")
    named.round(3).to_csv(RESULTS / "waterlogged_places_scored.csv", index=False)


if __name__ == "__main__":
    main()
