from dataclasses import replace

import pytest

from src.rail_deck_economics import Project, annuity_factor, evaluate


def test_baseline():
    r = evaluate(Project())
    assert r["scale"]["total_resource_capex"] == 8e9
    assert r["developer"]["residual_land_value"] == pytest.approx(824110672, rel=1e-6)
    assert r["developer"]["break_even_noi_per_sf"] == pytest.approx(50.6)
    assert r["funding"]["gap_after_tif"] == pytest.approx(897.7e6, rel=0.002)
    assert r["fiscal"]["combined_npv"] == pytest.approx(226e6, rel=0.01)
    assert r["social"]["annual_time_benefit"] == 50e6
    assert r["social"]["annual_agglomeration_benefit"] == 20e6
    assert r["social"]["npv"] == pytest.approx(166e6, rel=0.01)
    assert r["social"]["required_minutes_if_time_only"] == pytest.approx(7.15, rel=0.01)


def test_break_even_and_tif_not_double_counted():
    p = Project()
    r = evaluate(p)
    assert evaluate(replace(p, noi_per_sf=r["developer"]["break_even_noi_per_sf"]))[
        "funding"]["gap_before_tif"] == pytest.approx(0, abs=1e-5)
    assert evaluate(replace(p, annual_tif=0))["fiscal"] == r["fiscal"]
    assert evaluate(replace(p, annual_tif=0))["social"] == r["social"]
    assert evaluate(replace(p, deck_cost=r["social"]["max_deck_cost_social"]))[
        "social"]["npv"] == pytest.approx(0, abs=1e-5)


def test_negative_residual_and_unfunded_capital():
    p = replace(Project(), noi_per_sf=30, deck_cost=3e9)
    r = evaluate(p)
    assert r["developer"]["land_sale_proceeds"] == 0
    assert r["developer"]["vertical_subsidy_required"] > 0
    assert r["funding"]["unallocated_deck_capital"] == 500e6
    assert r["fiscal"]["combined_npv_if_unallocated_capital_funded"] == pytest.approx(
        r["fiscal"]["combined_npv"] - 500e6
    )


def test_zero_rate_and_invalid_inputs():
    assert annuity_factor(0, 30) == 30
    for p in [replace(Project(), cap_rate=0), replace(Project(), annual_tif=100e6),
              replace(Project(), social_years=0), replace(Project(), buildable_sf=0)]:
        with pytest.raises(ValueError):
            evaluate(p)


def test_override_and_no_trips():
    r = evaluate(replace(Project(), development_surplus_override=0, daily_affected_trips=0))
    assert r["social"]["development_surplus_used"] == 0
    assert r["social"]["annual_time_benefit"] == 0
    assert r["social"]["required_minutes_if_time_only"] is None
