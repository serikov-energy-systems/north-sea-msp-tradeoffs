import geopandas as gpd
import numpy as np
import pytest
from shapely import box

from seatradeoffs import economy as E, grid as G, mcda as M, wind as W


def layer(*b):
    return gpd.GeoDataFrame({"amount": [1.0] * len(b)}, geometry=[box(*k) for k in b], crs=G.CRS)


GRID = layer((0, 0, 1e4, 1e4), (1e4, 0, 2e4, 1e4))


def test_overlapping_polygons_count_once():
    s = G.share(GRID, layer((0, 0, 5e3, 1e4), (2e3, 0, 5e3, 1e4), (4e3, 0, 1.2e4, 1e4)))
    np.testing.assert_allclose(s, [1.0, 0.2])


def test_amounts_are_kept_when_moved_to_cells():
    t = G.transfer(GRID, layer((5e3, 2e3, 1.5e4, 4e3), (0, 0, 1e3, 1e3)), "amount")
    np.testing.assert_allclose(t, [1.5, 0.5])


def test_npv_and_lcoe_agree_with_a_calculation_by_hand():
    a = E.Assumptions(life=2, fixed_om=10_000, variable_om=2, deflator=1, price_2025=60, ets_2025=70, climate_2025=170, displaced=.5, fish_value=100, density=5)
    # 4383 MWh a year; two payments at 10% are worth 1.735537
    pv = 1 / 1.1 + 1 / 1.21
    assert float(E.investor(a, .4, .5, .10)) == pytest.approx((4383 * 58 - 10_000) * pv / 1e6 - .4)
    assert float(E.lcoe(a, .4, .5, .10)) == pytest.approx((400_000 / pv + 10_000) / 4383 + 2)
    # society: 50 EUR/MWh climate cost above the ETS price, minus 10 / 5 * 100 = 200 EUR lost fishing income
    assert float(E.society(a, .4, .5, .10, 10.0)) == pytest.approx((4383 * 108 - 10_000 - 200) * pv / 1e6 - .4)


def test_climate_benefit_is_only_the_part_above_the_ets_price():
    a = E.Assumptions(climate_2025=80.0, ets_2025=80.0, displaced=.9)
    b = E.Assumptions(climate_2025=80.0, ets_2025=80.0, displaced=0)
    assert float(E.society(a, 2, .5)) == pytest.approx(float(E.society(b, 2, .5)))


def test_reference_plant_costs_what_the_catalogue_says():
    a = E.Assumptions()
    assert float(E.capex(a, 30, 60)) == pytest.approx(2.3931, abs=.001)
    assert float(E.capex(a, 40, 175)) == pytest.approx(3.2220, abs=.001)
    d = E.capex(a, np.arange(0, 200, 5), 60)
    assert (np.diff(d) >= 0).all() and (np.diff(E.capex(a, 30, np.arange(0, 300, 5))) >= 0).all()


@pytest.mark.parametrize("method", [M.weighted_sum, M.topsis])
def test_a_cell_that_is_best_everywhere_is_always_first(method):
    x = np.random.default_rng(0).random((50, 4)); x[7] = [2, -1, -1, 2]
    s = method(M.normalise(x, np.array([1, -1, -1, 1])), M.weights(500))
    assert (s.argmax(0) == 7).all()


def test_frequency_counts_the_best_tenth():
    f = M.frequency(np.arange(40.0)[:, None] * np.ones((1, 9)))
    assert f.sum() == 4 and (f[-4:] == 1).all()


def test_power_curve_is_between_zero_and_one_and_stops_in_a_storm():
    p = W.curve(np.linspace(0, 40, 200))
    assert p.min() >= 0 and p.max() <= 1 + 1e-9 and W.curve(np.array([15.0]))[0] > .99 and W.curve(np.array([35.0]))[0] < .01


def test_rules_are_nested_where_they_should_be():
    f = G.RAW.parents[0] / "rules.csv"
    if not f.exists():
        pytest.skip("grid not built")
    import pandas as pd
    r = pd.read_csv(f)
    assert (r.r1 >= r.r2 - 1e-9).all() and (r.r1 >= r.r3 - 1e-9).all() and r[["r1", "r2", "r3"]].min().min() >= 0 and r.r1.max() <= 1
