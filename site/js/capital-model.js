// Static, offline counterpart of src.capital_investment. Parity tested in pytest.
function screenDesign(d, a) {
  const { acres, far, access } = d;
  const area = acres * 43560 * far;
  const capital = acres * a.deck + access;
  const cost = a.cost + 3 * Math.max(0, far - 6) ** 2;
  const benefits = a.benefits * ((2 * acres) / (35 + acres)) * ((2 * access) / (500 + access));
  const rate = a.rate / 100;
  const annuity = rate ? -Math.expm1(-a.years * Math.log1p(rate)) / rate : a.years;
  const residual = (area * (a.value / (1 + a.margin / 100) - cost)) / 1e6;
  const surplus = (area * (a.value - cost)) / 1e6 - acres * a.opportunity;
  const operations = ((area * 2) / 1e6 + (capital * a.maintenance) / 100) * annuity;
  const benefit_pv = benefits * annuity;
  return {
    acres,
    far,
    access,
    area,
    capital,
    residual,
    gap: capital - residual,
    surplus,
    operations,
    benefit_pv,
    npv: surplus - capital - operations + benefit_pv,
  };
}

function optimizeDesigns(a, grid) {
  const frontier = [];
  let count = 0,
    best = null,
    break_even = null;
  for (const acres of grid.acres) {
    if (acres > a.max_acres) break;
    let local = null;
    for (const far of grid.far) {
      if (far > a.max_far) break;
      for (const access of grid.access) {
        if (acres * a.deck + access > a.budget) break;
        count++;
        const r = screenDesign({ acres, far, access }, a);
        const value = Math.max(0, a.value - (r.npv * 1e6) / r.area);
        if (!break_even || value < break_even.value) break_even = { acres, far, access, value };
        if (!local || r.npv > local.npv) local = r;
      }
    }
    if (local) frontier.push(local);
    if (local && (!best || local.npv > best.npv)) best = local;
  }
  return {
    count,
    frontier,
    best_build: best,
    break_even,
    choice: best && best.npv > 0 ? best : { acres: 0, far: 0, access: 0, capital: 0, npv: 0 },
  };
}

if (typeof module !== "undefined") module.exports = { screenDesign, optimizeDesigns };
