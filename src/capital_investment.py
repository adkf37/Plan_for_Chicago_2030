"""Discrete Chicago rail-deck investment search. Run with --help for inputs."""

import argparse
from dataclasses import asdict, dataclass
import json
from math import isfinite
from pathlib import Path

from src.config import CAPITAL_BENCHMARKS, CAPITAL_SITE_DATA, SOLDIER_FIELD_BOUNDARIES
from src.rail_deck_economics import Government, Project, evaluate

M = 1_000_000
ACRES = list(range(5, 51, 5))
FAR = list(range(2, 13))
ACCESS = list(range(0, 1001, 50))


@dataclass(frozen=True)
class Design:
    acres: int = 20
    far: int = 6
    access: int = 400  # $m beyond required deck

    def __post_init__(self):
        if self.acres not in ACRES or self.far not in FAR or self.access not in ACCESS:
            raise ValueError("Design outside search grid")


@dataclass(frozen=True)
class Assumptions:
    value: float  # completed property value per gross building sf
    cost: float = 387
    margin: float = 15  # percent
    deck: float = 60  # $m per acre
    benefits: float = 80  # $m/year at reference scale
    rate: float = 3  # percent
    years: int = 30
    maintenance: float = 1  # percent of infrastructure per year
    opportunity: float = 0  # $m per acre
    budget: float = 2500  # $m infrastructure only
    max_acres: int = 35
    max_far: int = 10

    def __post_init__(self):
        if any(
            isinstance(v, bool) or not isfinite(v) or v < 0
            for v in asdict(self).values()
        ):
            raise ValueError("Use finite, nonnegative inputs")
        if self.max_acres not in ACRES or self.max_far not in FAR:
            raise ValueError("Limits must fall on the design grid")
        if type(self.years) is not int or self.years < 1:
            raise ValueError("Use a positive integer horizon")


def infrastructure(d, a):
    return d.acres * a.deck + d.access


def vertical_cost(far, a):
    return a.cost + 3 * max(0, far - 6) ** 2


def screen(d: Design, a: Assumptions):
    """Adapt a design to the original model. Report money in millions of dollars."""
    area = d.acres * 43560 * d.far
    capital = infrastructure(d, a)
    cost = vertical_cost(d.far, a)
    benefits = (
        a.benefits * (2 * d.acres / (35 + d.acres)) * (2 * d.access / (500 + d.access))
    )
    # Carry a direct comparable value through the NOI / cap identity. No tax
    # addback or unsupported fiscal forecasts from the illustrative scenario.
    cap = Project.cap_rate
    project = Project(
        acres=d.acres,
        buildable_sf=area,
        deck_cost=capital * M,
        vertical_cost_per_sf=cost,
        noi_per_sf=a.value * cap,
        cap_rate=cap,
        developer_margin=a.margin / 100,
        annual_tif=0,
        social_rate=a.rate / 100,
        social_years=a.years,
        city=Government(0, 0, area * 2, capital * M * a.maintenance / 100),
        state=Government(0, 0),
        federal=Government(0, 0),
        annual_property_tax_in_noi=0,
        alternative_development_surplus=0,
        existing_rights_opportunity_cost=d.acres * a.opportunity * M,
        daily_affected_trips=0,
        affected_annual_value_added=0,
        annual_other_external_benefits=benefits * M,
    )
    result = evaluate(project)
    social = result["social"]
    return {
        **asdict(d),
        "area": area,
        "capital": capital,
        "residual": result["developer"]["residual_land_value"] / M,
        "gap": result["funding"]["gap_before_tif"] / M,
        "surplus": social["development_surplus_used"] / M,
        "operations": social["pv_public_operating_cost"] / M,
        "benefit_pv": social["pv_external_benefits"] / M,
        "npv": social["npv"] / M,
    }


def optimize(a: Assumptions):
    """Exhaust the feasible grid. Keep the best construction option even if it loses."""
    frontier = []
    count = 0
    break_even = None
    for acres in ACRES:
        if acres > a.max_acres:
            break
        candidates = []
        for far in FAR:
            if far > a.max_far:
                break
            for access in ACCESS:
                d = Design(acres, far, access)
                if infrastructure(d, a) > a.budget:
                    break
                candidate = screen(d, a)
                candidates.append(candidate)
                # NPV is affine in completed value with slope equal to floor area.
                price = max(0, a.value - candidate["npv"] * M / candidate["area"])
                if break_even is None or price < break_even["value"]:
                    break_even = {**asdict(d), "value": price}
        if candidates:
            count += len(candidates)
            frontier.append(max(candidates, key=lambda c: c["npv"]))
    best = max(frontier, key=lambda c: c["npv"], default=None)
    return {
        "count": count,
        "frontier": frontier,
        "best_build": best,
        "break_even": break_even,
        "choice": best
        if best and best["npv"] > 0
        else {"acres": 0, "far": 0, "access": 0, "capital": 0, "npv": 0},
    }


def footprints():
    features = json.loads(SOLDIER_FIELD_BOUNDARIES.read_bytes())["features"]
    areas = {f["properties"]["id"]: f["properties"]["gross_acres"] for f in features}
    return {
        "Waldron Deck": areas["waldron"],
        "South Lot": areas["south_lot"],
        "Soldier Field stadium": areas["stadium"],
        "ONE Central study site": 34,
    }


def site_bids(d, a, data):
    """Hold FAR and construction assumptions fixed across Near South Side footprints."""
    values = data["markets"]["Near South Side"]
    return {
        name: {
            key: acres
            * 43560
            * d.far
            / M
            * (values[key] / (1 + a.margin / 100) - vertical_cost(d.far, a))
            for key in ("low", "value", "high")
        }
        for name, acres in data["footprints"].items()
    }


def site_data():
    markets = json.loads(CAPITAL_BENCHMARKS.read_bytes())
    defaults = Assumptions(next(iter(markets.values()))["value"])
    return {
        "markets": markets,
        "illustration": asdict(Project()),
        "footprints": footprints(),
        "defaults": asdict(defaults),
        "design": asdict(Design()),
        "acres": ACRES,
        "far": FAR,
        "access": ACCESS,
    }


def site_script():
    return "const capitalData = " + json.dumps(site_data(), indent=2) + ";\n"


def main():
    data = site_data()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--market", choices=data["markets"])
    parser.add_argument("--scenario", type=Path, help="Replay a calculator JSON export")
    parser.add_argument(
        "--export", action="store_true", help="Refresh the static website inputs"
    )
    for field, default in data["defaults"].items():
        parser.add_argument(
            "--" + field.replace("_", "-"),
            type=type(default) if field in ("years", "max_acres", "max_far") else float,
        )
    args = vars(parser.parse_args())
    if args.pop("export"):
        CAPITAL_SITE_DATA.parent.mkdir(parents=True, exist_ok=True)
        CAPITAL_SITE_DATA.write_text(site_script(), encoding="utf-8")
        return
    market = args.pop("market")
    scenario = args.pop("scenario")
    saved = {}
    design = Design()
    if scenario:
        report = json.loads(scenario.read_bytes())
        if market and market != report["market"]:
            parser.error("A saved scenario already selects its market")
        market = report["market"]
        if market not in data["markets"]:
            parser.error("Unknown market in scenario")
        saved = report["inputs"]
        design = Design(**{k: report["manual"][k] for k in asdict(design)})
    for name, values in data["markets"].items():
        if market and market != name:
            continue
        inputs = {
            **data["defaults"],
            "value": values["value"],
            **saved,
            **{k: v for k, v in args.items() if v is not None},
        }
        a = Assumptions(**inputs)
        print(
            json.dumps(
                {
                    "market": name,
                    "inputs": inputs,
                    "manual": screen(design, a),
                    "near_south_bids": site_bids(design, a, data),
                    **optimize(a),
                }
            )
        )


if __name__ == "__main__":
    main()
