import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from seatradeoffs import grid as G

ROOT = G.RAW.parents[1]
g = G.build()
g.to_parquet(ROOT / "data/cells.parquet")
eez = G.read("eez.json"); clip = eez.clip(G.frame().iloc[0])
rows = [{"check": f"area {k} km2, zone without clipping against Marine Regions", "own": float(eez[eez.iso_ter1 == k].area.sum() / 1e6), "reference": float(eez[eez.iso_ter1 == k].area_km2.sum())} for k in ("DEU", "NLD", "DNK")]
rows += [{"check": f"area {k} km2, cells against clipped zone", "own": float((g.country == k).sum() * 100), "reference": float(clip[clip.iso_ter1 == k].area.sum() / 1e6)} for k in ("DEU", "NLD", "DNK")]
whole = gpd.GeoDataFrame(geometry=[G.box(*(lambda b: (b[0] - 3e5, b[1] - 3e5, b[2] + 3e5, b[3] + 3e5))(clip.total_bounds))], crs=G.CRS)
f = G.read("fishingbeamtrawls.json"); f = f[f.avgyears == "2021-2024"]
i = f[f.within(g.union_all())]
rows.append({"check": "fishing effort of polygons inside the cells, moved", "own": float(G.transfer(g, i, "mw_fshn").sum()), "reference": float(i.mw_fshn.sum())})
t = pd.DataFrame(rows).assign(difference_pct=lambda x: 100 * (x.own / x.reference - 1))
t.round(3).to_csv(ROOT / "results/grid_checks.csv", index=False); print(t.round(2).to_string())
cols = ["depth", "coast_km", "farms", "planned", "military", "natura", "zone_wind", "zone_nature", "fishing_2021-2024", "r1", "r2", "r3"]
print(g[[*cols, "depth90", "r3_with_military", "sea"]].describe().round(2).to_string()); print(g.groupby("country")[["r1", "r2", "r3", "r3_with_military"]].sum() * .5)
fig, ax = plt.subplots(3, 4, figsize=(15, 12), constrained_layout=True)
for a, c in zip(ax.flat, cols):
    g.plot(c, ax=a, legend=True, cmap="viridis", legend_kwds={"shrink": .6}); clip.boundary.plot(ax=a, color="k", lw=.4); a.set_title(c); a.axis("off")
fig.savefig(ROOT / "figures/layers.png", dpi=85)
g[['ix', 'iy', 'country', 'r1', 'r2', 'r3']].round(6).to_csv(ROOT / 'data/rules.csv', index=False)
