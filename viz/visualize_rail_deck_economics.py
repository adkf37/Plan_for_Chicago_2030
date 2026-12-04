"""Reproduce rail-deck economics diagrams from the same model and assumptions."""
from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from src.config import VISUALIZATIONS_DIR
from src.rail_deck_economics import Project, evaluate, load_project

B = 1e9
M = 1e6
BLUE = "#245b86"
GREEN = "#23816d"
RED = "#b44d42"
GRAY = "#697785"


def save(fig, path: Path) -> None:
    fig.savefig(path, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def waterfall(ax, labels, changes, total, ylabel):
    """Draw signed contributions followed by their total."""
    running = 0.0
    for i, change in enumerate(changes):
        end = running + change
        ax.bar(i, abs(change), bottom=min(running, end), color=GREEN if change >= 0 else RED)
        ax.annotate(f"{change:+.2f}", (i, end), xytext=(0, 5 if change >= 0 else -12),
                    textcoords="offset points", ha="center", fontsize=9)
        ax.plot([i + 0.4, i + 0.6], [end, end], color=GRAY, linewidth=0.8)
        running = end
    ax.bar(len(changes), total, color=BLUE if total >= 0 else RED)
    ax.annotate(f"{total:+.2f}", (len(changes), total),
                xytext=(0, 5 if total >= 0 else -12), textcoords="offset points",
                ha="center", fontsize=9)
    ax.set_xticks(range(len(labels)), labels, fontsize=9)
    ax.axhline(0, color=GRAY, linewidth=0.8)
    ax.set_ylabel(ylabel)
    ax.margins(y=0.18)


def plot_funding(p: Project, result: dict, out: Path) -> None:
    d, f = result["developer"], result["funding"]
    fig, ax = plt.subplots(figsize=(9, 5))
    waterfall(ax, ["Land payment", "TIF PV", "Deck cost", "Net funding"],
              [d["residual_land_value"] / B, f["tif_pv"] / B, -p.deck_cost / B],
              -f["gap_after_tif"] / B, "Constant dollars ($bn)")
    ax.set_title("Can land value and tax increment finance the platform?", loc="left")
    ax.text(0, -0.18, "TIF is earmarked city revenue, not additional economic value.",
            transform=ax.transAxes, fontsize=9, color=GRAY)
    save(fig, out / "01_deck_funding.png")


def plot_residual(p: Project, result: dict, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(9, 5))
    threshold = result["developer"]["break_even_noi_per_sf"]
    high = max(60, p.noi_per_sf * 1.5, threshold * 1.2)
    noi = np.linspace(0, high, 151)
    for cap in sorted({p.cap_rate * 0.8, p.cap_rate, p.cap_rate * 1.2}):
        residual = [
            evaluate(replace(p, noi_per_sf=float(n), cap_rate=cap))["developer"][
                "residual_land_value"
            ] / B for n in noi
        ]
        ax.plot(noi, residual, label=f"{cap:.1%} cap rate",
                linewidth=2.5 if cap == p.cap_rate else 1.3)
    ax.axhline(p.deck_cost / B, color=RED, linestyle="--", label="Deck cost")
    ax.axhline(0, color=GRAY, linewidth=0.8)
    ax.scatter([p.noi_per_sf], [result["developer"]["residual_land_value"] / B],
               color=BLUE, zorder=5, label="Scenario")
    ax.axvline(threshold, color=GRAY, linestyle=":", label=f"Break-even NOI: ${threshold:.2f}")
    ax.set(xlabel="Stabilized annual NOI ($/buildable sf)", ylabel="Residual land value ($bn)")
    ax.set_title("Land value versus the cost of creating land", loc="left")
    ax.legend(frameon=False, fontsize=9)
    save(fig, out / "02_residual_land_value.png")


def plot_fiscal(result: dict, out: Path) -> None:
    f = result["fiscal"]
    labels = ["City", "State", "Federal", "Combined"]
    values = [f[k]["npv"] / B for k in ("city", "state", "federal")]
    values.append(f["combined_npv"] / B)
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.bar(labels, values, color=[GREEN if v >= 0 else RED for v in values])
    for i, v in enumerate(values):
        ax.annotate(f"{v:+.2f}", (i, v), xytext=(0, 5 if v >= 0 else -13),
                    textcoords="offset points", ha="center")
    ax.axhline(0, color=GRAY, linewidth=0.8)
    ax.set_ylabel("Fiscal NPV ($bn)")
    ax.set_title("Who pays and who receives the fiscal return?", loc="left")
    ax.margins(y=0.2)
    save(fig, out / "03_fiscal_npv.png")


def plot_social(p: Project, result: dict, out: Path) -> None:
    s = result["social"]
    fig, ax = plt.subplots(figsize=(10, 5))
    waterfall(ax, ["Development\nsurplus", "Deck cost", "Public\noperations",
                   "External\nbenefits", "Social NPV"],
              [s["development_surplus_used"] / B, -p.deck_cost / B,
               -s["pv_public_operating_cost"] / B, s["pv_external_benefits"] / B],
              s["npv"] / B, "Social present value ($bn)")
    ax.set_title("Does the project create net social value?", loc="left")
    ax.text(0, -0.18, "Development surplus is a screening proxy unless independently supplied.",
            transform=ax.transAxes, fontsize=9, color=GRAY)
    save(fig, out / "04_social_npv.png")


def plot_sensitivity(p: Project, result: dict, out: Path) -> None:
    s = result["social"]
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(12, 5), layout="constrained")
    # External benefit/deck cost combinations, holding development surplus fixed.
    from src.rail_deck_economics import annuity_factor

    af = annuity_factor(p.social_rate, p.social_years)
    costs = np.linspace(0, max(1, p.deck_cost * 1.8, s["max_deck_cost_social"] * 1.3), 101)
    benefits = np.linspace(min(0, s["annual_external_benefits"] * 1.2),
                           max(1, s["required_annual_external_benefits"] * 1.8,
                               s["annual_external_benefits"] * 1.5), 101)
    xx, yy = np.meshgrid(costs, benefits)
    z = (s["development_surplus_used"] - xx +
         (yy - s["annual_public_operating_cost"]) * af) / B
    limit = max(abs(z.min()), abs(z.max()), 0.01)
    image = ax.pcolormesh(xx / B, yy / M, z, cmap="RdBu", vmin=-limit, vmax=limit,
                          shading="auto")
    if z.min() < 0 < z.max():
        ax.contour(xx / B, yy / M, z, levels=[0], colors="black", linewidths=1.5)
    ax.scatter(p.deck_cost / B, s["annual_external_benefits"] / M,
               color="black", marker="x", s=60, label="Scenario")
    ax.set(xlabel="Deck cost ($bn)", ylabel="Annual external benefits ($m)",
           title="Social NPV break-even frontier")
    ax.legend(frameon=False)
    fig.colorbar(image, ax=ax, label="Social NPV ($bn)")
    trips = np.linspace(max(1, p.daily_affected_trips / 10),
                        max(10, p.daily_affected_trips * 3, 200_000), 200)
    factor = trips * p.value_of_time_per_hour * p.equivalent_days_per_year / 60
    if p.value_of_time_per_hour > 0 and p.equivalent_days_per_year > 0:
        for key, label in [
            ("required_annual_external_benefits", "Time savings alone"),
        ]:
            bx.plot(trips / 1000, s[key] / factor, label=label, color=BLUE)
        remaining = max(0, -s["npv_before_external_benefits"] / af -
                        s["annual_agglomeration_benefit"] - s["annual_other_external_benefits"])
        bx.plot(trips / 1000, remaining / factor, label="With other benefits", color=GREEN)
    else:
        bx.text(0.5, 0.5, "No positive value of time or service days",
                ha="center", transform=bx.transAxes)
    bx.scatter(p.daily_affected_trips / 1000, p.minutes_saved, marker="x", color="black",
               label="Scenario")
    bx.set(xlabel="Affected daily trips (thousands)", ylabel="Minutes saved per trip",
           title="Required travel-time savings")
    bx.legend(frameon=False, fontsize=9)
    save(fig, out / "05_break_even_frontiers.png")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", type=Path)
    parser.add_argument("--output-dir", type=Path, default=VISUALIZATIONS_DIR / "rail_deck")
    args = parser.parse_args()
    p = load_project(args.scenario)
    result = evaluate(p)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    plot_funding(p, result, args.output_dir)
    plot_residual(p, result, args.output_dir)
    plot_fiscal(result, args.output_dir)
    plot_social(p, result, args.output_dir)
    plot_sensitivity(p, result, args.output_dir)
    print(f"Wrote five figures to {args.output_dir}")


if __name__ == "__main__":
    main()
