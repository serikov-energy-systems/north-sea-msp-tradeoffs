"""Cells of 10 x 10 km in EPSG:3035 with everything that competes for the sea."""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from scipy.spatial import cKDTree
from shapely import Polygon, STRtree, area, box, difference, intersection, make_valid, union_all

RAW = Path(__file__).resolve().parents[2] / "data/raw"
CRS, SIZE = 3035, 10_000
BOX = (3.0, 54.0, 9.0, 58.0)
TAKEN = ("Production", "Construction", "Approved")


def read(name: str) -> gpd.GeoDataFrame:
    x = gpd.read_file(RAW / name)
    x["geometry"] = x.geometry.apply(make_valid)
    x = x.to_crs(CRS)
    x["geometry"] = x.geometry.buffer(0)
    return x[~x.geometry.is_empty & (x.geometry.area > 0)]


def frame() -> gpd.GeoSeries:
    """The study window; edges with many points because a straight edge in degrees is curved in EPSG:3035."""
    return gpd.GeoSeries([box(*BOX).segmentize(0.05)], crs=4326).to_crs(CRS)


def cells(eez: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    a, b, c, d = eez.total_bounds
    x = np.arange(np.floor(a / SIZE) * SIZE, c, SIZE)
    y = np.arange(np.floor(b / SIZE) * SIZE, d, SIZE)
    g = gpd.GeoDataFrame({"ix": np.repeat(np.arange(len(x)), len(y)), "iy": np.tile(np.arange(len(y)), len(x))}, geometry=[box(i, j, i + SIZE, j + SIZE) for i in x for j in y], crs=CRS)
    mid = gpd.GeoDataFrame(geometry=g.centroid, crs=CRS).sjoin(eez[["iso_ter1", "geometry"]], predicate="within")
    g["country"] = mid.iso_ter1.reindex(g.index)
    return g.dropna(subset="country").reset_index(drop=True)


def cover(g: gpd.GeoDataFrame, *layers: gpd.GeoDataFrame) -> np.ndarray:
    """What the layers cover in each cell: pieces are cut first and then merged, so overlaps count once."""
    x = np.concatenate([k.geometry.to_numpy() for k in layers]) if layers else np.array([], object)
    out = np.full(len(g), Polygon(), dtype=object)
    if not len(x):
        return out
    a, b = STRtree(x).query(g.geometry.to_numpy(), predicate="intersects")
    cut = intersection(g.geometry.to_numpy()[a], x[b])
    for k, part in pd.Series(cut).groupby(a):
        out[k] = union_all(part.to_numpy())
    return out


def part(geometry: np.ndarray) -> np.ndarray:
    return np.clip(area(geometry) / SIZE**2, 0, 1)


def share(g: gpd.GeoDataFrame, layer: gpd.GeoDataFrame) -> np.ndarray:
    return part(cover(g, layer))


def transfer(g: gpd.GeoDataFrame, f: gpd.GeoDataFrame, col: str) -> np.ndarray:
    """Moves an amount from its own polygons to the cells in proportion to the area."""
    f = f[[col, "geometry"]].reset_index(drop=True)
    f["density"] = f[col] / f.area
    o = gpd.overlay(g[["geometry"]].reset_index(), f, how="intersection", keep_geom_type=True)
    return (o.density * o.area).groupby(o["index"]).sum().reindex(range(len(g)), fill_value=0).to_numpy()


def raster_points(name: str) -> tuple[np.ndarray, np.ndarray]:
    with rasterio.open(RAW / name) as r:
        z = r.read(1)
        c, i = np.meshgrid(np.arange(r.width), np.arange(r.height))
        x, y = r.transform * (c + .5, i + .5)
    p = gpd.GeoSeries(gpd.points_from_xy(x.ravel(), y.ravel()), crs=4326).to_crs(CRS)
    return np.column_stack([p.x, p.y]), z.ravel()


def sea_plan(z: gpd.GeoDataFrame, use: str) -> gpd.GeoDataFrame:
    return z[(z.seausename == use) & (z.seausefct.fillna("") != "Forbidden")]


def build() -> gpd.GeoDataFrame:
    eez = read("eez.json").clip(frame().iloc[0])
    g = cells(eez)
    xy, z = raster_points("depth.tif")
    ok = (z < 0) & (xy[:, 0] >= g.total_bounds[0])
    key = pd.MultiIndex.from_arrays([np.floor((xy[ok, 0]) / SIZE), np.floor(xy[ok, 1] / SIZE)])
    d = pd.Series(-z[ok], index=key).groupby(level=[0, 1]).agg(["mean", lambda v: v.quantile(.9)])
    b = g.bounds
    own = pd.MultiIndex.from_arrays([b.minx / SIZE, b.miny / SIZE])
    g["depth"], g["depth90"] = d.reindex(own).to_numpy().T
    xy, z = map(np.concatenate, zip(*(raster_points(k) for k in ("depth.tif", "depth_south.tif", "depth_east.tif"))))
    mid = g.centroid
    land = xy[z > 1]
    at = np.column_stack([mid.x, mid.y])
    g["coast_km"] = cKDTree(land).query(at)[0] / 1000
    # cables go to the own country: land west of the Ems is Dutch, land north of Sylt Danish (simplified borders)
    ll = gpd.GeoSeries(gpd.points_from_xy(*land.T), crs=CRS).to_crs(4326)
    owner = np.where(ll.y > 55.06, "DNK", np.where(ll.x < 7.0, "NLD", "DEU"))
    g["own_coast_km"] = 0.0
    for k in ("DEU", "NLD", "DNK"):
        w = (g.country == k).to_numpy()
        g.loc[w, "own_coast_km"] = cKDTree(land[owner == k]).query(at[w])[0] / 1000
    ll = mid.to_crs(4326); g["lon"], g["lat"] = ll.x, ll.y
    w = read("windfarmspoly.json")
    g["farms"] = share(g, w[w.status.isin(TAKEN)])
    g["planned"] = share(g, w[w.status == "Planned"])
    plan = read("mspzoningpoly.json")
    g["military"] = share(g, pd.concat([read("militaryareaspoly.json")[["geometry"]], sea_plan(plan, "Military areas")[["geometry"]]]))
    n = read("natura2000areas.json")
    g["birds"], g["habitat"], g["natura"] = share(g, n[n.sitetype.isin(["A", "C"])]), share(g, n[n.sitetype.isin(["B", "C"])]), share(g, n)
    g["zone_wind"], g["zone_nature"] = share(g, sea_plan(plan, "Wind Farms")), share(g, sea_plan(plan, "Nature Protection Conservation"))
    g["protected"] = share(g, pd.concat([n[["geometry"]], sea_plan(plan, "Nature Protection Conservation")[["geometry"]]]))
    # area that the rules leave, from the geometry and not from differences of shares
    farms = cover(g, w[w.status.isin(TAKEN)])
    taken = union_all(np.array([farms, cover(g, read("militaryareaspoly.json"), sea_plan(plan, "Military areas"))]), axis=0)
    sea, wind = cover(g, eez), cover(g, sea_plan(plan, "Wind Farms"))
    free = difference(sea, taken)
    g["sea"], g["r1"], g["r2"] = part(sea), part(free), part(difference(free, cover(g, n)))
    g["r3"], g["r3_with_military"] = part(intersection(free, wind)), part(intersection(difference(sea, farms), wind))
    for period in ("2021-2024", "2015-2018"):
        g[f"fishing_{period}"] = sum(transfer(g, (f := read(k))[f.avgyears == period], "mw_fshn") for k in ("fishingbeamtrawls.json", "fishingbottomottertrawls.json"))
    return g
