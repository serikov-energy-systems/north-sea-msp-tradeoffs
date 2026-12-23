"""Cost and benefit per MW: once for an investor, once for society. All money in EUR of 2020, the price year of the catalogue.

Kept apart to avoid double counting:
- the electricity price already contains the ETS price, so society adds only the climate cost above the ETS price;
- lost fishing income is in the full benefit of society, and is left out where fishing is a criterion of its own;
- nature gets no price.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Assumptions:
    # Danish Energy Agency catalogue, sheets "21 Nearshore Wind AC", "21 Offshore Wind AC Fixed", "21 Far shore Wind DC Fixed", "21 Offshore Wind AC Floating", column 2030, million EUR per MW
    turbine: float = 0.9306
    development: float = 0.1684
    array: float = 0.0421
    depth_m: tuple = (15.0, 30.0, 40.0)
    foundation: tuple = (0.3791, 0.4136, 0.4481)
    floating: float = 1.6037
    floating_from: float = 60.0             # m, assumed
    ac_station: float = 0.5737
    ac_near: tuple = (15.0, 0.0883)         # km, cable
    ac_far: tuple = (60.0, 0.2648)
    dc_station: float = 1.0591
    dc_cable: tuple = (175.0, 0.5737)
    dc_from: float = 120.0                  # km, assumed
    fixed_om: float = 34_000.0              # EUR/MW/a
    variable_om: float = 3.4467             # EUR/MWh
    life: int = 30
    deflator: float = 1.24                  # 2025 to 2020, assumed from consumer prices
    price_2025: float = 80.6                # EUR/MWh, German market value of offshore wind 2025
    ets_2025: float = 73.8                  # EUR/t, mean of 2025
    climate_2025: float = 350.0             # EUR/t, UBA recommendation for emissions of 2026, 1% time preference
    displaced: float = 0.30                 # t CO2 per MWh, assumed mean over the life
    density: float = 5.0                    # MW/km2, assumed
    fish_value: float = 0.0                 # EUR gross value added per MW fishing hour, from calibration
    depth_slope: float = 1.0                # multipliers for sensitivity
    distance_slope: float = 1.0


def annuity(rate: float, years: int) -> float:
    return rate / (1 - (1 + rate) ** -years)


def capex(a: Assumptions, depth, distance) -> np.ndarray:
    """Million EUR per MW. The base plant stands in 30 m of water, 60 km from the shore; only differences to it are added."""
    d, x = np.asarray(depth, float), np.asarray(distance, float)
    base = a.foundation[1]
    fixed = np.interp(d, a.depth_m, a.foundation)
    fixed = np.where(d > a.depth_m[-1], a.foundation[-1] + (d - a.depth_m[-1]) * (a.foundation[-1] - a.foundation[1]) / (a.depth_m[-1] - a.depth_m[1]), fixed)
    ground = np.where(d <= a.floating_from, base + a.depth_slope * (fixed - base), base + a.depth_slope * (a.floating - base))
    slope = (a.ac_far[1] - a.ac_near[1]) / (a.ac_far[0] - a.ac_near[0])
    ac = a.ac_station + a.ac_far[1] + slope * (np.maximum(x, a.ac_near[0]) - a.ac_far[0])
    dc = a.dc_station + a.dc_cable[1] * x / a.dc_cable[0]
    ref = a.ac_station + a.ac_far[1]
    grid = ref + a.distance_slope * (np.where(x <= a.dc_from, ac, dc) - ref)
    return a.turbine + a.development + a.array + ground + grid


def lcoe(a: Assumptions, cost, cf, rate: float) -> np.ndarray:
    e = np.asarray(cf) * 8766
    return (np.asarray(cost) * 1e6 * annuity(rate, a.life) + a.fixed_om) / e + a.variable_om


def investor(a: Assumptions, cost, cf, rate: float = 0.07) -> np.ndarray:
    """Net present value, million EUR per MW, market income only."""
    e = np.asarray(cf) * 8766
    return (e * (a.price_2025 / a.deflator - a.variable_om) - a.fixed_om) / annuity(rate, a.life) / 1e6 - np.asarray(cost)


def fishing_loss(a: Assumptions, effort_per_km2) -> np.ndarray:
    """EUR per MW and year if all bottom trawling inside the farm is lost and not moved elsewhere (upper bound)."""
    return np.asarray(effort_per_km2) / a.density * a.fish_value


def society(a: Assumptions, cost, cf, rate: float = 0.03, effort_per_km2=0.0) -> np.ndarray:
    e = np.asarray(cf) * 8766
    outside = a.displaced * (a.climate_2025 - a.ets_2025) / a.deflator
    return (e * (a.price_2025 / a.deflator - a.variable_om + outside) - a.fixed_om - fishing_loss(a, effort_per_km2)) / annuity(rate, a.life) / 1e6 - np.asarray(cost)
