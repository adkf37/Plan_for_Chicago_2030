"""Opening-date screening model for rail decks and other manufactured urban land.

All money is in constant dollars (not millions), rates are fractions, and
annual flows occur at year-end. See docs/rail_deck_economics.md for equations.
This is not a phased construction DCF or a forecast of ONE Central.
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path


def annuity_factor(rate: float, years: int) -> float:
    """Present value of one dollar per year for a finite horizon."""
    if not math.isfinite(rate) or rate < 0 or type(years) is not int or years <= 0:
        raise ValueError("Use a finite nonnegative rate and positive integer years")
    return years if rate == 0 else -math.expm1(-years * math.log1p(rate)) / rate


@dataclass(frozen=True)
class Government:
    """Taxes must be incremental to the no-project alternative, net of displacement."""

    capital_contribution: float
    annual_incremental_tax: float
    annual_service_cost: float = 0
    annual_maintenance: float = 0


@dataclass(frozen=True)
class Project:
    acres: float = 35
    buildable_sf: float = 10_000_000
    deck_cost: float = 2_500_000_000
    vertical_cost_per_sf: float = 550
    noi_per_sf: float = 40
    cap_rate: float = 0.055
    developer_margin: float = 0.15  # profit on total private cost, not revenue
    annual_tif: float = 45_000_000  # subset of city incremental taxes
    tif_years: int = 30
    fiscal_years: int = 30
    fiscal_rate: float = 0.04
    social_years: int = 30
    social_rate: float = 0.03
    city: Government = field(
        default_factory=lambda: Government(750e6, 95e6, 20e6, 20e6)
    )
    state: Government = field(default_factory=lambda: Government(1.25e9, 35e6))
    federal: Government = field(default_factory=lambda: Government(500e6, 20e6))
    annual_property_tax_in_noi: float = 50e6
    alternative_development_surplus: float = 800e6
    existing_rights_opportunity_cost: float = 0
    daily_affected_trips: float = 100_000
    minutes_saved: float = 5
    value_of_time_per_hour: float = 20
    equivalent_days_per_year: float = 300
    affected_annual_value_added: float = 10e9
    agglomeration_elasticity: float = 0.04
    effective_density_change: float = 0.05
    annual_other_external_benefits: float = 10e6
    # Optional independent estimate of incremental development surplus, before
    # deck and public operating costs. Replaces the market-value proxy entirely.
    development_surplus_override: float | None = None


def validate(p: Project) -> None:
    signed = {
        "minutes_saved", "effective_density_change", "annual_other_external_benefits",
        "development_surplus_override",
    }
    for key, value in asdict(p).items():
        if isinstance(value, dict):
            for name, amount in value.items():
                if not math.isfinite(amount):
                    raise ValueError(f"{key}.{name} must be finite")
                if name != "annual_incremental_tax" and amount < 0:
                    raise ValueError(f"{key}.{name} must be nonnegative")
        elif value is not None:
            if not math.isfinite(value) or (key not in signed and value < 0):
                raise ValueError(f"Invalid {key}: {value}")
    if min(p.acres, p.buildable_sf, p.cap_rate) <= 0:
        raise ValueError("Acres, buildable floor area and cap rate must be positive")
    if p.effective_density_change <= -1:
        raise ValueError("Effective density change must exceed -100%")
    if p.annual_tif > max(0, p.city.annual_incremental_tax):
        raise ValueError("TIF cannot exceed positive incremental city tax receipts")
    if p.tif_years > p.fiscal_years:
        raise ValueError("TIF horizon cannot exceed fiscal horizon")
    annuity_factor(p.fiscal_rate, p.tif_years)
    annuity_factor(p.fiscal_rate, p.fiscal_years)
    annuity_factor(p.social_rate, p.social_years)


def evaluate(p: Project) -> dict:
    """Return private, funding, government and social ledgers without adding them."""
    validate(p)
    af_f = annuity_factor(p.fiscal_rate, p.fiscal_years)
    af_t = annuity_factor(p.fiscal_rate, p.tif_years)
    af_s = annuity_factor(p.social_rate, p.social_years)
    vertical = p.buildable_sf * p.vertical_cost_per_sf
    noi = p.buildable_sf * p.noi_per_sf
    value = noi / p.cap_rate
    residual = value / (1 + p.developer_margin) - vertical
    # A negative residual is the subsidy needed to meet the developer hurdle,
    # not negative market land-sale proceeds. Signed payment is from developer
    # to public landowner; assume city is the landowner in this illustration.
    profit = value - vertical - residual
    tif_pv = p.annual_tif * af_t
    gap = p.deck_cost - residual
    governments = {"city": p.city, "state": p.state, "federal": p.federal}
    fiscal = {}
    for name, gov in governments.items():
        land_payment = residual if name == "city" else 0
        net_annual = gov.annual_incremental_tax - gov.annual_service_cost - gov.annual_maintenance
        fiscal[name] = {
            **asdict(gov),
            "land_payment": land_payment,
            "net_annual": net_annual,
            "pv_net_annual": net_annual * af_f,
            "npv": land_payment - gov.capital_contribution + net_annual * af_f,
        }
    contributions = sum(g.capital_contribution for g in governments.values())
    fiscal_total = sum(g["npv"] for g in fiscal.values())
    # Fiscal results only cover the full deck if capital contributions sum to its cost.
    # TIF is earmarking, not a second revenue stream or extra capital contribution.
    operating = sum(g.annual_service_cost + g.annual_maintenance for g in governments.values())
    tax_addback = p.annual_property_tax_in_noi / p.cap_rate
    proxy = (
        value + tax_addback - vertical - p.alternative_development_surplus
        - p.existing_rights_opportunity_cost
    )
    surplus = proxy if p.development_surplus_override is None else p.development_surplus_override
    time_per_minute = (
        p.daily_affected_trips * p.value_of_time_per_hour * p.equivalent_days_per_year / 60
    )
    time = time_per_minute * p.minutes_saved
    agglomeration = (
        p.affected_annual_value_added * p.agglomeration_elasticity * p.effective_density_change
    )
    external = time + agglomeration + p.annual_other_external_benefits
    social_before = surplus - p.deck_cost - operating * af_s
    required_external = max(0, -social_before / af_s)
    required_time = max(0, -social_before / af_s - agglomeration - p.annual_other_external_benefits)
    return {
        "scale": {
            "gross_far": p.buildable_sf / (p.acres * 43_560),
            "total_resource_capex": vertical + p.deck_cost,
            "deck_cost_per_buildable_sf": p.deck_cost / p.buildable_sf,
            "deck_cost_per_acre": p.deck_cost / p.acres,
        },
        "developer": {
            "vertical_cost": vertical,
            "annual_noi": noi,
            "completed_value": value,
            "residual_land_value": residual,
            "profit_at_residual_bid": profit,
            "land_sale_proceeds": max(0, residual),
            "vertical_subsidy_required": max(0, -residual),
            "residual_per_acre": residual / p.acres,
            "break_even_noi_per_sf": (
                p.cap_rate * (1 + p.developer_margin)
                * (p.vertical_cost_per_sf + p.deck_cost / p.buildable_sf)
            ),
            "max_deck_cost_private": residual,
        },
        "funding": {
            "gap_before_tif": gap,
            "tif_pv": tif_pv,
            "gap_after_tif": gap - tif_pv,
            "required_annual_tif": max(0, gap / af_t),
            "max_deck_cost_land_plus_tif": residual + tif_pv,
            "capital_contributions": contributions,
            "unallocated_deck_capital": p.deck_cost - contributions,
        },
        "fiscal": {
            **fiscal,
            "combined_npv": fiscal_total,
            "combined_npv_if_unallocated_capital_funded": (
                fiscal_total - (p.deck_cost - contributions)
            ),
        },
        "social": {
            "property_tax_addback_proxy": tax_addback,
            "development_surplus_proxy": proxy,
            "development_surplus_used": surplus,
            "annual_public_operating_cost": operating,
            "pv_public_operating_cost": operating * af_s,
            "npv_before_external_benefits": social_before,
            "annual_time_benefit": time,
            "annual_agglomeration_benefit": agglomeration,
            "annual_other_external_benefits": p.annual_other_external_benefits,
            "annual_external_benefits": external,
            "pv_external_benefits": external * af_s,
            "npv": social_before + external * af_s,
            "required_annual_external_benefits": required_external,
            "required_minutes_if_time_only": (
                required_external / time_per_minute if time_per_minute else
                (0 if required_external == 0 else None)
            ),
            "required_minutes_with_other_benefits": (
                required_time / time_per_minute if time_per_minute else
                (0 if required_time == 0 else None)
            ),
            "max_deck_cost_social": surplus + (external - operating) * af_s,
        },
    }


def load_project(path: Path | None = None) -> Project:
    """Load JSON overrides; omitted values retain the illustrative defaults."""
    if path is None:
        return Project()
    data = json.loads(path.read_text(encoding="utf-8"))
    default = Project()
    for name in ("city", "state", "federal"):
        if name in data:
            data[name] = Government(**{**asdict(getattr(default, name)), **data[name]})
    return Project(**data)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", type=Path, help="JSON assumptions overriding defaults")
    parser.add_argument("--output", type=Path, help="Write full inputs and results as JSON")
    parser.add_argument("--write-example", type=Path, help="Write editable baseline JSON and exit")
    args = parser.parse_args()
    if args.write_example:
        args.write_example.parent.mkdir(parents=True, exist_ok=True)
        args.write_example.write_text(json.dumps(asdict(Project()), indent=2) + "\n", encoding="utf-8")
        return
    project = load_project(args.scenario)
    result = json.dumps({"inputs": asdict(project), "results": evaluate(project)}, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result + "\n", encoding="utf-8")
    else:
        print(result)


if __name__ == "__main__":
    main()
