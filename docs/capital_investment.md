# Chicago capital investment calculator

Open [investment.html](../site/investment.html) directly or follow Calculator
from the policy brief. The static page includes all required data. Change the
comparison area to load its 2024 median, or override the completed value.
The blue line holds the selected FAR and access spending fixed. The green
line shows the highest social net present value (NPV) available at each
feasible acreage. The origin represents no build. The sketch illustrates scale
and has no geographic or engineering meaning.

The linked [financing view](../site/rail-deck.html) is an independent
calculator for the original hypothetical rail-deck model. Use it to test
net operating income, capitalization rates, TIF, government contributions
and incremental benefits. Replay its exported inputs with
`python -m src.rail_deck_economics --scenario rail-deck.json`. Its fiscal
and travel assumptions do not carry into the Chicago optimization.

## Run and reproduce

```powershell
python -m src.capital_investment
python -m src.capital_investment --market "Near South Side" --budget 1800 --max-far 8
python -m src.capital_investment --market Loop --value 720 --benefits 100
python -m src.capital_investment --scenario chicago-investment.json
python -m pytest -q tests/test_capital_investment.py tests/test_rail_deck_economics.py
python -m scripts.check_capital_calculator
```

The first command emits one JSON object per market. The third is a high-value
sensitivity test. The fourth replays a browser export, with optional CLI
overrides. Python recomputes the results from inputs and design dimensions.
Monetary outputs use millions of constant 2024 dollars. Rates are percentages,
floor area is in square feet and unit prices are dollars per square foot.
Node enables the browser engine parity tests. The optional browser check uses
Playwright and Chromium to exercise desktop and mobile layouts, reset,
no-build and positive scenarios, and export replay.

## Calibration

The tracked [summary](../data/reference/capital_benchmarks.json) covers 124
properties representing 352 PINs. The two vintages serve different purposes.

1. Filter [Cook County commercial valuations](https://datacatalog.cookcountyil.gov/d/csik-bsws)
   to 2024 multifamily sheets, at least 50 units, mid- or high-rise including
   mixed use, built 2000–2021. The age cut aims to reduce incomplete lease-up.
2. Match every associated PIN to the local 2024 [parcel universe](https://datacatalog.cookcountyil.gov/d/nj4t-kc8j)
   and 2023 [assessed values](https://datacatalog.cookcountyil.gov/d/uzyt-m557)
   snapshots. Exclude overlapping or incomplete PIN groups, cross-area groups,
   unsupported assessment classes and nonpositive building areas or values.
3. Sum 2023 board totals divided by each PIN's [class level](../data/reference/soldier_field/valuation_assumptions.json).
   Divide by the associated building area. This is a historical cross-check.
   The 2024 input divides the assessor's final market value by the same
   building area. Use one observation per group and inclusive quartiles.
   Valuation stages differ, so the change between columns cannot establish appreciation.

| Area | Buildings | 2023 Board equivalent / ft² | 2024 median / ft² | 2024 middle half / ft² |
| --- | ---: | ---: | ---: | ---: |
| Near South Side | 9 | $173.92 | $253.76 | $194.64–272.96 |
| Loop | 29 | $200.72 | $280.46 | $220.11–346.76 |
| Near West Side | 33 | $188.35 | $238.65 | $180.69–254.09 |
| Near North Side | 53 | $203.57 | $291.90 | $253.11–334.72 |

The site examples apply Near South Side quartiles, the selected FAR, vertical
costs and profit margin to three [mapped footprints](../data/reference/soldier_field/boundaries.geojson)
and the roughly 34-acre [ONE Central study site](one-central-feasibility-study-2025.pdf#page=10).
They hold the use mix constant. The areas describe physical scale only. Bids
exclude clearance, infrastructure and acquisition. Negative bids indicate the
subsidy required to satisfy the developer hurdle. The sample is small and
existing stock may substantially understate new construction values. Quartiles
describe the sample distribution. They do not estimate forecast uncertainty.

To regenerate, provide both local CSV snapshots configured in `src/config.py`.
The first run caches the public commercial extract. Add `--refresh` to fetch a
fresh copy. Review changes in the JSON before rebuilding website inputs.

```powershell
python -m src.calibrate_capital
python -m src.capital_investment --export
```

## Design search and assumptions

The engine evaluates the [rail-deck equations](rail_deck_economics.md) with
the following inputs. The browser mirrors this subset in JavaScript.

- Gross area equals acres × 43,560 × FAR. The base vertical cost is the
  [2024 Chicago high-rise apartment benchmark of $387/ft²](https://www.furmancenter.org/wp-content/uploads/ee-legacy/2025.05.01_Mayoral_Forum_Program_Final.pdf#page=6).
  The illustrative premium is $3/ft² × max(FAR − 6, 0)². Adjust the base for
  soft costs, financing, project mix and unusual foundations as appropriate.
- Completed value equals area × comparable price. Python sets implied NOI
  to price × cap rate so the original model recovers the price exactly.
  The private bid divides completed value by 1.15 at the default 15% margin,
  then subtracts vertical cost. The funding gap subtracts the signed bid from
  deck and access spending. It assumes public rights and no tax financing.
- Deck cost starts at $60M/acre. Access is incremental investment in connections.
  The illustrative annual benefit in millions is
  `80 × 2A/(35+A) × 2I/(500+I)` for A acres and I million dollars of access.
  The two curves impose diminishing returns and reproduce $80M/year at
  35 acres and $500M. Replace the reference benefit with local evidence
  excluding benefits capitalized in property values. The response curves
  have yet to be estimated from observed projects.
- Social NPV equals completed value less vertical cost, opportunity cost and
  infrastructure, plus discounted benefits net of operations. Services cost
  $2/ft²/year and maintenance starts at 1% of infrastructure per year.
  The default is 30 years at 3% real, with no tax addback and zero forgone
  value. Include displaced uses with the opportunity-cost control.
  Profit, land payments and taxes stay separate from this welfare proxy.
- The exhaustive search covers 5–50 acres by five, FAR 2–12 by one and
  $0–1,000M of access by $50M. Default limits are 35 acres, FAR 10 and
  $2,500M of infrastructure. Vertical construction and subsidies fall
  outside the infrastructure cap. Equal scores favor lower acres, then
  lower FAR, then lower access. No build wins at or below zero.

For the default Near South Side example, the 20-acre, FAR 6 design has
$1,600M of infrastructure, a −$869.5M bid and −$1,801.3M social NPV.
The best of 1,161 construction designs still yields −$422.4M at five
acres, FAR 2 and $350M of infrastructure. No build wins under these
assumptions. Holding other inputs fixed, the first design to reach zero social
NPV needs about $561.73/ft² of completed value at 30 acres, FAR 8 and $600M
in additional access. For each feasible design, subtract its social NPV
in dollars divided by floor area from the current unit price. The lowest
such threshold across the grid is the switch point. It estimates the value
required for break-even, without predicting the market will reach it.
The result is conditional on the chosen grid and speculative
response curves. Before any investment decision, obtain site-specific
engineering, new-build rents or sales, absorption, ownership, zoning,
construction phasing and incremental transport and displacement estimates.
