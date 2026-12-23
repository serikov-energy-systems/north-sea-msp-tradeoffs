"""Capacity by rule, value of fishing, cost and benefit per cell."""
import dataclasses
import json

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio

from seatradeoffs import economy as E, grid as G, wind as W

ROOT = G.RAW.parents[1]
g = gpd.read_parquet(ROOT / "data/cells.parquet")
p = W.points(G.RAW / "era5")
with rasterio.open(G.RAW / "depth.tif") as r:
    z = r.read(1)
    box = [z[slice(*sorted((max(r.index(lo - .1, la)[0] - 10, 0), r.index(lo, la)[0] + 10))), max(r.index(lo, la)[1] - 14, 0):r.index(lo, la)[1] + 14] for la, lo in zip(p.lat, p.lon)]
p["sea"] = [float((b < 0).mean()) if b.size else 0 for b in box]
p.round(4).to_csv(ROOT / "results/wind_points.csv", index=False)
sea = p[p.sea > .95]
hr = W.horns_rev_2(G.RAW / "era5")
correction = hr["measured"] / hr["model"]              # one factor from the farm in operation, used everywhere
sea = sea.assign(cf=sea.cf * correction)
g["cf"] = W.to_cells(sea, g.lat, g.lon)
# leave one point out
e = [W.to_cells(sea.drop(i), [sea.lat[i]], [sea.lon[i]])[0] - sea.cf[i] for i in sea.index]
gw = pd.DataFrame([{"rule": k, "mw_per_km2": d, "country": c, "gw": float(g[g.country == c][k].sum() * G.SIZE**2 / 1e6 * d / 1000)} for k in ("r1", "r2", "r3") for d in (4, 5, 8) for c in ("DEU", "NLD", "DNK")])
gw.round(2).to_csv(ROOT / "results/capacity.csv", index=False); print(gw[gw.mw_per_km2 == 5].pivot(index="rule", columns="country", values="gw").round(1))

# value of fishing: gross value added per km2 (mean 2015-2019, Wageningen Economic Research 2021-038, appendix 2) against the effort of 2015-2018 in the same areas; two more areas of the report lie partly south of the window
plan = G.read("mspzoningpoly.json"); plan = plan[plan.ms == "Netherlands"]
AREAS = {"Oestergronden": 1100, "Klaverbank": 700, "Doggersbank": 400}
f = pd.concat([(x := G.read(k))[x.avgyears == "2015-2018"] for k in ("fishingbeamtrawls.json", "fishingbottomottertrawls.json")])
rows = []
for k, v in AREAS.items():
    a = plan[plan.seausedsc.fillna("").str.contains(k)][["geometry"]].reset_index(drop=True)
    a = gpd.GeoDataFrame(geometry=[a.union_all()], crs=G.CRS)
    rows.append({"area": k, "km2": a.area.sum() / 1e6, "effort_per_km2": float(G.transfer(a, f, "mw_fshn")[0] / (a.area.sum() / 1e6)), "value_per_km2": v})
v = pd.DataFrame(rows); v["eur_per_unit"] = v.value_per_km2 / v.effort_per_km2
fish = float((v.value_per_km2 * v.km2).sum() / (v.effort_per_km2 * v.km2).sum())
v.round(2).to_csv(ROOT / "results/fishing_value.csv", index=False); print(v.round(2)); print("EUR per MW fishing hour", round(fish, 1))

a = E.Assumptions(fish_value=fish)
km2 = g.sea * 100
g["effort"] = g["fishing_2021-2024"] / km2
g["capex"] = E.capex(a, g.depth, g.own_coast_km)
g["lcoe7"], g["lcoe35"] = E.lcoe(a, g.capex, g.cf, .07), E.lcoe(a, g.capex, g.cf, .035)
g["npv_investor"] = E.investor(a, g.capex, g.cf)
for r in (.02, .03, .04):
    g[f"npv_society_{int(r * 100)}"] = E.society(a, g.capex, g.cf, r, g.effort)
g["npv_no_fishing"] = E.society(a, g.capex, g.cf, .03)
g["fishing_loss"] = E.fishing_loss(a, g.effort)
g.to_parquet(ROOT / "data/cells_economy.parquet")
u = g[g.r1 > .25]
s = {"points_sea": len(sea), "leave_one_out_mae_cf": float(np.abs(e).mean()), "reference_plant": {"capex": float(E.capex(a, 30, 60)), "lcoe_35_at_4550_h": float(E.lcoe(a, E.capex(a, 30, 60), 4550 / 8766, .035)), "lcoe_7_at_4550_h": float(E.lcoe(a, E.capex(a, 30, 60), 4550 / 8766, .07))},
     "price_2020": a.price_2025 / a.deflator, "climate_above_ets_eur_mwh": a.displaced * (a.climate_2025 - a.ets_2025) / a.deflator, "fish_value": fish,
     "horns_rev_2": hr, "wind_correction": correction, "full_load_hours_mean": float(8766 * g[g.r1 > .25].cf.mean()), "full_load_hours_catalogue": 4550, "cells": len(u), "investor_positive_share": float((u.npv_investor > 0).mean()), "society_positive_share": {k: float((u[f"npv_society_{k}"] > 0).mean()) for k in (2, 3, 4)},
     "fishing_loss_share_of_npv_pct": float(100 * (u.npv_no_fishing - u.npv_society_3).mean() / u.npv_no_fishing.mean())}
q = u[["cf", "depth", "own_coast_km", "capex", "lcoe7", "lcoe35", "npv_investor", "npv_society_2", "npv_society_3", "npv_society_4", "fishing_loss"]].describe(percentiles=[.1, .5, .9]).round(3)
q.to_csv(ROOT / "results/economy_cells.csv")
rank = {}
for name, b in {"no climate benefit": dict(displaced=0.0), "low displacement 0.1": dict(displaced=.1), "DC from 80 km": dict(dc_from=80.), "DC from 150 km": dict(dc_from=150.), "floating from 50 m": dict(floating_from=50.), "depth and distance slope x2": dict(depth_slope=2., distance_slope=2.)}.items():
    c = dataclasses.replace(a, **b)
    x = E.society(c, E.capex(c, u.depth, u.own_coast_km), u.cf, .03)
    rank[name] = {"mean_npv": float(x.mean()), "positive_share": float((x > 0).mean()), "rank_correlation": float(pd.Series(x).corr(u.npv_no_fishing.reset_index(drop=True), method="spearman"))}
s["sensitivity"] = rank
(ROOT / "results/economy.json").write_text(json.dumps(s | {"assumptions": dataclasses.asdict(a)}, indent=1)); print(json.dumps(s, indent=1)); print(q.to_string()); print(sea[["lat", "lon", "ws100", "cf"]].round(3).to_string())
