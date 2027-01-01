"""Question 3: can land features show which places flood? Models tested on hidden places."""
import json

import numpy as np
import pandas as pd
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import GroupKFold, KFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from config import DATA, MAIN, RESULTS, SEED

FEATURES = {"ground": "Ground height", "relative": "Height compared with the land within 1 km", "hollow": "Depth of hollow",
            "river_m": "Distance to river", "canal_m": "Distance to canal or drain"}
X = list(FEATURES)
OPEN = 0.2          # a cell with less building than this is open enough for a satellite to see water
BLOCK = 3000        # metres


def models():
    return {"Logistic regression": make_pipeline(StandardScaler(), LogisticRegression()),
            "Linear discriminant analysis": make_pipeline(StandardScaler(), LinearDiscriminantAnalysis()),
            "Random forest": RandomForestClassifier(300, min_samples_leaf=20, n_jobs=-1, random_state=SEED),
            "Boosted trees": HistGradientBoostingClassifier(max_iter=150, learning_rate=0.05, max_leaf_nodes=15, random_state=SEED)}


def load():
    d = pd.read_csv(DATA / "cells.csv")
    d["flood"] = (d[MAIN] >= 0.5).astype(int)
    d["block"] = (d.x // BLOCK).astype(int) * 1000 + (d.y // BLOCK).astype(int)
    return d[d.permanent < 0.5].reset_index(drop=True)


def block_interval(y, p, block, times=500):
    """95% range of the AUC, drawing whole blocks again and again."""
    rng, groups = np.random.default_rng(SEED), [np.flatnonzero(block == b) for b in np.unique(block)]
    out = []
    for _ in range(times):
        i = np.concatenate([groups[j] for j in rng.integers(0, len(groups), len(groups))])
        if 0 < y[i].mean() < 1:
            out.append(roc_auc_score(y[i], p[i]))
    return np.percentile(out, [2.5, 97.5])


def main():
    d = load()
    seen = d[d.built2016 < OPEN].reset_index(drop=True)
    y, g = seen.flood.values, seen.block.values
    event = (seen.modis >= 0.5).astype(int).values
    random, hidden = KFold(10, shuffle=True, random_state=SEED), GroupKFold(10, shuffle=True, random_state=SEED)
    rows, saved = [], {}
    for name, score in {"Lower than neighbours (no model)": -seen.relative, "Lower ground (no model)": -seen.ground}.items():
        lo, hi = block_interval(y, score.values, g)
        rows.append({"model": name, "random": roc_auc_score(y, score), "hidden": roc_auc_score(y, score), "low": lo, "high": hi,
                     "event": roc_auc_score(event, score)})
    for name, m in models().items():
        a = cross_val_predict(m, seen[X], y, cv=random, method="predict_proba")[:, 1]
        b = cross_val_predict(m, seen[X], y, cv=hidden, groups=g, method="predict_proba")[:, 1]
        lo, hi = block_interval(y, b, g)
        base = brier_score_loss(y, np.full(len(y), y.mean()))
        rows.append({"model": name, "random": roc_auc_score(y, a), "hidden": roc_auc_score(y, b), "low": lo, "high": hi,
                     "event": roc_auc_score(event, b), "brier_skill": 1 - brier_score_loss(y, b) / base})
        saved[name] = b
    t = pd.DataFrame(rows).round(3)
    t.to_csv(RESULTS / "model_tests.csv", index=False)

    forest = models()["Random forest"]
    where = {k: cross_val_predict(forest, seen[["x", "y"]], y, cv=c, groups=g, method="predict_proba")[:, 1] for k, c in (("random", random), ("hidden", hidden))}

    best = t.iloc[2:].sort_values("hidden").model.iloc[-1]
    drop = []
    for train, test in hidden.split(seen, y, g):
        m = models()[best].fit(seen.loc[train, X], y[train])
        if 0 < y[test].mean() < 1:
            drop.append(permutation_importance(m, seen.loc[test, X], y[test], scoring="roc_auc", n_repeats=3, random_state=SEED).importances_mean)
    imp = pd.DataFrame({"feature": list(FEATURES.values()), "auc_lost": np.mean(drop, 0), "sd": np.std(drop, 0)}).sort_values("auc_lost", ascending=False)
    imp.round(4).to_csv(RESULTS / "importance.csv", index=False)

    b = saved[best]
    bins = pd.cut(b, np.linspace(0, 1, 11), include_lowest=True)
    cal = pd.DataFrame({"said": b, "was": y}).groupby(bins, observed=True).agg(said=("said", "mean"), was=("was", "mean"), cells=("was", "size"))
    cal.round(3).to_csv(RESULTS / "calibration.csv", index=False)

    d["score"] = models()[best].fit(seen[X], y).predict_proba(d[X])[:, 1].round(4)
    d[["x", "y", "thana", "flood", "built2016", "built2023", "score"]].to_csv(DATA / "scores.csv", index=False)
    s = {"cells": len(d), "open_cells": len(seen), "flood_share_open": y.mean(), "blocks": int(len(np.unique(g))), "best": best,
         "location_only_random": roc_auc_score(y, where["random"]), "location_only_hidden": roc_auc_score(y, where["hidden"])}
    json.dump({k: round(v, 3) if isinstance(v, float) else v for k, v in s.items()}, open(RESULTS / "model.json", "w"), indent=1)
    print(t.to_string(), imp, cal, s, sep="\n\n")


if __name__ == "__main__":
    main()
