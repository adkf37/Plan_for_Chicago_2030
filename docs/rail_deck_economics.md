# Economics of creating urban land

For Chicago comparable buildings, interactive scenarios and constrained design
search, see the [capital investment guide](capital_investment.md). Its defaults
are separate from the illustrative example below.

A reusable screening model for rail decks, air-rights development and other
land-creation projects. See [Tracks to lake](tracks_to_lake.md) for the local
design context. The example is hypothetical, not a forecast of ONE Central
or the Soldier Field district. Public ownership of development rights is
assumed, not established for those sites.

## Run

From the repository root, with its existing Python dependencies installed:

```bash
python -m src.rail_deck_economics --write-example scenario.json
python -m src.rail_deck_economics --scenario scenario.json --output reports/rail_deck.json
python -m viz.visualize_rail_deck_economics --scenario scenario.json
pytest -q tests/test_rail_deck_economics.py
```

Edit the JSON to test another project. Omitted fields retain illustrative
defaults; review every assumption before applying to an actual site.
Five PNG diagrams are generated in reports/visualizations/rail_deck:
funding waterfall, residual land value sensitivity, fiscal NPV by government,
social NPV waterfall, and deck-cost/benefit and travel-time break-even frontiers.
Generated outputs are intentionally gitignored.

## Equations

All money is in constant dollars at a common opening date. Rates are fractions.
A = buildable square feet; D = deck and enabling capital cost; c = vertical
cost per buildable sf; n = stabilized annual NOI per buildable sf (after property
tax); k = cap rate; m = developer profit hurdle on total private cost.

- Completed property value: V = A n / k.
- Vertical cost: C = A c.
- Residual land bid: L = V / (1 + m) - C.
- Developer profit at that bid: V - C - L.
- Private break-even NOI: n* = k (1 + m) (c + D/A).
- Maximum privately supportable deck cost: L.
- Annuity factor: AF(r,T) = [1 - (1+r)^(-T)] / r, or T when r = 0.
- Funding gap: D - L - annual TIF x AF(fiscal rate, TIF years).
- Required annual TIF: max(0, D-L) / AF.
- Government j fiscal NPV: land payment_j - capital contribution_j +
  AF x (incremental taxes_j - service costs_j - maintenance_j).
  The city receives the signed land payment; a negative bid means a vertical
  subsidy rather than land-sale proceeds. TIF is a subset of city taxes.
- Development surplus proxy S = V + annual property tax in NOI / k - C -
  alternative development surplus - existing rights opportunity cost.
  An independent incremental welfare estimate can replace S entirely.
- Travel-time benefit B_t = affected daily trips x minutes saved / 60 x
  value per hour x equivalent days per year.
- Agglomeration benefit B_a = affected annual value added x elasticity x
  fractional effective-density change (first-order approximation).
- Social NPV = S - D + AF(social rate, social years) x
  (B_t + B_a + other external benefits - public operating costs).
- Required annual external benefits = max(0, (D-S)/AF + public operating costs).
- Maximum social deck cost = S + AF x (external benefits - public operating costs).

The funding, fiscal and social ledgers are separate; never sum them. A funding
gap is signed (negative means surplus). The fiscal ledger reports unallocated
capital separately if government contributions do not equal deck cost.

## Illustrative baseline

35 gross acres, 10 million buildable sf, $2.5bn deck, $5.5bn vertical
construction, $40/sf NOI, 5.5% cap rate, 15% profit on cost. Thirty-year
horizons; fiscal discount 4%, social 3%.

| Result | Approximate value |
|---|---:|
| Completed property value | $7.27bn |
| Residual land bid | $824m |
| Break-even NOI | $50.60/sf |
| Funding gap before TIF | $1.676bn |
| TIF PV at $45m/year | $778m |
| Remaining funding gap | $898m |
| Combined government fiscal NPV | +$226m |
| Required annual external benefits | $71.5m |
| Required time saving if time is the only benefit | 7.15 min/trip |
| Social NPV with $80m/year external benefits | +$166m |

The fiscal illustration assumes $750m city, $1.25bn state and $500m federal
capital contributions; annual incremental taxes of $95m, $35m and $20m;
city services and maintenance $20m each. The social example uses $50m
annual property tax addback, $800m foregone alternative development surplus,
100,000 daily trips saving five minutes at $20/hour for 300 equivalent days,
$10bn affected annual value added, 0.04 elasticity, 5% effective density
increase and $10m other annual benefits.

## Interpretation and limitations

Completed property value is not land value. Public ownership avoids an
acquisition payment only if the relevant rights are already held; it does not
eliminate the opportunity cost of those rights. Avoid overlapping the existing
rights opportunity cost and the alternative development surplus.

The social proxy is not a full welfare appraisal: it mixes capitalized market
values and a finite social horizon, omits explicit consumer surplus, and
approximates tax transfers with a cap-rate addback. Replace it with an
independent incremental surplus estimate when available. External benefits
must exclude benefits already capitalized in the property value or included
in other categories. Public service costs should be incremental resource
costs; taxes and subsidies are transfers, not extra social benefits.
Net taxes and agglomeration must account for displaced activity at the
appropriate geographic scale. Time savings must be net of added congestion;
induced trips require a separate consumer-surplus calculation.

TIF is a simplified present value, not a bond underwriting or statutory
Chicago TIF model. No construction phasing, absorption, debt interest,
escalation, terminal asset value, uncertainty or operator disruption is
explicitly modeled. Add these before investment-grade application. The
maximum deck cost assumes all other inputs fixed, not that benefits remain
constant as the physical scope changes.

## Research references

- [Illinois DCEO, ONE Central feasibility study (2025)](https://dceo.illinois.gov/content/dam/soi/en/web/dceo/aboutdceo/reportsrequiredbystatute/one-central-feasibility-study-2025.pdf)
- [NYC IBO, Western Rail Yard financing (2026)](https://www.ibo.nyc.gov/assets/ibo/downloads/pdf/taxes-and-other-revenues/2026/2026-november-prospective-city-involvement-in-financing-the-wry-devlopment.pdf)
- [UK MHCLG appraisal guide](https://www.gov.uk/government/publications/the-mhclg-appraisal-guide/the-mhclg-appraisal-guide)
- [UK DfT TAG wider economic impacts](https://www.gov.uk/government/publications/tag-unit-a2-1-wider-economic-impacts)
- [USDOT benefit-cost analysis overview](https://www.transportation.gov/grants/dot-navigator/what-is-a-benefit-cost-analysis)
- [Agglomeration elasticity meta-analysis](https://doi.org/10.1111/joes.12543)
- [Laird and Venables, transport investment and economic performance](https://doi.org/10.1016/j.tranpol.2017.02.006)

These references inform the framework; the baseline inputs are illustrative
assumptions, not estimates extracted from the references.
