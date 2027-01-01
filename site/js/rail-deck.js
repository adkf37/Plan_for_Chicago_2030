"use strict";

const M = 1e6,
  pct = 0.01,
  governments = ["city", "state", "federal"];
const $ = (id) => document.getElementById(id);
const dollars = (n) =>
  (n < 0 ? "−" : "") +
  "$" +
  (Math.abs(n) >= 1e9 ? (Math.abs(n) / 1e9).toFixed(2) + "B" : (Math.abs(n) / M).toFixed(1) + "M");
const annuity = (r, n) => (r ? -Math.expm1(-n * Math.log1p(r)) / r : n);

// Field names match src.rail_deck_economics.Project. Scale only for display.
const sections = {
  Development: [
    ["acres", "Gross acres", 1, 0.001],
    ["buildable_sf", "Floor area (ft²)", 1, 1],
    ["deck_cost", "Deck cost ($M)", M],
    ["vertical_cost_per_sf", "Vertical cost ($/ft²)"],
    ["noi_per_sf", "Annual net operating income ($/ft²)"],
    ["cap_rate", "Cap rate (%)", pct, 0.001],
    ["developer_margin", "Profit on cost (%)", pct],
  ],
  "Tax financing": [
    ["annual_tif", "Annual TIF ($M)", M],
    ["tif_years", "TIF years", 1, 1],
    ["fiscal_years", "Fiscal years", 1, 1],
    ["fiscal_rate", "Fiscal rate (%)", pct],
  ],
  "Social value": [
    ["social_years", "Social years", 1, 1],
    ["social_rate", "Social rate (%)", pct],
    ["annual_property_tax_in_noi", "Annual tax in income ($M)", M],
    ["alternative_development_surplus", "Alternative surplus ($M)", M],
    ["existing_rights_opportunity_cost", "Rights forgone ($M)", M],
    ["development_surplus_override", "Replace surplus ($M, optional)", M, null],
    ["daily_affected_trips", "Affected trips per day"],
    ["minutes_saved", "Minutes saved", 1, null],
    ["value_of_time_per_hour", "Value of time ($/hr)"],
    ["equivalent_days_per_year", "Days per year"],
    ["affected_annual_value_added", "Annual value added ($M)", M],
    ["agglomeration_elasticity", "Agglomeration elasticity"],
    ["effective_density_change", "Effective density change (%)", pct, -99.999],
    ["annual_other_external_benefits", "Other benefits ($M/yr)", M, null],
  ],
};
for (const level of governments) {
  sections[level[0].toUpperCase() + level.slice(1)] = [
    [level + ".capital_contribution", "Contribution ($M)", M],
    [level + ".annual_incremental_tax", "Net new tax ($M/yr)", M, null],
    [level + ".annual_service_cost", "Services ($M/yr)", M],
    [level + ".annual_maintenance", "Maintenance ($M/yr)", M],
  ];
}
const fields = Object.values(sections).flat();
for (const [name, rows] of Object.entries(sections)) {
  const controls = rows.map(([key, label, scale = 1, min = 0]) => {
    const value = key.split(".").reduce((o, k) => o[k], capitalData.illustration);
    return `<label class="amount">${label}
      <input type="number" id="${key}" step="${key.endsWith("_years") ? 1 : "any"}"
      ${min === null ? "" : "min=" + min} ${value === null ? "" : "required"}
      value="${value === null ? "" : Number((value / scale).toPrecision(12))}"></label>`;
  });
  $("assumptions").insertAdjacentHTML(
    "beforeend",
    `<details ${name === "Development" ? "open" : ""}>
    <summary>${name}</summary>${controls.join("")}</details>`,
  );
}

function inputs() {
  const p = { city: {}, state: {}, federal: {} };
  for (const [key, , scale = 1] of fields) {
    const parts = key.split(".");
    const source = parts.length === 2 ? p[parts[0]] : p;
    source[parts.at(-1)] = $(key).value === "" ? null : $(key).valueAsNumber * scale;
  }
  return p;
}

function bars(id, rows) {
  const max = Math.max(1, ...rows.map(([, v]) => Math.abs(v)));
  $(id).innerHTML = rows
    .map(([label, v]) => {
      const width = (50 * Math.abs(v)) / max;
      return `<div class="bar"><span>${label}</span><div class="track">
      <i class="${v < 0 ? "loss" : ""}" style="width:${width}%;left:${v < 0 ? 50 - width : 50}%"></i></div>
      <b>${dollars(v)}</b></div>`;
    })
    .join("");
}

function calculate(p) {
  const af = annuity(p.fiscal_rate, p.fiscal_years);
  const at = annuity(p.fiscal_rate, p.tif_years);
  const as = annuity(p.social_rate, p.social_years);
  const completed = (p.buildable_sf * p.noi_per_sf) / p.cap_rate;
  const vertical = p.buildable_sf * p.vertical_cost_per_sf;
  const land = completed / (1 + p.developer_margin) - vertical;
  const tif = p.annual_tif * at;
  let allocated = 0,
    operating = 0;
  const fiscal = governments.map((level) => {
    const g = p[level],
      expenses = g.annual_service_cost + g.annual_maintenance;
    allocated += g.capital_contribution;
    operating += expenses;
    return (
      (level === "city" ? land : 0) - g.capital_contribution + (g.annual_incremental_tax - expenses) * af
    );
  });
  const surplus =
    p.development_surplus_override ??
    completed +
      p.annual_property_tax_in_noi / p.cap_rate -
      vertical -
      p.alternative_development_surplus -
      p.existing_rights_opportunity_cost;
  const time =
    ((p.daily_affected_trips * p.minutes_saved) / 60) *
    p.value_of_time_per_hour *
    p.equivalent_days_per_year;
  const cluster =
    p.affected_annual_value_added * p.agglomeration_elasticity * p.effective_density_change;
  const social =
    surplus - p.deck_cost + as * (time + cluster + p.annual_other_external_benefits - operating);
  return {
    completed,
    land,
    tif,
    gap: p.deck_cost - land - tif,
    required: Math.max(0, p.deck_cost - land) / at,
    noi: p.cap_rate * (1 + p.developer_margin) * (p.vertical_cost_per_sf + p.deck_cost / p.buildable_sf),
    fiscal,
    combined: fiscal.reduce((sum, x) => sum + x),
    unallocated: p.deck_cost - allocated,
    surplus,
    time: time * as,
    cluster: cluster * as,
    other: p.annual_other_external_benefits * as,
    operations: operating * as,
    social,
    threshold: Math.max(0, (p.deck_cost - surplus) / as + operating),
  };
}

function render() {
  const p = inputs();
  let error = "";
  if (!$("assumptions").checkValidity())
    error = "Review the highlighted input and enter a valid number.";
  else if (p.annual_tif > Math.max(0, p.city.annual_incremental_tax))
    error = "Annual TIF exceeds incremental city tax. Adjust Tax financing or City.";
  else if (p.tif_years > p.fiscal_years) error = "TIF years cannot exceed the fiscal horizon.";
  const r = error ? null : calculate(p);
  if (r && !Object.values(r).flat().every(Number.isFinite))
    error = "Use smaller values to keep results within range.";
  $("warning").hidden = !error;
  $("warning").textContent = error;
  $("ledgers").hidden = !!error;
  $("download").disabled = !!error;
  if (error) return;
  $("npv").textContent = dollars(r.gap);
  $("horizon").textContent =
    p.tif_years + " years of TIF at " + Number((p.fiscal_rate * 100).toFixed(3)) + "%";
  for (const key of ["completed", "land", "tif"]) $(key).textContent = dollars(r[key]);
  $("private").textContent =
    "At " +
    (p.buildable_sf / (43560 * p.acres)).toFixed(2) +
    " FAR, private break-even income is $" +
    r.noi.toFixed(2) +
    " per ft² per year.";
  $("required").textContent =
    "Annual TIF required to close the gap is " +
    dollars(r.required) +
    (r.required > Math.max(0, p.city.annual_incremental_tax)
      ? ", above available city tax revenue."
      : ".");
  $("fiscal").textContent =
    dollars(r.combined) +
    " combined fiscal NPV over " +
    p.fiscal_years +
    " years at stated contributions.";
  bars("taxBars", [
    ["City", r.fiscal[0]],
    ["State", r.fiscal[1]],
    ["Federal", r.fiscal[2]],
  ]);
  $("unallocated").textContent =
    r.unallocated === 0
      ? "Contributions match deck cost."
      : dollars(Math.abs(r.unallocated)) +
        (r.unallocated > 0 ? " still unallocated." : " in excess contributions.") +
        " Fiscal NPV with full deck cost allocated is " +
        dollars(r.combined - r.unallocated) +
        ".";
  $("social").textContent =
    dollars(r.social) + " over " + p.social_years + " years, including operating costs.";
  bars("socialBars", [
    ["Development", r.surplus],
    ["Deck", -p.deck_cost],
    ["Time saved", r.time],
    ["Agglomeration", r.cluster],
    ["Other benefits", r.other],
    ["Operations", -r.operations],
  ]);
  $("breakEven").textContent =
    "Break-even external benefits total " + dollars(r.threshold) + " per year.";
}
$("assumptions").oninput = render;
$("reset").onclick = () => {
  $("assumptions").reset();
  render();
};
$("download").onclick = () => {
  const link = document.createElement("a");
  link.download = "rail-deck.json";
  link.href = URL.createObjectURL(
    new Blob([JSON.stringify(inputs(), null, 2)], { type: "application/json" }),
  );
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};
render();
