"""Capacity factor of a generic offshore farm from ERA5 wind at 100 m."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.interpolate import RBFInterpolator

SPECIFIC, HUB, SHEAR = 320.0, 170.0, 0.10     # W/m2 and m: catalogue, plant of 2030; shear exponent over the sea assumed
LOSS = 0.15                                   # wake, electrical losses, outages, assumed
CUT_OUT, SPREAD = 28.0, 1.0                   # m/s, assumed; the spread smooths the curve over the farm


def curve(v: np.ndarray, specific: float = SPECIFIC) -> np.ndarray:
    """Power share of rated power: cp 0.45, air density 1.225 kg/m3, smoothed over the turbines of a farm."""
    x = np.arange(0, 45, .1)
    p = np.where((x >= 3) & (x < CUT_OUT), np.minimum(.5 * 1.225 * .45 * x**3 / specific, 1), 0)
    k = np.exp(-.5 * (np.arange(-40, 41) * .1 / SPREAD) ** 2)
    p = np.convolve(np.pad(p, 40, mode="edge"), k / k.sum(), mode="valid")
    return np.interp(v, x, p)


def points(folder: Path) -> pd.DataFrame:
    rows = []
    for f in sorted(folder.glob("*.parquet")):
        lat, lon = map(int, f.stem.split("_"))
        v = pd.read_parquet(f).ws.to_numpy() * (HUB / 100) ** SHEAR
        rows.append({"lat": lat, "lon": lon, "ws100": v.mean() / (HUB / 100) ** SHEAR, "cf": curve(v).mean() * (1 - LOSS)})
    return pd.DataFrame(rows)


def to_cells(p: pd.DataFrame, lat, lon) -> np.ndarray:
    """Smooth surface through the sea points."""
    scale = np.array([1.0, .57])
    f = RBFInterpolator(p[["lat", "lon"]].to_numpy() * scale, p.cf.to_numpy(), kernel="thin_plate_spline", smoothing=1e-4)
    return f(np.column_stack([lat, lon]) * scale)


def horns_rev_2(folder: Path) -> dict:
    """Same chain for a farm in operation: 2.3 MW turbines, rotor 93 m, hub 68 m, 55.60 N 7.58 E. Measured lifetime value to the end of 2018: 48.0%."""
    rows = []
    for lat, w1 in ((55, .4), (56, .6)):
        for lon, w2 in ((7, .42), (8, .58)):
            v = pd.read_parquet(folder / f"{lat}_{lon}.parquet").ws.to_numpy() * (68 / 100) ** SHEAR
            rows.append(w1 * w2 * curve(v, 2.3e6 / (np.pi * 46.5**2)).mean() * (1 - LOSS))
    return {"model": float(sum(rows)), "measured": 0.480}
