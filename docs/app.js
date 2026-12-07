/* Quant research site: renders everything from window.SITE_DATA (data.js). */
(function () {
  "use strict";

  const D = window.SITE_DATA;
  const LWC = window.LightweightCharts;
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const C = {
    accent: css("--accent"), warn: css("--warn"), neutral: css("--neutral"), neutral2: css("--neutral-2"),
    ink: css("--ink"), ink2: css("--ink-2"), ink3: css("--ink-3"), line: css("--line"), gain: css("--gain"),
    loss: css("--loss"), surface2: css("--surface-2"), accentSoft: css("--accent-soft"), accent2: css("--accent-2"), bg: css("--bg"),
  };
  const MINUS = "−";

  // ---------- formatting -------------------------------------------------
  const pct = (v, dp = 1, signed = false) => {
    if (v == null || Number.isNaN(v)) return "–";
    const s = Math.abs(v * 100).toFixed(dp) + "%";
    if (!signed) return (v < 0 ? MINUS : "") + s;
    return (v > 0 ? "+" : v < 0 ? MINUS : "") + s;
  };
  const num = (v, dp = 2, signed = false) => {
    if (v == null || Number.isNaN(v)) return "–";
    const s = Math.abs(v).toFixed(dp);
    return (signed ? (v > 0 ? "+" : v < 0 ? MINUS : "") : v < 0 ? MINUS : "") + s;
  };
  const cls = (v) => (v > 0 ? "pos" : v < 0 ? "neg" : "");
  const inr = (v) => {
    if (v >= 1e7) return "₹" + (v / 1e7).toFixed(2) + " crore";
    if (v >= 1e5) return "₹" + (v / 1e5).toFixed(2) + " lakh";
    return "₹" + Math.round(v).toLocaleString("en-IN");
  };
  const sig = (x) => String(+x.toPrecision(3));
  const inrAxis = (v) => {
    if (v >= 1e7) return "₹" + sig(v / 1e7) + " Cr";
    if (v >= 1e5) return "₹" + sig(v / 1e5) + " L";
    return "₹" + sig(v / 1000) + "k";
  };
  const el = (tag, attrs = {}, html = "") => {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    if (html) e.innerHTML = html;
    return e;
  };

  if (!D) {
    document.getElementById("data-error").hidden = false;
    document.querySelectorAll(".chart-state").forEach((s) => (s.textContent = "Data not available."));
    return;
  }

  // ---------- derived numbers --------------------------------------------
  const M = D.momentum, F = D.funds;
  const K = {};
  const biasRow = (strat, uni) => M.biasTable.find((r) => r.strategy.startsWith(strat) && r.universe.startsWith(uni));
  const sumRow = (period, port) => M.summary.find((r) => r.period === period && r.portfolio.startsWith(port));
  const f4 = (rows) => rows.find((r) => r.model === "4-factor");
  if (M) {
  const val = M.validation;
  Object.assign(K, {
    "mom.biasedCagr": pct(biasRow("Momentum", "Biased").CAGR),
    "mom.pitCagr": pct(biasRow("Momentum", "Point").CAGR),
    "mom.oosCagr": pct(sumRow("OOS", "Momentum").CAGR),
    "mom.oosNifty": pct(sumRow("OOS", "Nifty").CAGR),
    "mom.alphaBiased": pct(f4(M.factorBiased).alpha_annual),
    "mom.alphaPit": pct(f4(M.factorPit).alpha_annual),
    "mom.alphaPitT": num(f4(M.factorPit).alpha_t, 2),
    "mom.stocks": M.universe.stocks.toLocaleString("en-IN"),
    "mom.stopped": M.universe.stopped_trading.toLocaleString("en-IN"),
    "mom.files": M.universe.bhavcopy_files.toLocaleString("en-IN"),
    "mom.asOf": M.asOf,
    "mom.precision": num(val.precision, 2),
    "mom.recall": num(val.recall, 2),
    "mom.crashKept": `${val.TN} of ${val.TN + val.FP}`,
    "mom.holdings": String(Math.round(M.avgHoldings)),
    "mom.turnover": num(sumRow("OOS", "Momentum")["Turnover/yr"], 0),
    "mom.ciLo": num(sumRow("OOS", "Momentum").Sharpe_CI_lo),
    "mom.ciHi": num(sumRow("OOS", "Momentum").Sharpe_CI_hi),
  });
  }
  if (F) {
  var allActive = F.categories.find((r) => r.category === "All active");
  var fdr = F.falseDiscovery.find((r) => r.model === "ff4");
  var activeFunds = F.funds.filter((f) => !/^Index/.test(f.category));
  var passiveMid = F.passive.find((r) => r.group === "passive" && /Midcap/i.test(r.name));
  Object.assign(K, {
    "mf.nFunds": String(allActive.n_funds),
    "mf.nSig": String(allActive.n_ff4_t_gt_2),
    "mf.expected": num(fdr.normal_expected_t_gt_2, 1),
    "mf.bootP": num(fdr.p_value_t_gt_2, 2),
    "mf.r2": pct(allActive.median_capm_r2, 0),
    "mf.wmlNeg": String(activeFunds.filter((f) => f.ff4_WML_t < -2).length),
    "mf.passiveMid": pct(passiveMid.alpha_ann, 1, true),
    "mf.period": F.period,
  });
  }


  document.querySelectorAll("[data-k]").forEach((n) => {
    const v = K[n.dataset.k];
    n.textContent = v ?? "–";
  });

  // ---------- tooltip for SVG charts ---------------------------------------
  const tip = document.getElementById("tip");
  const showTip = (e, html) => {
    tip.innerHTML = html; tip.style.opacity = 1;
    const x = Math.min(e.clientX + 14, window.innerWidth - tip.offsetWidth - 8);
    tip.style.left = x + "px"; tip.style.top = e.clientY + 14 + "px";
  };
  const hideTip = () => (tip.style.opacity = 0);

  // ---------- Lightweight Charts helpers -----------------------------------
  function baseChart(container, opts = {}) {
    container.querySelector(".chart-state")?.remove();
    return LWC.createChart(container, {
      autoSize: true,
      layout: { background: { type: "solid", color: css("--surface") }, textColor: C.ink3, fontFamily: "Inter, system-ui, sans-serif", fontSize: 12 },
      grid: { vertLines: { visible: false }, horzLines: { color: C.line } },
      rightPriceScale: { borderVisible: false, minimumWidth: 78, mode: opts.log ? LWC.PriceScaleMode.Logarithmic : LWC.PriceScaleMode.Normal, scaleMargins: { top: 0.08, bottom: 0.06 } },
      timeScale: { borderVisible: false, fixLeftEdge: true, fixRightEdge: true, lockVisibleTimeRangeOnResize: true },
      crosshair: { mode: LWC.CrosshairMode.Magnet, vertLine: { color: C.ink3, labelBackgroundColor: C.surface2 }, horzLine: { color: C.ink3, labelBackgroundColor: C.surface2 } },
      localization: { priceFormatter: opts.formatter || inrAxis, locale: "en-IN" },
      handleScroll: { vertTouchDrag: false },
    });
  }
  const line = (chart, data, color, dashed = false, width = 2) => {
    const s = chart.addSeries(LWC.LineSeries, {
      color, lineWidth: width, lineStyle: dashed ? LWC.LineStyle.Dashed : LWC.LineStyle.Solid,
      priceLineVisible: false, lastValueVisible: false, crosshairMarkerRadius: 3,
    });
    s.setData(data);
    return s;
  };

  function legend(ul, items, chart) {
    ul.innerHTML = "";
    const nodes = items.map((it) => {
      const li = el("li");
      li.innerHTML = `<span class="sw ${it.dashed ? "dash" : ""}" style="background:${it.color};color:${it.color}"></span>${it.label} <span class="legend-value"></span>`;
      ul.appendChild(li);
      return { ...it, valueEl: li.querySelector(".legend-value"), li };
    });
    const setLast = () => nodes.forEach((n) => (n.valueEl.textContent = n.fmt(n.data[n.data.length - 1].value)));
    setLast();
    chart.subscribeCrosshairMove((p) => {
      if (!p.time || !p.seriesData) return setLast();
      nodes.forEach((n) => {
        const d = p.seriesData.get(n.series);
        n.valueEl.textContent = d ? n.fmt(d.value) : "–";
      });
    });
    return nodes;
  }

  function noLib(id) {
    const c = document.getElementById(id);
    const s = c && c.querySelector(".chart-state");
    if (s) s.textContent = "Chart library failed to load. The numbers in the tables are unaffected.";
  }

  // ---------- Chart 1: survivorship bias -----------------------------------
  function biasChart() {
    const box = document.getElementById("chart-bias");
    if (!LWC) return noLib("chart-bias");
    const chart = baseChart(box, { log: true });
    const B = M.bias;
    const items = [
      { key: "mom_biased", label: "Momentum · today's list", color: C.warn, dashed: false, grp: "biased" },
      { key: "ew_biased", label: "All stocks equally · today's list", color: C.warn, dashed: true, grp: "biased" },
      { key: "mom_pit", label: "Momentum · real history", color: C.accent, dashed: false, grp: "pit" },
      { key: "ew_pit", label: "All stocks equally · real history", color: C.accent, dashed: true, grp: "pit" },
    ].map((it) => ({ ...it, data: B[it.key], fmt: inr, series: line(chart, B[it.key], it.color, it.dashed, it.dashed ? 1.5 : 2.5) }));
    chart.timeScale().fitContent();
    const nodes = legend(document.getElementById("bias-legend"), items, chart);
    const toggle = document.getElementById("bias-toggle");
    toggle.addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      toggle.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
      const v = b.dataset.view;
      nodes.forEach((n) => {
        const on = v === "both" || v === n.grp;
        n.series.applyOptions({ visible: on });
        n.li.style.display = on ? "" : "none";
      });
    });
  }

  // ---------- Chart 2+3: strategy and drawdown ------------------------------
  function strategyCharts() {
    if (!LWC) { noLib("chart-strat"); noLib("chart-dd"); return; }
    const S = M.strategy;
    const chart = baseChart(document.getElementById("chart-strat"), { log: true });
    const items = [
      { label: "Momentum strategy (top 15)", color: C.accent, data: S.momentum, w: 2.5 },
      { label: "Nifty 500 index", color: C.neutral, data: S.nifty500, w: 2 },
      { label: "All stocks equally", color: C.neutral2, data: S.equalWeight, w: 1.5, dashed: true },
    ].map((it) => ({ ...it, fmt: inr, series: line(chart, it.data, it.color, it.dashed, it.w) }));
    const oos = S.momentum.find((p) => p.time >= "2020-01-01");
    if (oos && LWC.createSeriesMarkers) {
      LWC.createSeriesMarkers(items[0].series, [{ time: oos.time, position: "aboveBar", color: C.ink, shape: "arrowDown", text: "Unseen data starts" }]);
    }
    chart.timeScale().fitContent();
    legend(document.getElementById("strat-legend"), items, chart);

    const dd = baseChart(document.getElementById("chart-dd"), { formatter: (v) => v.toFixed(0) + "%" });
    const a = dd.addSeries(LWC.AreaSeries, { lineColor: C.accent, topColor: "rgba(91,140,255,.04)", bottomColor: "rgba(91,140,255,.30)", lineWidth: 1.5, priceLineVisible: false, lastValueVisible: false, invertFilledArea: true });
    a.setData(S.ddMomentum);
    const n = dd.addSeries(LWC.LineSeries, { color: C.neutral, lineWidth: 1.5, priceLineVisible: false, lastValueVisible: false });
    n.setData(S.ddNifty500);
    dd.timeScale().fitContent();
    // keep both time axes in sync
    let syncing = false;
    const sync = (from, to) => (r) => { if (syncing || !r) return; syncing = true; to.timeScale().setVisibleLogicalRange(r); syncing = false; };
    chart.timeScale().subscribeVisibleLogicalRangeChange(sync(chart, dd));
    dd.timeScale().subscribeVisibleLogicalRangeChange(sync(dd, chart));
  }

  // ---------- Tables -----------------------------------------------------
  function summaryTable() {
    const t = document.getElementById("summary-table");
    const labels = { IS: "2010–2019 · tuning", OOS: "2020–2026 · unseen", FULL: "2010–2026 · all" };
    const port = (p) => (p.startsWith("Momentum") ? "Momentum (top 15)" : p.startsWith("Equal") ? "All stocks equally" : "Nifty 500 index");
    let h = `<thead><tr><th>Period</th><th>Portfolio</th><th class="num">Return / yr</th><th class="num">Vol.</th><th class="num">Sharpe</th><th class="num">95% CI</th><th class="num">Worst fall</th><th class="num">Turnover</th></tr></thead><tbody>`;
    for (const r of M.summary) {
      const hl = r.period === "OOS" && r.portfolio.startsWith("Momentum") ? ' class="hl"' : "";
      const ci = r.Sharpe_CI_lo != null ? `${num(r.Sharpe_CI_lo)} to ${num(r.Sharpe_CI_hi)}` : "–";
      h += `<tr${hl}><td>${labels[r.period]}</td><td>${port(r.portfolio)}</td><td class="num ${cls(r.CAGR)}">${pct(r.CAGR, 1, true)}</td><td class="num">${pct(r.Vol)}</td><td class="num">${num(r.Sharpe)}</td><td class="num">${ci}</td><td class="num neg">${pct(r.MaxDD, 0)}</td><td class="num">${r["Turnover/yr"] != null ? num(r["Turnover/yr"], 1) + "×" : "–"}</td></tr>`;
    }
    t.innerHTML = h + `</tbody><caption>Highlighted row: the test that matters. "Worst fall" = maximum drawdown. Nifty 500 is a price index (excludes dividends).</caption>`;
  }

  function yearsTable() {
    const t = document.getElementById("years-table");
    let h = `<thead><tr><th>Year</th><th class="num">Momentum</th><th class="num">Nifty 500</th><th class="num">Difference</th></tr></thead><tbody>`;
    for (const r of M.years) {
      const d = r.Momentum - r.Nifty500;
      h += `<tr><td class="num" style="text-align:left">${r.year}${r.year >= 2020 ? ' <span class="sig no">unseen</span>' : ""}</td><td class="num ${cls(r.Momentum)}">${pct(r.Momentum, 1, true)}</td><td class="num ${cls(r.Nifty500)}">${pct(r.Nifty500, 1, true)}</td><td class="num ${cls(d)}">${num(d * 100, 1, true)} pts</td></tr>`;
    }
    t.innerHTML = h + "</tbody>";
  }

  // ---------- Cost slider -------------------------------------------------
  function costSlider() {
    const costs = M.costs, n500 = sumRow("OOS", "Nifty").CAGR;
    const input = document.getElementById("cost");
    const upd = () => {
      const r = costs[+input.value];
      document.getElementById("cost-label").textContent = (r.one_way_cost_bps / 100).toFixed(1) + "%";
      document.getElementById("cost-cagr").textContent = pct(r.CAGR, 1, true);
      document.getElementById("cost-sharpe").textContent = num(r.Sharpe);
      const d = document.getElementById("cost-diff");
      d.textContent = num((r.CAGR - n500) * 100, 1, true) + " pts";
      d.className = "seg-value " + cls(r.CAGR - n500);
      input.setAttribute("aria-valuetext", `${(r.one_way_cost_bps / 100).toFixed(1)}% cost: ${pct(r.CAGR)} a year`);
    };
    input.max = costs.length - 1;
    input.addEventListener("input", upd);
    upd();
  }

  // ---------- Alpha persistence (funds) ----------------------------------------
  function persistenceTable() {
    const t = document.getElementById("persist-table");
    const rows = F.persistence.filter((r) => r.ranking === "all");
    const lbl = { Q1: "Bottom 20%", Q2: "2nd", Q3: "3rd", Q4: "4th", Q5: "Top 20%", "Q5-Q1": "Top − bottom" };
    let h = `<thead><tr><th>Past alpha</th><th class="num">Return / yr</th><th class="num">Alpha after</th><th class="num">t</th></tr></thead><tbody>`;
    for (const r of rows) {
      const hl = r.portfolio === "Q5-Q1" ? ' class="hl"' : "";
      h += `<tr${hl}><td>${lbl[r.portfolio]}</td><td class="num">${r.portfolio === "Q5-Q1" ? "–" : pct(r.ann_return, 1, true)}</td><td class="num ${cls(r.alpha_ann)}">${pct(r.alpha_ann, 1, true)}</td><td class="num">${num(r.alpha_t)}</td></tr>`;
    }
    t.innerHTML = h + `</tbody><caption>Funds ranked by 4-factor alpha over the previous 3 years, every December 2015–2024; each group held for the next 12 months, equal weight. "Alpha after" is the group's yearly alpha over those holding years. ${rows[0].months} months, ${rows[0].period.replace("..", " to ")}. Alpha from the same four-factor model.</caption>`;
    const cn = F.persistence.find((r) => r.ranking === "category_neutral" && r.portfolio === "Q5-Q1");
    const rc = F.persistenceCorr;
    K["mf.pAlpha"] = pct(rows.find((r) => r.portfolio === "Q5-Q1").alpha_ann, 1, true);
    K["mf.pT"] = num(rows.find((r) => r.portfolio === "Q5-Q1").alpha_t);
    K["mf.pCnAlpha"] = pct(cn.alpha_ann, 1, true);
    K["mf.pCnT"] = num(cn.alpha_t);
    K["mf.pRho"] = num(rc.reduce((a, r) => a + r.spearman_all, 0) / rc.length);
    K["mf.pYears"] = `${rc.filter((r) => r.spearman_all > 0).length} of ${rc.length}`;
    document.querySelectorAll('[data-k^="mf.p"]').forEach((n) => (n.textContent = K[n.dataset.k] ?? n.textContent));
  }

  // ---------- Practitioner checks -------------------------------------------
  function practiceTables() {
    const n500 = sumRow("OOS", "Nifty").CAGR;
    const cap = document.getElementById("capacity-table");
    let h = `<thead><tr><th>Fund size</th><th class="num">Trade ÷ daily volume</th><th class="num">Return, k = 0.5</th><th class="num">Return, k = 1</th></tr></thead><tbody>`;
    for (const r of M.capacity) {
      const c = (v) => `<td class="num ${v > n500 ? "pos" : "neg"}">${pct(v, 1, true)}</td>`;
      h += `<tr><td class="num" style="text-align:left">₹${r.aum_crore.toLocaleString("en-IN")} Cr</td><td class="num">${num(r.median_trade_pct_adv, 1)}%</td>${c(r["OOS_CAGR_k0.5"])}${c(r["OOS_CAGR_k1.0"])}</tr>`;
    }
    cap.innerHTML = h + `</tbody><caption>Out-of-sample 2020–26. Green: still ahead of the Nifty 500 (${pct(n500)} a year). Trade ÷ daily volume is the median order as a share of the stock's usual daily traded value. Impact = k × daily volatility × √(that share), on top of the 0.2% cost.</caption>`;

    const fc = document.getElementById("fund-compare");
    const short = (n) => (n.startsWith("Strategy") ? "This strategy (top 15)" : n.startsWith("UTI") ? "UTI Nifty 200 Momentum 30 index fund" : "Nifty 500 index");
    let g = `<thead><tr><th>Portfolio</th><th class="num">Return / yr</th><th class="num">Vol.</th><th class="num">Worst fall</th></tr></thead><tbody>`;
    for (const r of M.fundCompare) {
      g += `<tr${r.name.startsWith("Strategy") ? ' class="hl"' : ""}><td>${short(r.name)}</td><td class="num ${cls(r.CAGR)}">${pct(r.CAGR, 1, true)}</td><td class="num">${pct(r.Vol)}</td><td class="num neg">${pct(r.MaxDD, 0)}</td></tr>`;
    }
    fc.innerHTML = g + `</tbody><caption>Month-end values, ${M.fundCompare[0].period.replace("..", " to ")}. The fund's NAV is after its fees and includes dividends; the strategy and the index are price returns.</caption>`;

    const dl = (x) => M.delisting.find((r) => r.delist_return === x && r.period === "FULL").CAGR;
    K["mom.delist0"] = pct(dl(0)); K["mom.delist100"] = pct(dl(-1));
    document.querySelectorAll('[data-k^="mom.delist"]').forEach((n) => (n.textContent = K[n.dataset.k]));
  }

  // ---------- Alpha comparison ---------------------------------------------
  function alphaCompare() {
    const box = document.getElementById("alpha-compare");
    const rows = [
      { label: "Today's list", r: f4(M.factorBiased), color: C.warn },
      { label: "Real history", r: f4(M.factorPit), color: C.accent },
    ];
    const max = Math.max(...rows.map((x) => x.r.alpha_annual)) * 1.1;
    box.innerHTML = rows.map(({ label, r, color }) => {
      const sig = Math.abs(r.alpha_t) > 2;
      return `<div class="cmp-row"><div class="cmp-label"><strong>${label}</strong><br><span class="sig ${sig ? "yes" : "no"}">${sig ? "looks significant" : "not significant"}</span></div>
        <div class="cmp-track" aria-hidden="true"><div class="cmp-bar" style="width:${(Math.max(r.alpha_annual, 0) / max) * 100}%;background:${color}"></div></div>
        <div class="cmp-val">${pct(r.alpha_annual, 1, true)}<small>t = ${num(r.alpha_t)}</small></div></div>`;
    }).join("");
  }

  // ---------- SVG helpers -------------------------------------------------
  const NS = "http://www.w3.org/2000/svg";
  const s = (tag, attrs = {}, text) => {
    const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    if (text != null) e.textContent = text;
    return e;
  };
  const scale = (d0, d1, r0, r1) => (v) => r0 + ((v - d0) / (d1 - d0)) * (r1 - r0);

  // ---------- Grid scatter ------------------------------------------------
  function gridChart() {
    const W = 520, H = 300, m = { l: 46, r: 16, t: 12, b: 40 };
    const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, class: "svgchart", role: "img", "aria-label": "Scatter of in-sample versus out-of-sample Sharpe for 12 variants" });
    const xs = scale(-0.1, 0.8, m.l, W - m.r), ys = scale(0.4, 1.1, H - m.b, m.t);
    for (let v = 0; v <= 0.8; v += 0.2) {
      svg.append(s("line", { x1: xs(v), x2: xs(v), y1: m.t, y2: H - m.b, stroke: C.line }));
      svg.append(s("text", { x: xs(v), y: H - m.b + 16, "text-anchor": "middle", "font-size": 11, fill: C.ink3 }, v.toFixed(1)));
    }
    for (let v = 0.4; v <= 1.1001; v += 0.1) {
      svg.append(s("line", { x1: m.l, x2: W - m.r, y1: ys(v), y2: ys(v), stroke: C.line }));
      svg.append(s("text", { x: m.l - 8, y: ys(v) + 4, "text-anchor": "end", "font-size": 11, fill: C.ink3 }, v.toFixed(1)));
    }
    svg.append(s("text", { x: (m.l + W - m.r) / 2, y: H - 6, "text-anchor": "middle", "font-size": 12, fill: C.ink2 }, "Sharpe, tuning years 2010–19 →"));
    svg.append(s("text", { x: 12, y: (m.t + H - m.b) / 2, "text-anchor": "middle", "font-size": 12, fill: C.ink2, transform: `rotate(-90 12 ${(m.t + H - m.b) / 2})` }, "Sharpe, unseen 2020–26 →"));
    const best = [...M.grid].sort((a, b) => b.IS_Sharpe - a.IS_Sharpe)[0];
    for (const g of M.grid) {
      const isBest = g === best;
      const c = s("circle", { cx: xs(g.IS_Sharpe), cy: ys(g.OOS_Sharpe), r: isBest ? 7 : 5.5, fill: g.trend_filter ? C.bg : C.accent, stroke: g.trend_filter ? C.neutral : C.accent, "stroke-width": 2, tabindex: 0 });
      const html = `<strong>Top ${g.n_hold}, ${g.signal === "volmom" ? "volatility-adjusted" : "raw"} momentum${g.trend_filter ? ", with cash rule" : ""}</strong><br>Tuning Sharpe ${num(g.IS_Sharpe)} · Unseen Sharpe ${num(g.OOS_Sharpe)}<br>Unseen return ${pct(g.OOS_CAGR, 1, true)} / yr${isBest ? "<br><em>Chosen version</em>" : ""}`;
      c.addEventListener("mousemove", (e) => showTip(e, html));
      c.addEventListener("mouseleave", hideTip);
      c.addEventListener("focus", () => { const b = c.getBoundingClientRect(); showTip({ clientX: b.right, clientY: b.top }, html); });
      c.addEventListener("blur", hideTip);
      svg.append(c);
      if (isBest) svg.append(s("text", { x: xs(g.IS_Sharpe) - 10, y: ys(g.OOS_Sharpe) - 10, "text-anchor": "end", "font-size": 11, fill: C.ink, "font-weight": 600 }, "chosen"));
    }
    const box = document.getElementById("grid-chart");
    box.append(svg);
    const lg = el("ul", { class: "legend", style: "margin-top:8px" });
    lg.innerHTML = `<li><span class="sw" style="height:10px;width:10px;border-radius:50%;background:${C.accent}"></span>Always invested</li><li><span class="sw" style="height:10px;width:10px;border-radius:50%;border:2px solid ${C.neutral};background:${C.bg}"></span>With "go to cash" rule</li>`;
    box.append(lg);
  }

  // ---------- t-stat histogram -------------------------------------------
  function tHist() {
    const T = F.tHist, W = 520, H = 280, m = { l: 36, r: 12, t: 14, b: 40 };
    const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, class: "svgchart", role: "img", "aria-label": "Histogram of fund alpha t-statistics versus zero-skill simulations" });
    const lo = T.bins[0], hi = T.bins[T.bins.length - 1];
    const ymax = Math.ceil(Math.max(...T.actual, ...T.null) / 5) * 5;
    const xs = scale(lo, hi, m.l, W - m.r), ys = scale(0, ymax, H - m.b, m.t);
    for (let v = 0; v <= ymax; v += 5) {
      svg.append(s("line", { x1: m.l, x2: W - m.r, y1: ys(v), y2: ys(v), stroke: C.line }));
      svg.append(s("text", { x: m.l - 6, y: ys(v) + 4, "text-anchor": "end", "font-size": 11, fill: C.ink3 }, v));
    }
    T.actual.forEach((c, i) => {
      const x0 = xs(T.bins[i]) + 1, x1 = xs(T.bins[i + 1]) - 1;
      const sig = T.bins[i] >= 2;
      const r = s("rect", { x: x0, y: ys(c), width: x1 - x0, height: ys(0) - ys(c), fill: sig ? C.accent : C.accent2, rx: 2 });
      const html = `t from ${num(T.bins[i], 1)} to ${num(T.bins[i + 1], 1)}<br>Real funds: <strong>${c}</strong><br>Zero-skill average: ${num(T.null[i], 1)}`;
      r.addEventListener("mousemove", (e) => showTip(e, html)); r.addEventListener("mouseleave", hideTip);
      svg.append(r);
    });
    const pts = T.null.map((c, i) => `${(xs(T.bins[i]) + xs(T.bins[i + 1])) / 2},${ys(c)}`).join(" ");
    svg.append(s("polyline", { points: pts, fill: "none", stroke: C.ink2, "stroke-width": 2, "stroke-dasharray": "4 3" }));
    svg.append(s("line", { x1: xs(2), x2: xs(2), y1: m.t, y2: H - m.b, stroke: C.ink, "stroke-width": 1.5 }));
    svg.append(s("text", { x: xs(2) + 6, y: m.t + 10, "font-size": 11, fill: C.ink, "font-weight": 600 }, "t = 2 (\"significant\")"));
    for (let v = lo; v <= hi; v += 1) svg.append(s("text", { x: xs(v), y: H - m.b + 16, "text-anchor": "middle", "font-size": 11, fill: C.ink3 }, num(v, 0)));
    svg.append(s("text", { x: (m.l + W - m.r) / 2, y: H - 6, "text-anchor": "middle", "font-size": 12, fill: C.ink2 }, "Alpha t-statistic (higher = more confident a fund beats its factors)"));
    const box = document.getElementById("t-hist");
    box.append(svg);
    const lg = el("ul", { class: "legend", style: "margin-top:8px" });
    lg.innerHTML = `<li><span class="sw" style="height:10px;background:${C.accent}"></span>Real funds</li><li><span class="sw dash" style="color:${C.ink2}"></span>If nobody had skill (simulated)</li>`;
    box.append(lg);
  }

  // ---------- category alpha ----------------------------------------------
  const CAT_ORDER = ["Large Cap", "Flexi Cap", "ELSS", "Mid Cap", "Small Cap"];
  function catChart() {
    const rows = CAT_ORDER.map((c) => F.categories.find((r) => r.category === c)).filter(Boolean);
    const W = 520, rowH = 44, m = { l: 92, r: 120, t: 8, b: 26 }, H = m.t + rowH * rows.length + m.b;
    const max = Math.max(...rows.map((r) => r.median_ff4_alpha_ann_pct)) * 1.1;
    const xs = scale(0, max, m.l, W - m.r);
    const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, class: "svgchart", role: "img", "aria-label": "Median alpha by fund category" });
    for (let v = 0; v <= max; v += 1) {
      svg.append(s("line", { x1: xs(v), x2: xs(v), y1: m.t, y2: H - m.b, stroke: C.line }));
      svg.append(s("text", { x: xs(v), y: H - 8, "text-anchor": "middle", "font-size": 11, fill: C.ink3 }, v + "%"));
    }
    rows.forEach((r, i) => {
      const y = m.t + i * rowH + 10, hgt = rowH - 20, v = r.median_ff4_alpha_ann_pct;
      const strong = r.share_ff4_t_gt_2 >= 0.5;
      svg.append(s("text", { x: m.l - 10, y: y + hgt / 2 + 4, "text-anchor": "end", "font-size": 13, fill: C.ink, "font-weight": 500 }, r.category));
      svg.append(s("rect", { x: xs(0), y, width: xs(v) - xs(0), height: hgt, rx: 4, fill: strong ? C.accent : C.accent2 }));
      svg.append(s("text", { x: xs(v) + 8, y: y + hgt / 2 + 4, "font-size": 12, fill: C.ink, "font-weight": 600 }, `+${v.toFixed(1)}%`));
      svg.append(s("text", { x: W - 4, y: y + hgt / 2 + 4, "text-anchor": "end", "font-size": 12, fill: C.ink2 }, `${r.n_ff4_t_gt_2} of ${r.n_funds} sig.`));
    });
    document.getElementById("cat-chart").append(svg);
  }

  // ---------- factor tilts --------------------------------------------------
  function tiltChart() {
    const rows = CAT_ORDER.map((c) => F.categories.find((r) => r.category === c)).filter(Boolean);
    const facs = [
      { k: "mean_MF", t: "Market", sub: "1 = moves with market", lo: 0, hi: 1.1 },
      { k: "mean_SMB", t: "Size", sub: "+ = small companies", lo: -0.2, hi: 0.5 },
      { k: "mean_HML", t: "Value", sub: "+ = cheap stocks", lo: -0.2, hi: 0.5 },
      { k: "mean_WML", t: "Momentum", sub: "+ = recent winners", lo: -0.2, hi: 0.5 },
    ];
    const box = document.getElementById("tilt-chart");
    box.classList.add("tilt-grid");
    for (const f of facs) {
      const W = 215, rowH = 28, m = { l: 66, r: 38, t: 44, b: 8 }, H = m.t + rowH * rows.length + m.b;
      const xs = scale(f.lo, f.hi, m.l, W - m.r);
      const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, class: "svgchart", role: "img", "aria-label": `${f.t} exposure by category` });
      svg.append(s("text", { x: 0, y: 16, "font-size": 14, "font-weight": 650, fill: C.ink }, f.t));
      svg.append(s("text", { x: 0, y: 32, "font-size": 11, fill: C.ink3 }, f.sub));
      svg.append(s("line", { x1: xs(0), x2: xs(0), y1: m.t - 4, y2: H - m.b, stroke: C.ink3 }));
      rows.forEach((r, i) => {
        const v = r[f.k], y = m.t + i * rowH + 6, h = rowH - 12;
        svg.append(s("text", { x: m.l - 8, y: y + h / 2 + 4, "text-anchor": "end", "font-size": 11, fill: C.ink2 }, r.category));
        const x0 = Math.min(xs(0), xs(v)), w = Math.abs(xs(v) - xs(0));
        svg.append(s("rect", { x: x0, y, width: Math.max(w, 1), height: h, rx: 3, fill: v >= 0 ? C.accent : C.warn, opacity: 0.85 }));
        const shown = Math.abs(v) < 0.005 ? 0 : v;   // avoid "−0.00"
        svg.append(s("text", { x: Math.max(xs(v), xs(0)) + 5, y: y + h / 2 + 4, "text-anchor": "start", "font-size": 11, fill: C.ink, "font-weight": 600 }, shown === 0 ? "0.00" : num(shown, 2, true)));
      });
      const wrap = el("div"); wrap.append(svg); box.append(wrap);
    }
  }

  // ---------- fund table ---------------------------------------------------
  function fundTable() {
    const t = document.getElementById("fund-table"), q = document.getElementById("fund-q"), cat = document.getElementById("fund-cat"), count = document.getElementById("fund-count");
    const cats = [...new Set(F.funds.map((f) => f.category))];
    cats.forEach((c) => cat.append(el("option", { value: c }, c)));
    const cols = [
      { k: "name", t: "Fund", num: false },
      { k: "category", t: "Category", num: false },
      { k: "ann_ret", t: "Return / yr", f: (v) => pct(v, 1, true), c: cls },
      { k: "ff4_alpha_ann", t: "Alpha / yr", f: (v) => pct(v, 1, true), c: cls },
      { k: "ff4_alpha_t", t: "Alpha t", f: (v) => num(v), c: (v) => (v > 2 ? "pos" : v < -2 ? "neg" : "") },
      { k: "ff4_SMB", t: "Size tilt", f: (v) => num(v, 2, true) },
      { k: "ff4_WML", t: "Momentum tilt", f: (v) => num(v, 2, true) },
      { k: "ff4_r2", t: "R²", f: (v) => num(v) },
    ];
    let sortK = "ff4_alpha_t", dir = -1;
    function render() {
      const term = q.value.trim().toLowerCase(), c = cat.value;
      const rows = F.funds.filter((f) => (!c || f.category === c) && (!term || f.name.toLowerCase().includes(term)))
        .sort((a, b) => (typeof a[sortK] === "string" ? a[sortK].localeCompare(b[sortK]) : a[sortK] - b[sortK]) * dir);
      let h = "<thead><tr>" + cols.map((col) => {
        const as = col.k === sortK ? (dir > 0 ? "ascending" : "descending") : "none";
        return `<th class="${col.num === false ? "" : "num"}" aria-sort="${as}"><button class="sort" data-k="${col.k}">${col.t}</button></th>`;
      }).join("") + "</tr></thead><tbody>";
      if (!rows.length) h += `<tr><td colspan="${cols.length}" class="empty">No funds match “${q.value}”. Try another name or clear the category filter.</td></tr>`;
      for (const r of rows) {
        h += "<tr>" + cols.map((col) => {
          if (col.num === false) return `<td class="${col.k === "name" ? "name" : ""}">${r[col.k]}</td>`;
          return `<td class="num ${col.c ? col.c(r[col.k]) : ""}">${col.f(r[col.k])}</td>`;
        }).join("") + "</tr>";
      }
      t.innerHTML = h + `</tbody><caption>Alpha = yearly return not explained by market, size, value and momentum (IIM Ahmedabad factors), after fees. Green t-stat = above 2. Index funds included for comparison.</caption>`;
      count.textContent = `${rows.length} of ${F.funds.length} funds`;
    }
    t.addEventListener("click", (e) => {
      const b = e.target.closest("button.sort"); if (!b) return;
      if (b.dataset.k === sortK) dir *= -1; else { sortK = b.dataset.k; dir = typeof F.funds[0][sortK] === "string" ? 1 : -1; }
      render();
      t.querySelector(`button.sort[data-k="${sortK}"]`)?.focus();
    });
    q.addEventListener("input", render);
    cat.addEventListener("change", render);
    render();
  }

  // ---------- nav + reveal --------------------------------------------------
  function navSpy() {
    const links = [...document.querySelectorAll(".nav-links a")];
    const map = new Map(links.map((a) => [a.getAttribute("href").slice(1), a]));
    if (!("IntersectionObserver" in window)) return;
    const io = new IntersectionObserver((ents) => ents.forEach((en) => {
      if (en.isIntersecting) { links.forEach((l) => l.removeAttribute("aria-current")); map.get(en.target.id)?.setAttribute("aria-current", "true"); }
    }), { rootMargin: "-45% 0px -50% 0px" });
    map.forEach((_, id) => { const s = document.getElementById(id); if (s) io.observe(s); });
  }
  function reveal() {
    const items = document.querySelectorAll(".reveal");
    if (!("IntersectionObserver" in window)) return;   // content stays visible
    document.documentElement.classList.add("js-reveal");  // hide only once the observer is running
    const io = new IntersectionObserver((ents) => ents.forEach((en) => { if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); } }), { rootMargin: "0px 0px -8% 0px" });
    items.forEach((i) => io.observe(i));
  }

  const run = (fn) => { try { fn(); } catch (err) { console.error(fn.name, err); } };
  if (M) [biasChart, strategyCharts, summaryTable, yearsTable, costSlider, alphaCompare, gridChart].forEach(run);
  if (M && M.capacity && document.getElementById("capacity-table")) run(practiceTables);
  if (F && F.persistence && document.getElementById("persist-table")) run(persistenceTable);
  if (F) [tHist, catChart, tiltChart, fundTable].forEach(run);
  [navSpy, reveal].forEach(run);
})();
