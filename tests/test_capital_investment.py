"""Coverage for comparable selection, optimization and the static site engine."""

from dataclasses import asdict, replace
import json
import shutil
import subprocess

import pytest

from src import calibrate_capital as calibration
from src.capital_investment import (
    Assumptions,
    Design,
    optimize,
    screen,
    site_bids,
    site_data,
    site_script,
)
from src.config import CAPITAL_SITE_DATA, SITE_DIR


def test_aggregate_before_dividing_and_reject_incomplete_or_overlapping(monkeypatch):
    monkeypatch.setattr(calibration, "AREAS", ("Loop",))
    row = dict(
        year="2024",
        yearbuilt="2018",
        tot_units="100",
        bldgsf="100000",
        property_type_use="Multifamily-High Rise",
        finalmarketvalue="30000000",
    )
    rows = [dict(row, keypin=str(i), pins=f"{i}, {i + 10}") for i in range(8)]
    rows.append(rows[6].copy())
    board = {
        str(i): dict(board_tot="1000000", **{"class": "391" if i < 10 else "597"})
        for i in range(18)
    }
    geo = {k: {"chicago_community_area_name": "LOOP"} for k in board}
    del board["15"]
    geo["17"]["chicago_community_area_name"] = "OTHER"
    result = calibration.summarize(rows, board, geo, {"391": 0.10, "597": 0.25})["Loop"]
    assert result == dict(
        buildings=5, pins=10, board_2023=140, low=300, value=300, high=300
    )


def test_current_snapshot_and_static_site_in_sync():
    data = site_data()
    assert all(
        m["low"] <= m["value"] <= m["high"] and m["buildings"] >= 5
        for m in data["markets"].values()
    )
    assert CAPITAL_SITE_DATA.read_text(encoding="utf-8") == site_script()


def test_scenario_accounts_and_site_bids():
    a = Assumptions(value=500, margin=0, rate=0, opportunity=10)
    d = Design()
    r = screen(d, a)
    assert r["residual"] == pytest.approx((500 - 387) * 20 * 6 * 43560 / 1e6)
    assert r["gap"] == pytest.approx(r["capital"] - r["residual"])
    assert r["surplus"] == pytest.approx(r["residual"] - 200)
    assert r["npv"] == pytest.approx(
        r["surplus"] - r["capital"] - r["operations"] + r["benefit_pv"]
    )
    assert r["operations"] == pytest.approx(
        30 * (r["area"] * 2 / 1e6 + 0.01 * r["capital"])
    )
    assert screen(d, replace(a, margin=30))["npv"] == r["npv"]
    data = site_data()
    bids = site_bids(d, a, data)
    sample = data["markets"]["Near South Side"]
    for site, values in bids.items():
        assert values["value"] == pytest.approx(
            (sample["value"] - 387) * 43560 * 6 * data["footprints"][site] / 1e6
        )
        assert values["low"] <= values["value"] <= values["high"]


def test_zero_build_and_empty_search_are_distinct():
    result = optimize(Assumptions(value=250))
    assert result["count"] == 1161
    crossing = result["break_even"]
    assert crossing["value"] == pytest.approx(561.72878)
    assert optimize(Assumptions(value=561.72))["choice"]["acres"] == 0
    assert optimize(Assumptions(value=561.73))["choice"]["acres"] == 30
    assert result["best_build"]["npv"] < 0 == result["choice"]["npv"]
    result = optimize(Assumptions(value=1200, budget=299))
    assert result["count"] == 0 and result["best_build"] is None
    assert result["choice"]["acres"] == 0


def test_grid_max_and_limits():
    a = Assumptions(value=800, budget=800, max_acres=10, max_far=4)
    r = optimize(a)
    candidates = [
        screen(Design(acres, far, access), a)
        for acres in [5, 10]
        for far in range(2, 5)
        for access in range(0, 1001, 50)
        if acres * 60 + access <= 800
    ]
    assert r["count"] == len(candidates)
    assert r["choice"] == max(candidates, key=lambda c: c["npv"])
    assert r["choice"]["npv"] > 0


@pytest.mark.parametrize(
    "inputs",
    [
        {"years": 0},
        {"max_acres": 9},
        {"rate": -1},
        {"cost": float("nan")},
        {"budget": float("inf")},
    ],
)
def test_bad_assumptions(inputs):
    with pytest.raises(ValueError):
        Assumptions(value=500, **inputs)


@pytest.mark.skipif(
    not shutil.which("node"), reason="Node required for offline JS parity"
)
@pytest.mark.parametrize(
    "a",
    [
        Assumptions(253.76),
        Assumptions(720, rate=0),
        Assumptions(320, budget=0),
        Assumptions(
            510,
            deck=19,
            benefits=225,
            margin=20,
            years=42,
            rate=5.5,
            maintenance=2,
            opportunity=6,
        ),
    ],
)
def test_browser_parity(a):
    script = """
      const {screenDesign, optimizeDesigns} = require('./js/capital-model.js');
      const {data, d, a} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      console.log(JSON.stringify({manual: screenDesign(d,a), ...optimizeDesigns(a,data)}));
    """
    d = Design(30, 9, 850)
    payload = json.dumps(dict(data=site_data(), d=asdict(d), a=asdict(a)))
    js = json.loads(
        subprocess.check_output(
            ["node", "-e", script], text=True, input=payload, cwd=SITE_DIR
        )
    )
    py = optimize(a)
    assert js["manual"] == pytest.approx(screen(d, a))
    assert js["count"] == py["count"]
    if py["break_even"] is not None:
        assert js["break_even"] == pytest.approx(py["break_even"])
    else:
        assert js["break_even"] is None
    assert js["choice"] == pytest.approx(py["choice"])
    for expected, actual in zip(py["frontier"], js["frontier"], strict=True):
        assert actual == pytest.approx(expected)
