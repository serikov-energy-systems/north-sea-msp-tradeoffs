"""Jobs and value added by country, and a plan of 10 GW when the rule is known only later."""
import dataclasses
import itertools
import json
import time

import geopandas as gpd
import numpy as np
import pandas as pd

from seatradeoffs import economy as E, grid as G, plan as P

ROOT = G.RAW.parents[1]
g = gpd.read_parquet(ROOT / "data/cells_economy.parquet")
u = g[(g.r1 > .25)].reset_index(drop=True)
a = E.Assumptions(**{k: tuple(v) if isinstance(v, list) else v for k, v in json.loads((ROOT / "results/economy.json").read_text())["assumptions"].items()})
worlds, value, rule = [], [], []
for slope, co2, k in itertools.product((.5, 1., 2.), (150., 350., 1000.), range(3)):
    b = dataclasses.replace(a, depth_slope=slope, distance_slope=slope, climate_2025=co2)
    worlds.append({"slope": slope, "climate_cost": co2, "rule": P.RULES[k]}); rule.append(k)
    value.append(E.society(b, E.capex(b, u.depth, u.own_coast_km), u.cf, .03, u.effort))
ROOM = 60                                # GW offered for replacement; 40 and 80 give the same value
pos = {(i, j): n for n, (i, j) in enumerate(zip(u.ix, u.iy))}
blocks = [w for (i, j) in pos if len(w := np.array([pos[q] for q in itertools.product(range(i, i + 3), range(j, j + 3)) if q in pos])) > 5]


def problem(late=.6):
    return P.Problem(cap=(u.r1 * .5).to_numpy(), open_=np.array([np.clip(u[k] / u.r1, 0, 1) for k in P.RULES]), value=np.array(value), rule=np.array(rule), late=late, blocks=blocks)


def study(late):
    t, p = time.time(), problem(late)
    best = np.array([P.solve(p, [s])["value"][0] for s in range(27)]); print("single worlds", round(time.time() - t), flush=True)
    plans = {"expected value": P.solve(p, room_gw=ROOM)["x"], "largest regret": P.solve(p, mode="minimax", best=best, room_gw=ROOM)["x"]}
    print("plans", round(time.time() - t), flush=True)
    middle = [i for i, w in enumerate(worlds) if w["slope"] == 1 and w["climate_cost"] == 350]
    for i in middle:
        plans[f"as if {worlds[i]['rule'].upper()} were certain"] = P.solve(p, [i])["x"]
    rows, val = [], {}
    for k, x in plans.items():
        v = val[k] = P.evaluate(p, x); q = best - v
        rows.append({"late_cost": late, "plan": k, "cells": int((x > 1e-6).sum()), "mean_regret": q.mean(), "largest_regret": q.max(), "smallest_regret": q.min(), "lost_gw_R2": float((x * (1 - p.open_[1])).sum()), "lost_gw_R3": float((x * (1 - p.open_[2])).sum()),
                     **{f"gw_{c}": float(x[u.country == c].sum()) for c in ("DEU", "NLD", "DNK")}, "mean_depth": float((x * u.depth).sum() / 10), "mean_coast_km": float((x * u.coast_km).sum() / 10)})
    rp = val["expected value"].mean()
    known = lambda key: float(np.mean([P.solve(p, [i for i, w in enumerate(worlds) if key(w) == z], room_gw=ROOM)["value"].mean() for z in sorted({key(w) for w in worlds})]))
    ev = {"late_cost": late, "expected_value": rp, "evpi_total": best.mean() - rp, "evpi_rule": known(lambda w: w["rule"]) - rp, "evpi_climate": known(lambda w: w["climate_cost"]) - rp, "evpi_slope": known(lambda w: w["slope"]) - rp}
    print(pd.DataFrame(rows).round(3).to_string()); print(ev, round(time.time() - t), flush=True)
    return rows, ev, plans


rows, evs = [], []
for late in (.6, .3, 1.2):
    r, e, plans = study(late); rows += r; evs.append(e)
    if late == .6:
        keep = plans
pd.DataFrame(rows).round(4).to_csv(ROOT / "results/plan.csv", index=False); pd.DataFrame(evs).round(4).to_csv(ROOT / "results/plan_evpi.csv", index=False)
pd.DataFrame({"ix": u.ix, "iy": u.iy, "country": u.country, **{k: keep[k] for k in ("expected value", "largest regret")}}).round(4).query("`expected value` > 0 or `largest regret` > 0").to_csv(ROOT / "results/plan_cells.csv", index=False)

# gross jobs and value added. Direct work per GW and cost per GW by phase: QBIS (2020), tables 4 and 5; share of local suppliers low (35%, farm abroad) and high (57%, farm at home), overall means of the Danish study used for every country
FTE = {"development": 574, "turbines": 2655, "other parts": 2820, "installation": 781, "operation, 25 years": 1907, "dismantling": 713}
GDP = {"low": .31, "high": .64}          # share of life cost that becomes domestic product (same source)
x, out = keep["expected value"], []
for c in ("DEU", "NLD", "DNK"):
    w = (u.country == c).to_numpy(); gw = float(x[w].sum())
    if gw == 0:
        out.append({"country": c, "gw": 0.0}); continue
    capex = float((x * u.capex)[w].sum()); om = float((x * (a.fixed_om + a.variable_om * u.cf * 8766) * a.life / 1e6)[w].sum())
    out.append({"country": c, "gw": gw, "invest_bn": capex, "operation_30y_bn": om, **{f"fte_{k}": v * gw for k, v in FTE.items()}, "fte_total": sum(FTE.values()) * gw, "fte_local_low": .35 * sum(FTE.values()) * gw, "fte_local_high": .57 * sum(FTE.values()) * gw,
                "product_low_bn": GDP["low"] * (capex + om), "product_high_bn": GDP["high"] * (capex + om), "fishing_loss_m_per_year": float((x * u.fishing_loss)[w].sum() / 1000)})
t = pd.DataFrame(out).fillna(0); t = pd.concat([t, t.drop(columns="country").sum().to_frame().T.assign(country="total")])
t.round(3).to_csv(ROOT / "results/jobs.csv", index=False); print(t.round(2).T.to_string())
