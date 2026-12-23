"""Map of the two hedged plans."""
import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from seatradeoffs import grid as G

ROOT = G.RAW.parents[1]
g = gpd.read_parquet(ROOT / "data/cells_economy.parquet")
g = g.merge(pd.read_csv(ROOT / "results/plan_cells.csv").drop(columns="country"), on=["ix", "iy"], how="left")
fig, axes = plt.subplots(1, 2, figsize=(10, 5.2), constrained_layout=True)
for ax, k, t in zip(axes, ("expected value", "largest regret"), ("Best on average", "Smallest largest regret")):
    g.plot(ax=ax, color="#eceff1", edgecolor="white", lw=.2)
    g[g.r3 > .25].plot(ax=ax, color="#c5d9e4", edgecolor="white", lw=.2)
    g[g.natura > .5].plot(ax=ax, color="#d5e4c3", edgecolor="white", lw=.2)
    g[g[k] > .01].plot(ax=ax, column=k, cmap="OrRd", vmin=0, vmax=.5, edgecolor="k", lw=.4)
    ax.set_title(t, loc="left", fontsize=10); ax.set_axis_off()
h = [plt.Rectangle((0, 0), 1, 1, color=c) for c in ("#c5d9e4", "#d5e4c3", "#d7301f")]
fig.legend(h, ["wind zone of a spatial plan", "Natura 2000", "chosen now, up to 0.5 GW per cell"], loc="outside lower center", ncol=3, frameon=False, fontsize=9)
fig.savefig(ROOT / "figures/plan.png", dpi=140)
