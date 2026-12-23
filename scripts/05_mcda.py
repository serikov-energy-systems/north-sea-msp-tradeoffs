"""Which cells stay good for almost every set of weights? Weighted sum and TOPSIS, 5000 weight sets."""
import dataclasses
import json

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import kendalltau

from seatradeoffs import economy as E, grid as G, mcda as M

ROOT = G.RAW.parents[1]
g = gpd.read_parquet(ROOT / "data/cells_economy.parquet")
u = g[g.r1 > 0.25].copy().reset_index(drop=True)
u["view_km"] = u.coast_km.clip(upper=50)            # beyond 50 km the coast is not affected any more (assumed)
CRIT = {"benefit without fishing": ("npv_no_fishing", 1), "protected area": ("protected", -1), "fishing effort": ("effort", -1), "distance to the coast": ("view_km", 1)}
W = M.weights()


def rank(x, keep=None, fishing=None):
    cols = [(fishing if (c == "effort" and fishing) else c) for c, _ in CRIT.values()]
    n = M.normalise(x[cols].to_numpy(), np.array([b for _, b in CRIT.values()]))
    w = W
    if keep is not None:                            # one criterion left out
        n, w = n[:, keep], W[:, keep] / W[:, keep].sum(1, keepdims=True)
    return n, M.weighted_sum(n, w), M.topsis(n, w)


n, a, b = rank(u)
u["freq_sum"], u["freq_topsis"] = M.frequency(a), M.frequency(b)
u["robust"] = (u.freq_sum >= .8) & (u.freq_topsis >= .8)
u["effort_old"] = u["fishing_2015-2018"] / (u.sea * 100)
_, a2, _ = rank(u, fishing="effort_old")
kt = [kendalltau(a[:, i], b[:, i]).statistic for i in range(200)]
base = a.mean(1)
drop = {k: float(kendalltau(base, rank(u, [j for j in range(4) if j != i])[1].mean(1)).statistic) for i, k in enumerate(CRIT)}
corr = pd.DataFrame(n, columns=list(CRIT)).corr(method="spearman").round(2)
r3 = u.r3 > .25
out = {"cells": len(u), "robust_cells": int(u.robust.sum()), "robust_sum_only": int((u.freq_sum >= .8).sum()), "robust_topsis_only": int((u.freq_topsis >= .8).sum()), "robust_by_country": u[u.robust].country.value_counts().to_dict(),
       "max_frequency": float(u.freq_sum.max()), "never_in_top": float((u.freq_sum == 0).mean()), "kendall_methods_mean": float(np.mean(kt)), "kendall_methods_min": float(np.min(kt)), "kendall_without_criterion": drop,
       "robust_with_effort_2015_2018": int(((M.frequency(a2) >= .8) & u.robust).sum()),
       "robust_gw": float((u.r1 * u.robust).sum() * .5), "robust_gw_in_plan_zone": float((u.r3 * u.robust).sum() * .5), "robust_share_in_plan_zone": float(r3[u.robust].mean()) if u.robust.any() else None, "robust_share_planned_farm": float((u.planned[u.robust] > .25).mean()) if u.robust.any() else None,
       "plan_zone_mean_frequency": float(u.freq_sum[r3].mean()), "outside_plan_mean_frequency": float(u.freq_sum[~r3].mean()), "robust_mean": u[u.robust][["cf", "depth", "own_coast_km", "coast_km", "effort", "npv_no_fishing", "lcoe7", "protected"]].mean().round(3).to_dict(), "all_mean": u[["cf", "depth", "own_coast_km", "coast_km", "effort", "npv_no_fishing", "lcoe7", "protected"]].mean().round(3).to_dict()}
# does the robust set depend on assumptions?
a0 = E.Assumptions(**{k: tuple(v) if isinstance(v, list) else v for k, v in json.loads((ROOT / "results/economy.json").read_text())["assumptions"].items()})
def robust(x, cols=None):
    k = M.normalise(x[cols or [c for c, _ in CRIT.values()]].to_numpy(), np.array([b for _, b in CRIT.values()]))
    return (M.frequency(M.weighted_sum(k, W)) >= .8) & (M.frequency(M.topsis(k, W)) >= .8)
rows, r0 = [], u.robust.to_numpy()
for name, ch in {"direct current from 80 km": dict(dc_from=80.), "direct current from 150 km": dict(dc_from=150.), "floating from 50 m": dict(floating_from=50.), "no climate benefit": dict(displaced=0.), "depth and distance slopes doubled": dict(depth_slope=2., distance_slope=2.)}.items():
    c = dataclasses.replace(a0, **ch)
    r = robust(u.assign(npv_no_fishing=E.society(c, E.capex(c, u.depth, u.own_coast_km), u.cf, .03)))
    rows.append({"case": name, "robust": int(r.sum()), "same_as_base": int((r & r0).sum())})
for name, x in {"coast matters to 25 km": u.assign(view_km=u.coast_km.clip(upper=25)), "coast matters to 100 km": u.assign(view_km=u.coast_km.clip(upper=100)), "fishing effort 2015-2018": u.assign(effort=u.effort_old)}.items():
    r = robust(x); rows.append({"case": name, "robust": int(r.sum()), "same_as_base": int((r & r0).sum())})
for k in ("DEU", "NLD", "DNK"):
    x = u[u.country == k]; r = robust(x)
    rows.append({"case": f"ranked inside {k} only ({len(x)} cells)", "robust": int(r.sum()), "same_as_base": int((r & r0[x.index]).sum())})
t = pd.DataFrame(rows); t.to_csv(ROOT / "results/robust_sensitivity.csv", index=False); print(t.to_string())
corr.to_csv(ROOT / "results/criteria_correlation.csv")
u.drop(columns="geometry").round(4).to_csv(ROOT / "results/cells.csv", index=False)
(ROOT / "results/mcda.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out, indent=1)); print(corr.to_string())
zone = G.read("eez.json").clip(G.frame().iloc[0])
fig, ax = plt.subplots(1, 3, figsize=(13, 5), constrained_layout=True)
for x, c, t, cm in ((ax[0], "npv_no_fishing", "Net benefit for society, million EUR per MW", "viridis"), (ax[1], "effort", "Fishing effort, MW hours per km² and year", "magma_r"), (ax[2], "freq_sum", "Share of 5000 weight sets with the cell in the best 10%", "YlGnBu")):
    u.plot(c, ax=x, cmap=cm, legend=True, legend_kwds={"shrink": .55, "location": "bottom"}, vmax=u[c].quantile(.98)); zone.boundary.plot(ax=x, color="#444", lw=.6); x.set_title(t, fontsize=10); x.axis("off")
z = G.sea_plan(G.read("mspzoningpoly.json"), "Wind Farms").clip(G.frame().iloc[0])
z.boundary.plot(ax=ax[2], color="#c8553d", lw=.5)
if u.robust.any():
    u[u.robust].dissolve().boundary.plot(ax=ax[2], color="k", lw=1.6)
fig.savefig(ROOT / "figures/map.png", dpi=150)
