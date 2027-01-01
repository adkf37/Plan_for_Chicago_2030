"""Rebuild Chicago multifamily benchmarks from Cook County assessment snapshots."""

import argparse
from collections import Counter
import json
import math
from statistics import median, quantiles

import pandas as pd
import requests

from src.config import (
    CAPITAL_BENCHMARKS,
    CAPITAL_BUILDINGS,
    COMMERCIAL_VALUATION_URL,
    RAW_ASSESSMENT_CSV,
    RAW_PARCEL_UNIVERSE_CSV,
    SOLDIER_FIELD_ASSUMPTIONS,
)

AREAS = ("Near South Side", "Loop", "Near West Side", "Near North Side")
QUERY = {
    "$select": "keypin,pins,year,sheet,tot_units,bldgsf,gross_building_area,"
    "yearbuilt,caprate,noi,finalmarketvalue,property_type_use",
    "$where": "year='2024' AND sheet like '%Multifamily%' AND tot_units>=50",
    "$limit": 20000,
    "$order": "keypin",
}


def pins(row):
    return tuple(p.strip().replace("-", "") for p in row["pins"].split(","))


def lookup(path, keys, year, columns):
    chunks = pd.read_csv(
        path,
        usecols=["pin", "tax_year", *columns],
        dtype=str,
        chunksize=100_000,
        keep_default_na=False,
    )
    with chunks:
        frame = pd.concat(c[c.pin.isin(keys) & (c.tax_year == year)] for c in chunks)
    return frame.set_index("pin", verify_integrity=True).to_dict("index")


def summarize(buildings, board, geography, levels):
    """Keep whole buildings. One observation per property, including multi-PIN sites."""
    counts = Counter(p for row in buildings for p in pins(row))
    samples = {name: [] for name in AREAS}
    for row in buildings:
        group = pins(row)
        kind = row.get("property_type_use", "").lower()
        if (
            row["year"] != "2024"
            or not 2000 <= float(row.get("yearbuilt", 0)) <= 2021
            or float(row["tot_units"]) < 50
            or "rise" not in kind
            or "low" in kind
            or row["keypin"].replace("-", "") not in group
        ):
            continue
        if any(counts[p] != 1 or p not in board or p not in geography for p in group):
            continue
        areas = {geography[p]["chicago_community_area_name"].title() for p in group}
        if len(areas) != 1 or not areas.issubset(samples):
            continue
        parcels = [board[p] for p in group]
        if any(p["class"] not in levels or not p["board_tot"] for p in parcels):
            continue
        market = sum(float(p["board_tot"]) / levels[p["class"]] for p in parcels)
        sf, value = float(row.get("bldgsf", 0)), float(row.get("finalmarketvalue", 0))
        if not all(math.isfinite(v) and v > 0 for v in (market, sf, value)):
            continue
        samples[areas.pop()].append((market / sf, value / sf, len(group)))

    result = {}
    for area, sample in samples.items():
        if len(sample) < 5:
            raise ValueError(f"Insufficient matches for {area}: {len(sample)}")
        prior, current, sizes = zip(*sample)
        q1, mid, q3 = quantiles(current, n=4, method="inclusive")
        result[area] = dict(
            buildings=len(sample),
            pins=sum(sizes),
            board_2023=round(median(prior), 2),
            low=round(q1, 2),
            value=round(mid, 2),
            high=round(q3, 2),
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    if args.refresh or not CAPITAL_BUILDINGS.exists():
        response = requests.get(COMMERCIAL_VALUATION_URL, params=QUERY, timeout=90)
        response.raise_for_status()
        if len(response.json()) >= QUERY["$limit"]:
            raise ValueError("Truncated commercial data. Paginate before continuing.")
        CAPITAL_BUILDINGS.parent.mkdir(parents=True, exist_ok=True)
        CAPITAL_BUILDINGS.write_bytes(response.content)
    rows = json.loads(CAPITAL_BUILDINGS.read_bytes())
    keys = {p for row in rows for p in pins(row)}
    board = lookup(RAW_ASSESSMENT_CSV, keys, "2023", ["class", "board_tot"])
    geography = lookup(
        RAW_PARCEL_UNIVERSE_CSV, keys, "2024", ["chicago_community_area_name"]
    )
    levels = json.loads(SOLDIER_FIELD_ASSUMPTIONS.read_bytes())["standard_levels"]
    results = summarize(rows, board, geography, levels)
    CAPITAL_BENCHMARKS.write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8"
    )
    print(results)


if __name__ == "__main__":
    main()
