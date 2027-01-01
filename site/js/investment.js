"use strict";
const $ = (id) => document.getElementById(id);
const usd = (n) => "$" + n.toLocaleString("en-US", { maximumFractionDigits: 2 });
const money = (n) =>
  (n < 0 ? "−" : "") +
  "$" +
  (Math.abs(n) >= 1000 ? (Math.abs(n) / 1000).toFixed(2) + "B" : Number(Math.abs(n).toFixed(1)) + "M");
const percent = (n) => n + "%";
const perFoot = (n) => usd(n) + " / ft²";
const { markets, defaults, design } = capitalData;
let a, d, result, manual;
const fields = [
  ["design", "acres", "Land created", 5, 50, 5, (n) => n + " acres"],
  ["design", "far", "Floor area ratio", 2, 12, 1, (n) => n.toFixed(1) + " FAR", "floor"],
  [
    "design",
    "access",
    "Additional access",
    0,
    1000,
    50,
    money,
    "Street and transit connections beyond the deck",
  ],
  ["economics", "value", "Completed value", 0, 1200, 0.01, perFoot],
  ["economics", "cost", "Base construction", 100, 900, 1, perFoot, "costNote"],
  ["economics", "margin", "Developer margin", 0, 40, 1, percent],
  ["public", "deck", "Deck cost per acre", 0, 150, 1, money],
  ["public", "benefits", "Annual benefits", 0, 400, 5, money, "At 35 acres and $500M of access"],
  ["public", "maintenance", "Annual maintenance", 0, 5, 0.1, percent, "Share of infrastructure cost"],
  ["public", "opportunity", "Forgone value per acre", 0, 100, 1, money],
  ["public", "rate", "Social discount rate", 0, 10, 0.1, percent],
  ["public", "years", "Time horizon", 5, 60, 1, (n) => n + " years"],
  ["limits", "budget", "Infrastructure budget", 0, 8500, 50, money],
  ["limits", "max_acres", "Maximum acreage", 5, 50, 5, (n) => n + " acres"],
  ["limits", "max_far", "Maximum density", 2, 12, 1, (n) => n + " FAR"],
];

for (const [group, key, label, min, max, step, format, note] of fields) {
  $(group).insertAdjacentHTML(
    "beforeend",
    `
    <div class="field">
      <div class="label"><label for="${key}">${label}</label><output for="${key}" id="${key}Out"></output></div>
      <input id="${key}" type="range" min="${min}" max="${max}" step="${step}">
      ${note ? `<small id="${key}Note">${note}</small>` : ""}
    </div>`,
  );
  $(key).addEventListener("input", (event) => {
    (group === "design" ? d : a)[key] = event.target.valueAsNumber;
    render(group !== "design");
  });
}

function district() {
  // Axonometric sketch of a deck, rail alignment and a changing massing study.
  const point = (x, y, z = 0) => [182 + (x - y) * 19, 95 + (x + y) * 9 - z];
  const path = (...pts) => pts.map((p) => point(...p).join(",")).join(" ");
  let svg = "";
  function poly(fill, ...pts) {
    svg += `<polygon fill="${fill}" points="${path(...pts)}"/>`;
  }
  function block(x, y, w, l, h, top, left, right) {
    poly(left, [x, y + l], [x + w, y + l], [x + w, y + l, h], [x, y + l, h]);
    poly(right, [x + w, y], [x + w, y + l], [x + w, y + l, h], [x + w, y, h]);
    poly(top, [x, y, h], [x + w, y, h], [x + w, y + l, h], [x, y + l, h]);
  }
  for (let i = -11; i <= 11; i++) {
    for (const sign of [1, -1]) {
      svg += `<path d="M0 ${95 + i * 18 - sign * 86}l365 ${sign * 173}" stroke="#204563" stroke-width=".65"/>`;
    }
  }
  block(-4, -4, 8, 8, -8, "#538daf", "#264d6c", "#34678c");
  for (let i = -4; i < 4; i++) {
    for (let j = -4; j < 4; j++) {
      poly(
        "#91bacc",
        [i + 0.05, j + 0.05],
        [i + 0.95, j + 0.05],
        [i + 0.95, j + 0.95],
        [i + 0.05, j + 0.95],
      );
    }
  }
  const width = 0.1 + d.access / 2400;
  poly("#ff7157", [-5, -0.5 - width], [5, -0.5 - width], [5, -0.5 + width], [-5, -0.5 + width]);
  for (let i = -3; i <= 3; i++) {
    const [x, y] = point(i, -0.5);
    svg += `<circle cx="${x}" cy="${y}" r="3" fill="#fff4cc" stroke="#c74733"/>`;
  }
  for (let i = -3; i <= 3; i++)
    for (let j = -3; j <= 3; j++) {
      if (j === -1 || i === 0) continue;
      const seed = ((i + 3) * 17 + (j + 3) * 23 + 11) % 37;
      if (seed > 9 + d.acres * 0.55) continue;
      const h = Math.min(85 + (i + j) * 9, 7 + d.far * (1.2 + (seed % 7)));
      const x = i + 0.12,
        y = j + 0.12,
        w = 0.72,
        l = 0.78;
      block(x, y, w, l, h, "#f3f1db", "#88c0d6", "#34668a");
      for (let z = 4; z < h - 2; z += 5) {
        poly("#478bad", [x, y + l, z], [x + w, y + l, z], [x + w, y + l, z + 1.5], [x, y + l, z + 1.5]);
        poly("#193f5d", [x + w, y, z], [x + w, y + l, z], [x + w, y + l, z + 1.5], [x + w, y, z + 1.5]);
      }
    }
  $("district").innerHTML = svg;
}

function plot() {
  const svg = $("chart"),
    w = svg.clientWidth,
    h = svg.clientHeight;
  const origin = { acres: 0, npv: 0 };
  const yours = [origin, ...capitalData.acres.map((acres) => screenDesign({ ...d, acres }, a))];
  const feasible = [origin, ...result.frontier];
  const values = [...yours, ...feasible].map((c) => c.npv);
  const lo = Math.min(...values),
    hi = Math.max(...values);
  const x = (acres) => 62 + ((w - 78) * acres) / 50;
  const y = (v) => 16 + ((h - 58) * (hi - v)) / (hi - lo || 1);
  let markup = "";
  for (let i = 0; i <= 4; i++) {
    const v = lo + ((hi - lo) * i) / 4;
    markup += `<path d="M62 ${y(v)}H${w - 16}" stroke="#dae3e6"/>
      <text x="54" y="${y(v) + 4}" text-anchor="end">${money(v)}</text>`;
  }
  markup += `<path d="M62 ${y(0)}H${w - 16}" stroke="#8298a7"/>`;
  for (let acres = 0; acres <= 50; acres += w < 450 ? 10 : 5) {
    markup += `<text x="${x(acres)}" y="${h - 22}" text-anchor="middle">${acres}</text>`;
  }
  markup += `<text x="${x(25)}" y="${h - 3}" text-anchor="middle">Acres created</text>
    <path d="M${x(d.acres)} 12V${h - 42}" stroke="#9aadb7" stroke-dasharray="3 3"/>`;
  for (const [series, color, dash] of [
    [yours, "#08669a", "none"],
    [feasible, "#077462", "6 4"],
  ]) {
    markup += `<polyline fill="none" stroke="${color}" stroke-width="2.7" stroke-dasharray="${dash}"
      points="${series.map((r) => x(r.acres) + "," + y(r.npv)).join(" ")}"/>`;
    for (const r of series) {
      const selected = r === result.best_build || (series === yours && r.acres === d.acres);
      markup += `<circle cx="${x(r.acres)}" cy="${y(r.npv)}" r="${selected ? 5 : 3}" fill="${selected ? color : "white"}" stroke="${color}" stroke-width="2">
        <title>${r.acres} acres · ${money(r.npv)} social NPV</title></circle>`;
    }
  }
  svg.innerHTML = markup;
  $("rows").innerHTML = yours
    .map((r, i) => {
      const b = feasible[i];
      return `<tr><td>${r.acres}</td><td>${money(r.npv)}</td><td>${b ? money(b.npv) : "—"}</td>
      <td>${b?.far ?? "—"}</td><td>${b?.access != null ? money(b.access) : "—"}</td></tr>`;
    })
    .join("");
}

function breakdown() {
  const rows = [
    ["Development", manual.surplus],
    ["Infrastructure", -manual.capital],
    ["Operations", -manual.operations],
    ["Public benefits", manual.benefit_pv],
  ];
  const max = Math.max(...rows.map(([, v]) => Math.abs(v)));
  $("bars").innerHTML = rows
    .map(([name, v]) => {
      const width = (50 * Math.abs(v)) / max;
      return `<div class="bar"><span>${name}</span><div class="track">
      <i class="${v < 0 ? "loss" : ""}" style="left:${v < 0 ? 50 - width : 50}%;width:${width}%"></i>
      </div><b>${money(v)}</b></div>`;
    })
    .join("");
  const threshold = Math.max(0, a.value - (manual.npv * 1e6) / manual.area);
  $("threshold").textContent =
    "For nonnegative social NPV, completed value must reach " +
    perFoot(Math.ceil(threshold * 100) / 100) +
    " with other inputs fixed. " +
    (manual.residual < 0
      ? "The negative land bid represents a required developer subsidy."
      : "The residual bid is what a developer could pay for the land.");
}

function siteBids() {
  const sample = markets["Near South Side"];
  return Object.fromEntries(
    Object.entries(capitalData.footprints).map(([name, acres]) => {
      const bids = {};
      for (const key of ["low", "value", "high"]) {
        bids[key] = screenDesign({ ...d, acres }, { ...a, value: sample[key] }).residual;
      }
      return [name, bids];
    }),
  );
}

function render(search = true) {
  for (const [group, key, , , , , format] of fields) {
    const value = (group === "design" ? d : a)[key],
      input = $(key);
    input.value = value;
    input.style.setProperty("--fill", (100 * (value - input.min)) / (input.max - input.min) + "%");
    input.setAttribute("aria-valuetext", format(value));
    $(key + "Out").textContent = format(value);
  }
  if (search) result = optimizeDesigns(a, capitalData);
  manual = screenDesign(d, a);
  const market = markets[$("market").value];
  $("sample").textContent =
    market.buildings +
    " buildings · 2024 median " +
    perFoot(market.value) +
    (market.value !== a.value ? " · Value overridden" : " · Cook County");
  $("farNote").textContent = manual.area.toLocaleString("en-US") + " ft² of gross floor area";
  $("costNote").textContent =
    perFoot(a.cost + 3 * Math.max(0, d.far - 6) ** 2) + " including density adjustment";
  $("npv").textContent = money(manual.npv);
  $("horizon").textContent = a.years + " years at " + percent(a.rate) + " · 2024 dollars";
  $("capital").textContent = money(manual.capital);
  $("residual").textContent = money(manual.residual);
  $("gapLabel").textContent = manual.gap < 0 ? "Funding surplus" : "Funding gap";
  $("gap").textContent = money(Math.abs(manual.gap));
  $("warning").hidden = manual.capital <= a.budget && d.acres <= a.max_acres && d.far <= a.max_far;
  $("warning").textContent =
    "Your design exceeds the optimization limits. The blue line includes designs outside those limits.";
  $("chartNote").textContent =
    "Your design holds FAR at " +
    d.far +
    " and access at " +
    money(d.access) +
    ". The search varies both at each acreage.";
  const best = result.best_build;
  $("choice").textContent = result.choice.acres
    ? money(best.npv) + " social NPV"
    : "No build · $0 social NPV";
  $("comparison").textContent = best
    ? "Best of " +
      result.count.toLocaleString("en-US") +
      " feasible designs — " +
      best.acres +
      " acres at " +
      best.far +
      " FAR with " +
      money(best.capital) +
      " of infrastructure, including " +
      money(best.access) +
      " for access. " +
      (best.npv <= 0
        ? "Even this design returns " + money(best.npv) + " in social NPV."
        : "Its residual land bid is " + money(best.residual) + ".")
    : "The infrastructure budget cannot cover the smallest deck. Increase the budget or reduce deck cost.";
  $("apply").hidden = !best;
  const crossing = result.break_even;
  $("switch").textContent =
    crossing && !result.choice.acres
      ? "The first design to break even needs " +
        perFoot(Math.ceil(crossing.value * 100) / 100) +
        " in completed value at " +
        crossing.acres +
        " acres, " +
        crossing.far +
        " FAR and " +
        money(crossing.access) +
        " of access, holding other assumptions fixed."
      : "";
  $("apply").textContent = best?.npv > 0 ? "Use optimal design" : "Inspect best build";
  $("markets").innerHTML = Object.entries(markets)
    .map(
      ([name, m]) => `
    <tr><td><button>${name}</button></td><td>${m.buildings}</td><td>${usd(m.board_2023)}</td>
    <td>${usd(m.value)}</td><td>${usd(m.low)}–${usd(m.high)}</td>
    <td>${money(screenDesign(d, { ...a, value: m.value }).residual)}</td></tr>`,
    )
    .join("");
  $("bidNote").textContent =
    "These estimates use your " +
    d.far +
    " FAR, construction costs and margin. " +
    "Each site uses its own acreage and the Near South Side valuation range regardless of the selected area or value override.";
  $("bids").innerHTML = Object.entries(siteBids())
    .map(
      ([name, b]) => `
    <tr><td>${name}</td><td>${capitalData.footprints[name].toFixed(2)}</td>
    <td>${money(b.low)}</td><td>${money(b.value)}</td><td>${money(b.high)}</td></tr>`,
    )
    .join("");
  district();
  plot();
  breakdown();
}

function reset() {
  a = { ...defaults };
  d = { ...design };
  $("market").selectedIndex = 0;
  render();
}
for (const name of Object.keys(markets)) $("market").add(new Option(name, name));
$("market").onchange = () => {
  a.value = markets[$("market").value].value;
  render();
};
$("markets").onclick = (event) => {
  if (event.target.tagName !== "BUTTON") return;
  $("market").value = event.target.textContent;
  $("market").onchange();
  $("market").focus();
};
$("reset").onclick = reset;
$("apply").onclick = () => {
  for (const key of Object.keys(design)) d[key] = result.best_build[key];
  render(false);
  $("npv").scrollIntoView({ block: "center" });
};
$("download").onclick = () => {
  const market = $("market").value;
  const report = {
    market,
    benchmark: markets[market],
    inputs: a,
    manual,
    ...result,
    near_south_bids: siteBids(),
    footprints: capitalData.footprints,
    units: "2024 USD millions for totals, dollars per ft² for value and cost, rates in percent",
  };
  const link = document.createElement("a");
  link.download = "chicago-investment.json";
  link.href = URL.createObjectURL(
    new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }),
  );
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};
if (matchMedia("(max-width:780px)").matches) document.querySelector("aside details").open = false;
reset();
new ResizeObserver(plot).observe($("chart"));
