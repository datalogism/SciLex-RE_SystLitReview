/* SciLEx RE explorer: the citation network of the review (backbone view of explore.html, with the
 * SciLEx-dashboard filters and notices of index.html) and the performances board of SciLEx
 * (scilex/gui/components/results_board.py), in one page. Data: the JSON inlined by build_explorer.py. */
(function () {
  "use strict";
  const d3 = window.d3;
  const DATA = JSON.parse(document.getElementById("data").textContent);
  const $ = (id) => document.getElementById(id);
  function el(tag, cls, parent, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    if (parent) parent.appendChild(n);
    return n;
  }
  const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const norm = (v) => String(v).trim().toLowerCase();
  // grouping key of a name, as SciLEx's results_board.norm: case, spaces and punctuation ignored
  const nkey = (s) => String(s == null ? "" : s).replace(/[^\p{L}\p{N}]+/gu, "").toLowerCase();

  // -- views and address --------------------------------------------------------
  let view = null;
  function setHash(h) {
    try { history.replaceState(null, "", h ? "#" + h : location.pathname + location.search); } catch (e) { /* file:// */ }
  }
  function show(v) {
    view = v;
    $("view-net").hidden = v !== "net";
    $("view-perf").hidden = v !== "perf";
    document.querySelectorAll(".ex-tab").forEach((b) => b.classList.toggle("on", b.dataset.view === v));
    if (v === "net") net.shown(); else board.shown();
  }
  document.querySelectorAll(".ex-tab").forEach((b) => { b.onclick = () => show(b.dataset.view); });
  $("built").textContent = "Page built on " + DATA.built + ".";

  // =============================================================================
  // citation network
  // =============================================================================
  function Network() {
    const TYPE_COLOUR = { "Model or Method": "#68ad36", Dataset: "#ff743e", Benchmark: "#984ea3", "Review or State of the art": "#00b7da" };
    const OTHER = "#9498a0", WORK = "#c8c8c8", WORK_NEAR = "#8a8f96";
    const ROWS = 8;
    const DEFAULT_CARDS = ["year", "TASK", "DOMAIN", "LANG", "BACKBONE_FAMILY", "LLM_ROLE", "EVAL_SETTING", "DATASET_EVAL", "access"];
    const HIDDEN_DIMS = new Set(["KEEP", "EXCLUSION", "INCLUSION_EXCEPTION", "KEY_FINDINGS"]);
    const BUILTIN = {
      year: { name: "Publication year" },
      access: { name: "Access", get: (p) => [p.n.access] },
      code: { name: "Code available", get: (p) => [p.n.code ? "yes" : "no"] },
      itemType: { name: "Item type", get: (p) => [p.n.itemType || "(none)"] },
      origin: { name: "Origin", get: (p) => [p.origin] },
      results: { name: "Reports scores", get: (p) => [board.ofPaper(p.n.key) ? "yes" : "no"] },
    };
    const ACCESS_COLORS = { "open (PDF)": "positive", open: "positive", restricted: "negative", unknown: "grey" };
    const grid = new Map(DATA.grid.map((g) => [g.tag, g]));

    // -- papers, cited or citing works, links ---------------------------------------
    const papers = DATA.papers.map((nd, i) => {
      const n = nd.notice;
      const dims = new Map(), raw = new Map();
      n.tags.forEach((t) => {
        const k = t.indexOf(":");
        if (k < 1) return;
        const dim = t.slice(0, k), v = t.slice(k + 1).trim();
        if (!v) return;
        if (!dims.has(dim)) { dims.set(dim, new Set()); raw.set(dim, []); }
        dims.get(dim).add(norm(v)); raw.get(dim).push(v);
      });
      return {
        i, label: nd.label, n, dims, raw, x: nd.x, y: nd.y, origin: nd.origin,
        year: parseInt(n.year, 10) || null, types: n.types, type: n.types[0],
        in_corpus: nd.in_corpus, citations: nd.indeg, pagerank: nd.pagerank,
        search: (n.title + " " + n.authors + " " + nd.label + " " + n.venue).toLowerCase(),
        out: [], inn: [],
      };
    });
    const WK = DATA.works;
    const works = WK.doi.map((doi, i) => ({
      w: true, doi, label: doi, x: WK.x[i], y: WK.y[i], citations: WK.indeg[i],
      r: 0.8 + 0.55 * Math.log1p(WK.indeg[i]), cites: [], citedBy: [], lit: true,
    }));
    const all = papers.concat(works);
    const links = [];
    for (let i = 0; i < DATA.edges.length; i += 2) {
      const s = all[DATA.edges[i]], t = all[DATA.edges[i + 1]];
      const core = !s.w && !t.w;
      links.push({ s, t, core });
      if (core) { s.out.push(t); t.inn.push(s); }
      else if (s.w && !t.w) s.cites.push(t);
      else if (t.w && !s.w) t.citedBy.push(s);
    }
    const byKey = new Map(papers.filter((p) => p.n.key).map((p) => [p.n.key, p]));
    const colourOf = (p) => TYPE_COLOUR[p.type] || OTHER;
    const typeCounts = d3.rollup(papers, (v) => v.length, (p) => p.type);
    const allTypes = [...new Set(papers.flatMap((p) => p.types))]
      .sort((a, b) => (typeCounts.get(b) || 0) - (typeCounts.get(a) || 0));

    // -- filter state -----------------------------------------------------------------
    const state = { types: new Set(), facets: new Map(), years: null, search: "", subset: null, selected: null };
    const valuesOf = (p, f) => {
      if (f === "year") return p.year ? [p.year] : [];
      if (BUILTIN[f] && BUILTIN[f].get) return BUILTIN[f].get(p).map(norm);
      return p.dims.has(f) ? [...p.dims.get(f)] : [];
    };
    function passes(p, except) {
      if (except !== "type" && state.types.size && p.types.every((t) => state.types.has(t))) return false;
      if (except !== "year" && state.years && !(p.year && p.year >= state.years[0] && p.year <= state.years[1])) return false;
      if (state.search && !p.search.includes(state.search)) return false;
      if (state.subset && !state.subset.set.has(p)) return false;
      for (const [f, sel] of state.facets) {
        if (f === except || !sel.size) continue;
        if (!valuesOf(p, f).some((x) => sel.has(x))) return false;
      }
      return true;
    }
    let on = new Set();
    function update() {
      on = new Set(papers.filter((p) => passes(p)));
      const filtered = on.size < papers.length;
      works.forEach((w) => { w.lit = !filtered || w.cites.some((p) => on.has(p)) || w.citedBy.some((p) => on.has(p)); });
      cards.forEach((c) => c.redraw());
      drawLegend(); drawChips(); drawStats();
      $("neighbours").disabled = !state.selected || state.selected.w;
      draw();
    }
    const visible = (p) => (p.w ? $("works").checked && (!$("hide").checked || p.lit) : !$("hide").checked || on.has(p));

    // -- stats tiles -------------------------------------------------------------------
    function drawStats() {
      const box = $("stats");
      box.innerHTML = "";
      const shownLinks = links.filter((l) => l.core && on.has(l.s) && on.has(l.t)).length;
      const tiles = [["Papers", on.size + (on.size < papers.length ? " / " + papers.length : "")],
        ["Citation links between them", shownLinks.toLocaleString("en")],
        ...allTypes.map((t) => [t, papers.filter((p) => on.has(p) && p.types.includes(t)).length]),
        ["Cited or citing works shown", works.filter(visible).length.toLocaleString("en")]];
      tiles.forEach(([label, v]) => {
        const t = el("div", "sx-tile", box);
        el("div", "sx-value", t, String(v)); el("div", "sx-label", t, label);
      });
    }

    // -- legend (filter by type) -------------------------------------------------------
    let clickTimer = null;
    function drawLegend() {
      const box = $("legend");
      box.innerHTML = "";
      allTypes.forEach((t) => {
        const k = el("span", "sx-key" + (state.types.has(t) ? " off" : ""), box);
        k.title = "Click: hide/show these papers. Double-click: keep only them.";
        el("span", "sx-dot", k).style.background = TYPE_COLOUR[t] || OTHER;
        el("span", "sx-name", k, t);
        el("span", "sx-n", k, String(papers.filter((p) => p.types.includes(t) && passes(p, "type")).length));
        k.onclick = () => {
          clearTimeout(clickTimer);
          clickTimer = setTimeout(() => { state.types.has(t) ? state.types.delete(t) : state.types.add(t); update(); }, 220);
        };
        k.ondblclick = () => {
          clearTimeout(clickTimer);
          state.types = new Set(allTypes.filter((o) => o !== t));
          update();
        };
      });
      const k = el("span", "sx-key", box);
      k.style.cursor = "default";
      el("span", "sx-dot", k).style.background = WORK;
      el("span", "sx-name", k, "Cited or citing work (outside the review)");
      el("span", "sx-n", k, String(works.length));
    }

    // -- active filter chips -----------------------------------------------------------
    const facetName = (f) => (BUILTIN[f] ? BUILTIN[f].name : f);
    function drawChips() {
      const box = $("chips");
      box.innerHTML = "";
      const add = (text, clear) => {
        const c = el("span", "sx-chip", box, text + " ×");
        c.title = "Remove this filter";
        c.onclick = () => { clear(); update(); };
      };
      if (state.types.size) add("Hidden types: " + [...state.types].join(", "), () => state.types.clear());
      if (state.years) add("Years " + state.years[0] + "–" + state.years[1], () => { state.years = null; yearCard.clearBrush(); });
      if (state.search) add("Search: " + state.search, () => { state.search = ""; $("search").value = ""; });
      if (state.subset) add(state.subset.label, () => { state.subset = null; });
      for (const [f, sel] of state.facets) {
        if (!sel.size) continue;
        add(facetName(f) + ": " + [...sel].map((v) => displayOf(f, v)).join(" or "), () => state.facets.delete(f));
      }
      if (!box.children.length) el("span", "", box, "No filter: all papers of the review are shown.");
      $("reset").disabled = !box.querySelector(".sx-chip");
    }
    $("reset").onclick = () => {
      state.types.clear(); state.facets.clear(); state.years = null; state.search = ""; state.subset = null;
      $("search").value = ""; yearCard.clearBrush(); update();
    };

    // display spelling of a normalised value: the most frequent raw spelling
    const spellings = new Map();
    function displayOf(f, v) {
      if (f === "year" || BUILTIN[f]) return v;
      if (!spellings.has(f)) {
        const m = new Map();
        papers.forEach((p) => (p.raw.get(f) || []).forEach((r) => {
          const k = norm(r); const c = m.get(k) || new Map();
          c.set(r, (c.get(r) || 0) + 1); m.set(k, c);
        }));
        spellings.set(f, new Map([...m].map(([k, c]) => [k, [...c.entries()].sort((a, b) => b[1] - a[1])[0][0]])));
      }
      return spellings.get(f).get(v) || v;
    }
    function toggleValue(f, v) {
      if (!state.facets.has(f)) state.facets.set(f, new Set());
      const sel = state.facets.get(f);
      sel.has(v) ? sel.delete(v) : sel.add(v);
      if (!sel.size) state.facets.delete(f);
      if (!cards.some((c) => c.facet === f)) addCard(f);
      update();
    }

    // -- facet cards -------------------------------------------------------------------
    const cards = [];
    const facetBox = $("facets");
    function addCard(f) {
      if (cards.some((c) => c.facet === f)) return;
      const c = f === "year" ? yearCard : barCard(f);
      cards.push(c);
      facetBox.appendChild(c.node);
      c.redraw();
      fillAddSelect();
    }
    function cardShell(f, title, tip) {
      const node = el("div", "sx-card");
      const head = el("div", "sx-card-head", node);
      const t = el("div", "sx-title", head, title);
      if (tip) t.title = tip;
      const x = el("span", "sx-close", head, "×");
      x.title = "Remove this card (and its filter)";
      x.onclick = () => {
        const k = cards.findIndex((c) => c.facet === f);
        if (k >= 0) cards.splice(k, 1);
        node.remove();
        if (f === "year") { state.years = null; yearCard.clearBrush(); } else state.facets.delete(f);
        fillAddSelect(); update();
      };
      return node;
    }
    function barCard(f) {
      const g = grid.get(f);
      const node = cardShell(f, facetName(f) + (g ? " · " + g.group : ""), g ? g.detail : "");
      const body = el("div", "", node);
      const more = el("button", "sx-more", node, "Show all");
      let allRows = false;
      more.onclick = () => { allRows = !allRows; redraw(); };
      function redraw() {
        const counts = new Map();
        papers.forEach((p) => { if (passes(p, f)) valuesOf(p, f).forEach((v) => counts.set(v, (counts.get(v) || 0) + 1)); });
        const sel = state.facets.get(f) || new Set();
        sel.forEach((v) => { if (!counts.has(v)) counts.set(v, 0); });
        const rows = [...counts.entries()].sort((a, b) => b[1] - a[1] || String(a[0]).localeCompare(String(b[0])));
        const shown = allRows ? rows : rows.slice(0, ROWS);
        const max = d3.max(rows, (r) => r[1]) || 1;
        body.innerHTML = "";
        if (!rows.length) el("div", "sx-xs", body, "No value among the papers shown.");
        shown.forEach(([v, c]) => {
          const r = el("div", "sx-row" + (sel.has(v) ? " on" : sel.size ? " off" : ""), body);
          const name = el("span", "sx-name", r, displayOf(f, v));
          name.title = displayOf(f, v);
          const track = el("span", "sx-track", r);
          el("span", "sx-fill", track).style.width = (100 * c / max) + "%";
          el("span", "sx-count", r, String(c));
          r.onclick = () => toggleValue(f, v);
        });
        more.style.display = rows.length > ROWS ? "" : "none";
        more.textContent = allRows ? "Show fewer" : "Show all " + rows.length;
      }
      return { facet: f, node, redraw };
    }
    const yearCard = (function () {
      const node = cardShell("year", "Publication year (drag to select a range)");
      const W = 320, H = 120, M = { l: 26, r: 6, t: 6, b: 18 };
      const svg = d3.select(node).append("svg").attr("class", "sx-svg").attr("viewBox", `0 0 ${W} ${H}`);
      const years = papers.map((p) => p.year).filter(Boolean);
      const lo = d3.min(years), hi = d3.max(years);
      const x = d3.scaleBand().domain(d3.range(lo, hi + 1)).range([M.l, W - M.r]).padding(0.15);
      const y = d3.scaleLinear().range([H - M.b, M.t]);
      const gx = svg.append("g").attr("transform", `translate(0,${H - M.b})`);
      const gy = svg.append("g").attr("transform", `translate(${M.l},0)`);
      const bars = svg.append("g");
      const brush = d3.brushX().extent([[M.l, M.t], [W - M.r, H - M.b]]).on("end", (e) => {
        if (!e.sourceEvent) return;
        if (!e.selection) { state.years = null; update(); return; }
        const inside = x.domain().filter((yr) => { const c = x(yr) + x.bandwidth() / 2; return c >= e.selection[0] && c <= e.selection[1]; });
        state.years = inside.length ? [inside[0], inside[inside.length - 1]] : null;
        update();
      });
      const gb = svg.append("g").call(brush);
      gx.call(d3.axisBottom(x).tickValues(x.domain().filter((yr) => yr % 5 === 0)).tickSizeOuter(0));
      function redraw() {
        const counts = d3.rollup(papers.filter((p) => p.year && passes(p, "year")), (v) => v.length, (p) => p.year);
        y.domain([0, d3.max(counts.values()) || 1]).nice();
        gy.call(d3.axisLeft(y).ticks(3).tickSizeOuter(0));
        bars.selectAll("rect").data(x.domain()).join("rect")
          .attr("class", (yr) => "sx-mark" + (state.years && (yr < state.years[0] || yr > state.years[1]) ? " off" : ""))
          .attr("x", (yr) => x(yr)).attr("width", x.bandwidth())
          .attr("y", (yr) => y(counts.get(yr) || 0)).attr("height", (yr) => y(0) - y(counts.get(yr) || 0))
          .selectAll("title").data((yr) => [yr]).join("title").text((yr) => yr + ": " + (counts.get(yr) || 0) + " papers");
      }
      return { facet: "year", node, redraw, clearBrush: () => gb.call(brush.move, null) };
    })();
    function fillAddSelect() {
      const s = $("addfacet");
      s.innerHTML = "";
      el("option", "", s, "Add a filter…").value = "";
      const used = new Set(cards.map((c) => c.facet));
      const present = new Set(papers.flatMap((p) => [...p.dims.keys()]));
      const meta = el("optgroup", "", s); meta.label = "Paper";
      Object.keys(BUILTIN).filter((f) => !used.has(f)).forEach((f) => { el("option", "", meta, BUILTIN[f].name).value = f; });
      d3.groups(DATA.grid.filter((g) => present.has(g.tag) && !HIDDEN_DIMS.has(g.tag) && !used.has(g.tag)), (g) => g.group)
        .forEach(([group, dims]) => {
          const og = el("optgroup", "", s); og.label = "Annotation · " + group;
          dims.forEach((g) => { const o = el("option", "", og, g.tag); o.value = g.tag; o.title = g.detail; });
        });
    }
    $("addfacet").onchange = (e) => { if (e.target.value) { addCard(e.target.value); update(); } };

    // -- canvas ------------------------------------------------------------------------
    const canvas = $("canvas"), tip = $("tip"), wrap = canvas.parentNode;
    let transform = d3.zoomIdentity, W = 0, H = 0, fitted = false;
    const sizeSel = $("size");
    let radius = () => 4;
    function scales() {
      const m = sizeSel.value;
      if (m === "default") { radius = (p) => (p.w ? p.r : 2.2 + 1.6 * Math.log1p(p.citations)); return; }
      const r = d3.scaleSqrt().domain([0, d3.max(papers, (p) => p[m]) || 1]).range([2.5, 16]);
      radius = (p) => (p.w ? p.r : r(p[m]));
    }
    function resize() {
      const ratio = window.devicePixelRatio || 1;
      W = wrap.clientWidth;
      if (!W) return;
      H = Math.max(420, Math.round(window.innerHeight * 0.72));
      canvas.width = W * ratio; canvas.height = H * ratio;
      canvas.style.width = W + "px"; canvas.style.height = H + "px";
    }
    function draw() {
      if (!W) return;
      const ctx = canvas.getContext("2d"), ratio = window.devicePixelRatio || 1, k = transform.k;
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
      ctx.clearRect(0, 0, W, H);
      ctx.save();
      ctx.translate(transform.x, transform.y); ctx.scale(k, k);
      const sel = state.selected, hide = $("hide").checked;
      // links, in four strokes: to works, between review papers (lit / filtered out), touching the selection
      const path = { work: new Path2D(), lit: new Path2D(), off: new Path2D(), touch: new Path2D() };
      const near = new Set(sel ? [sel] : []);
      links.forEach((l) => {
        if (!visible(l.s) || !visible(l.t)) return;
        const isLit = on.has(l.s) && on.has(l.t);
        if (l.core && hide && !isLit) return;
        let p = l.core ? (isLit ? path.lit : path.off) : path.work;
        if (sel && (l.s === sel || l.t === sel)) { p = path.touch; near.add(l.s); near.add(l.t); }
        p.moveTo(l.s.x, l.s.y); p.lineTo(l.t.x, l.t.y);
      });
      ctx.lineWidth = 0.5 / k; ctx.strokeStyle = css("--sx-edge-work"); ctx.stroke(path.work);
      ctx.lineWidth = 0.7 / k; ctx.strokeStyle = css("--sx-edge-off"); ctx.stroke(path.off);
      ctx.strokeStyle = css("--sx-edge"); ctx.stroke(path.lit);
      ctx.lineWidth = 1.4 / k; ctx.strokeStyle = "rgba(255,114,92,0.85)"; ctx.stroke(path.touch);
      // cited or citing works, then review papers (larger ones on top)
      if ($("works").checked) {
        const plain = new Path2D(), close = new Path2D();
        works.forEach((w) => {
          if (!visible(w)) return;
          const p = near.has(w) ? close : plain;
          p.moveTo(w.x + w.r, w.y); p.arc(w.x, w.y, w.r, 0, 2 * Math.PI);
        });
        ctx.fillStyle = WORK; ctx.globalAlpha = sel ? 0.5 : 0.9; ctx.fill(plain);
        ctx.fillStyle = WORK_NEAR; ctx.globalAlpha = 1; ctx.fill(close);
        if (sel && sel.w) { ctx.lineWidth = 2 / k; ctx.strokeStyle = css("--sx-fg"); ctx.beginPath(); ctx.arc(sel.x, sel.y, sel.r + 1 / k, 0, 2 * Math.PI); ctx.stroke(); }
      }
      const order = papers.filter(visible).sort((a, b) => radius(a) - radius(b));
      const cardColour = css("--sx-card");
      order.forEach((p) => {
        ctx.globalAlpha = on.has(p) ? (sel && !near.has(p) ? 0.35 : 1) : 0.12;
        ctx.fillStyle = colourOf(p);
        ctx.beginPath(); ctx.arc(p.x, p.y, radius(p), 0, 2 * Math.PI); ctx.fill();
        ctx.lineWidth = 0.8 / k; ctx.strokeStyle = cardColour; ctx.stroke();
        if (p === sel) { ctx.globalAlpha = 1; ctx.lineWidth = 2.5 / k; ctx.strokeStyle = css("--sx-fg"); ctx.stroke(); }
      });
      ctx.globalAlpha = 1;
      ctx.restore();
      if ($("labels").checked) drawLabels(ctx, order, near);
    }
    function drawLabels(ctx, order, near) {
      const sel = state.selected, boxes = [];
      ctx.font = "11px Roboto, 'Segoe UI', Arial, sans-serif";
      ctx.textBaseline = "middle";
      const fg = css("--sx-label"), halo = css("--sx-card");
      const cand = order.filter((p) => on.has(p)).reverse();
      if (sel) cand.sort((a, b) => near.has(b) - near.has(a));
      cand.forEach((p) => {
        const r = radius(p) * transform.k;
        if (!(sel && near.has(p)) && r < 6.5) return;
        const sx = transform.applyX(p.x) + r + 3, sy = transform.applyY(p.y);
        if (sx > W || sx < -200 || sy < 0 || sy > H) return;
        const w = ctx.measureText(p.label).width, b = [sx, sy - 7, sx + w, sy + 7];
        if (boxes.some((o) => b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1])) return;
        boxes.push(b);
        ctx.lineWidth = 3; ctx.strokeStyle = halo; ctx.strokeText(p.label, sx, sy);
        ctx.fillStyle = fg; ctx.fillText(p.label, sx, sy);
      });
    }
    function find(ev) {
      const rect = canvas.getBoundingClientRect();
      const [x, y] = transform.invert([ev.clientX - rect.left, ev.clientY - rect.top]);
      const slack = 4 / transform.k;
      let best = null, dist = Infinity;
      const look = (list) => list.forEach((p) => {
        if (!visible(p)) return;
        const d = Math.hypot(p.x - x, p.y - y);
        if (d < radius(p) + slack && d < dist) { best = p; dist = d; }
      });
      look(papers);
      if (!best && $("works").checked) look(works);
      return best;
    }
    const zoom = d3.zoom().scaleExtent([0.1, 40]).on("zoom", (e) => { transform = e.transform; draw(); });
    const cv = d3.select(canvas).call(zoom).on("dblclick.zoom", null);
    function fit(animate) {
      if (!W) return;
      let pts = papers.filter((p) => on.has(p));
      if (!pts.length) pts = papers;
      const [x0, x1] = d3.extent(pts, (p) => p.x), [y0, y1] = d3.extent(pts, (p) => p.y);
      const k = Math.min(12, 0.9 * Math.min(W / Math.max(x1 - x0, 1), H / Math.max(y1 - y0, 1)));
      const t = d3.zoomIdentity.translate(W / 2 - k * (x0 + x1) / 2, H / 2 - k * (y0 + y1) / 2).scale(k);
      (animate ? cv.transition().duration(450) : cv).call(zoom.transform, t);
    }
    document.querySelectorAll("[data-zoom]").forEach((b) => {
      b.onclick = () => {
        const z = b.dataset.zoom;
        if (z === "fit") fit(true); else cv.transition().duration(250).call(zoom.scaleBy, z === "in" ? 1.5 : 1 / 1.5);
      };
    });
    cv.on("mousemove", (ev) => {
      const p = find(ev);
      canvas.style.cursor = p ? "pointer" : "grab";
      if (!p) { tip.style.display = "none"; return; }
      const rect = wrap.getBoundingClientRect();
      tip.textContent = p.w
        ? `${p.doi} — cited by ${p.citedBy.length} and citing ${p.cites.length} review papers`
        : `${p.n.title} (${p.n.year || "?"}) — ${p.out.length + p.inn.length} links with review papers`;
      tip.style.display = "block";
      tip.style.left = Math.max(0, Math.min(ev.clientX - rect.left + 12, W - 300)) + "px";
      tip.style.top = (ev.clientY - rect.top + 12) + "px";
    }).on("mouseleave", () => { tip.style.display = "none"; })
      .on("click", (ev) => { select(find(ev)); });

    // -- notice (read-only Explore card) ----------------------------------------------
    function select(p, centre) {
      state.selected = p || null;
      if (view === "net") setHash(p && !p.w && p.n.key ? "net/" + encodeURIComponent(p.n.key) : "net");
      p && p.w ? workNotice(p) : notice(p);
      $("neighbours").disabled = !p || p.w;
      if (p && centre && W) cv.transition().duration(450).call(zoom.translateTo, p.x, p.y);
      draw();
    }
    $("neighbours").onclick = () => {
      const p = state.selected;
      if (!p || p.w) return;
      state.subset = { set: new Set([p, ...p.out, ...p.inn]), label: "Neighbours of " + p.label };
      update(); fit(true);
    };
    function badge(parent, text, colour, title) {
      const b = el("span", "sx-badge " + colour, parent, text);
      if (title) b.title = title;
      return b;
    }
    function chip(parent, text, onclick, title) {
      const c = el("span", "sx-tagchip" + (onclick ? " click" : ""), parent, text);
      if (title) c.title = title;
      if (onclick) c.onclick = onclick;
      return c;
    }
    function paperList(parent, label, list) {
      if (!list.length) return;
      el("div", "sx-flabel", parent, label + " (" + list.length + ")");
      const ul = el("div", "sx-plist", parent);
      list.slice().sort((a, b) => (b.year || 0) - (a.year || 0)).forEach((q) => {
        const a = el("a", "", ul); a.href = "#net/" + encodeURIComponent(q.n.key || q.label);
        el("span", "sx-dot", a).style.background = colourOf(q);
        el("span", "", a, q.n.title || q.label);
        el("span", "sx-py", a, q.n.year || "");
        a.onclick = (e) => { e.preventDefault(); select(q, true); };
      });
    }
    function workNotice(w) {
      const box = $("notice");
      box.innerHTML = "";
      el("span", "sx-xs", box, "Cited or citing work, outside the review");
      el("div", "sx-ntitle", box, w.doi).style.overflowWrap = "anywhere";
      const ls = el("div", "sx-links", box);
      const a = el("a", "", ls, "Open the DOI"); a.href = "https://doi.org/" + w.doi; a.target = "_blank"; a.rel = "noopener";
      el("div", "sx-xs", box, "Citing works (network): " + w.citations);
      const net = el("details", "sx-exp", box); net.open = true;
      el("summary", "", net, `Links with the review (cites ${w.cites.length}, cited by ${w.citedBy.length})`);
      paperList(net, "Cites", w.cites);
      paperList(net, "Cited by", w.citedBy);
      box.scrollTop = 0;
    }
    function notice(p) {
      const box = $("notice");
      box.innerHTML = "";
      if (!p) { el("div", "sx-empty", box, "Select a paper to read its notice."); return; }
      const n = p.n;
      el("span", "sx-xs", box, p.label);
      el("div", "sx-ntitle", box, n.title || "(no title)");
      if (n.authors) el("div", "sx-nauthors", box, n.authors);
      const meta = [n.year, n.venue, n.itemType].filter(Boolean).join(" · ");
      if (meta) el("div", "sx-nmeta", box, meta);
      const badges = el("div", "sx-row", box);
      n.types.forEach((t) => badge(badges, t, "primary", "Paper type (PAPER_TYPE tag)"));
      badge(badges, n.access, ACCESS_COLORS[n.access] || "grey", "Access");
      if (n.code) badge(badges, "code", "secondary");
      if (!n.doi) badge(badges, "no DOI", "warning");
      badge(badges, p.origin, "plain", "First version of the review, or added by the revision");
      if (n.links.length) {
        const ls = el("div", "sx-links", box);
        n.links.forEach(([label, url]) => {
          const a = el("a", "", ls, label); a.href = url;
          if (!url.startsWith("zotero:")) { a.target = "_blank"; a.rel = "noopener"; }
        });
      }
      if (n.counts.length) el("div", "sx-xs", box, n.counts.map(([k, v]) => k + ": " + v).join(" · "));
      const ab = el("details", "sx-exp", box); ab.open = true;
      el("summary", "", ab, "Abstract");
      el("div", "sx-abstract", ab, n.abstract || "No abstract.");
      // scores the paper reports (Performances view)
      const res = board.ofPaper(n.key);
      if (res) {
        const rs = el("details", "sx-exp", box); rs.open = true;
        el("summary", "", rs, `Reported results (${res.scores} scores on ${res.datasets.length} datasets)`);
        const d = el("div", "sx-dim", rs);
        el("div", "sx-dname", d, "Datasets");
        const dv = el("div", "sx-row", d);
        res.datasets.forEach((x) => chip(dv, x.label + " · " + x.n, () => board.open(x.key, null), "Open the leaderboard of " + x.label));
        if (res.systems.length) {
          const s = el("div", "sx-dim", rs);
          el("div", "sx-dname", s, "Own systems");
          const sv = el("div", "sx-row", s);
          res.systems.forEach((x) => chip(sv, x.label, () => board.open(null, x.key), "Every score reported for " + x.label));
        }
      }
      // annotations grouped by dimension (grid order)
      const dims = [...p.raw.keys()].filter((d) => d !== "KEEP");
      const rank = (d) => (grid.has(d) ? DATA.grid.findIndex((g) => g.tag === d) : 1000);
      dims.sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
      const an = el("details", "sx-exp", box); an.open = true;
      el("summary", "", an, `Annotations (${dims.length} dimensions)`);
      if (!dims.length) el("div", "sx-xs", an, "No annotation yet.");
      dims.forEach((d) => {
        const row = el("div", "sx-dim", an);
        const name = el("div", "sx-dname", row, d);
        if (grid.has(d)) name.title = grid.get(d).detail;
        const vals = el("div", "sx-row", row);
        [...new Set(p.raw.get(d))].forEach((v) => chip(vals, v, () => toggleValue(d, norm(v)), "Filter on " + d + ":" + v));
      });
      // citations with the other review papers
      const net = el("details", "sx-exp", box); net.open = true;
      el("summary", "", net, `In the review's citation network (cites ${p.out.length}, cited by ${p.inn.length})`);
      paperList(net, "Cites", p.out);
      paperList(net, "Cited by", p.inn);
      box.scrollTop = 0;
    }

    // -- controls ----------------------------------------------------------------------
    sizeSel.onchange = () => { scales(); draw(); };
    $("hide").onchange = () => { drawStats(); draw(); };
    $("works").onchange = () => { drawStats(); draw(); };
    $("labels").onchange = draw;
    let searchTimer = null;
    $("search").oninput = (e) => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => { state.search = e.target.value.trim().toLowerCase(); update(); }, 200);
    };
    window.addEventListener("resize", () => { if (view === "net") { resize(); draw(); } });
    if (window.matchMedia) window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", draw);

    function start() {
      DEFAULT_CARDS.forEach((f) => { if (f === "year" || BUILTIN[f] || papers.some((p) => p.dims.has(f))) addCard(f); });
      fillAddSelect();
      scales(); update();
    }
    return {
      start, byKey,
      shown() {
        resize();
        if (!fitted && W) { fit(false); fitted = true; }
        draw();
        const p = state.selected;
        setHash(p && !p.w && p.n.key ? "net/" + encodeURIComponent(p.n.key) : "net");
      },
      open(key) {
        const p = byKey.get(key) || papers.find((q) => q.label === key);
        show("net");
        if (p && !on.has(p) && state.subset) { state.subset = null; update(); }  // do not open a paper the subset hides
        if (p) select(p, true);
        return !!p;
      },
      subset(keys, label) {
        state.subset = { set: new Set([...keys].map((k) => byKey.get(k)).filter(Boolean)), label };
        update(); show("net"); fit(true);
      },
    };
  }

  // =============================================================================
  // performances reported by the papers (SciLEx results board)
  // =============================================================================
  function Board() {
    const R = DATA.res, ANY = "*", CHART_TOP = 25, LIST_MAX = 250, LABEL_MAX = 60;
    const LOWER = /\b(error|err|loss|perplexity|ppl|mae|mse|rmse|wer|cer|ter|eer|distance|time|latency)\b|rate of error/i;
    const K = { s: R.systems.map(nkey), d: R.datasets.map(nkey), m: R.metrics.map(nkey), sp: R.splits.map(nkey), se: R.settings.map(nkey) };
    const entries = R.rows.map((r) => ({
      p: R.papers[r[0]], system: R.systems[r[1]], sk: K.s[r[1]], own: !!r[2],
      dataset: R.datasets[r[3]], dk: K.d[r[3]], metric: R.metrics[r[4]], mk: K.m[r[4]],
      split: R.splits[r[5]], spk: K.sp[r[5]], setting: R.settings[r[6]], sek: K.se[r[6]],
      value: r[7], table: r[8], source: r[9] ? "pdf" : "latex", checked: !!r[10],
    }));
    const anyUnchecked = entries.some((e) => !e.checked);
    $("checked-wrap").hidden = !anyUnchecked;

    // grouping key -> most frequent spelling (ties: the alphabetically first)
    function labels(list, key, name) {
      const m = new Map();
      list.forEach((e) => {
        const c = m.get(e[key]) || new Map();
        c.set(e[name], (c.get(e[name]) || 0) + 1); m.set(e[key], c);
      });
      return new Map([...m].map(([k, c]) => [k, [...c.entries()].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1))[0][0]]));
    }
    const dsLabel = labels(entries, "dk", "dataset"), sysLabel = labels(entries, "sk", "system"), metLabel = labels(entries, "mk", "metric");
    const byPaper = d3.group(entries, (e) => e.p.key);

    const state = { dataset: null, model: null, metric: null, split: ANY, setting: ANY, mode: "dataset", search: "" };
    let items = entries, byDataset = new Map(), boardRows = [], ready = false;

    // -- data ------------------------------------------------------------------------
    function leaderboard(dk, mk, spk, sek, ownOnly) {
      // best score of each system in each paper on one benchmark, best first
      const group = (byDataset.get(dk) || []).filter((e) => (mk === ANY || e.mk === mk) && (spk === ANY || e.spk === spk)
        && (sek === ANY || e.sek === sek) && (e.own || !ownOnly));
      const ascending = mk !== ANY && group.some((e) => LOWER.test(e.metric));
      const best = new Map();
      group.forEach((e) => {
        const k = [e.p.key, e.sk, e.mk, e.spk, e.sek].join("\u0001");
        if (!best.has(k)) best.set(k, []);
        best.get(k).push(e);
      });
      const rows = [...best.values()].map((same) => {
        const top = same.reduce((a, b) => ((ascending ? b.value < a.value : b.value > a.value) ? b : a));
        return {
          system: top.system, sk: top.sk, p: top.p, own: top.own, value: top.value, metric: top.metric, split: top.split,
          setting: top.setting, mk: top.mk, spk: top.spk, sek: top.sek, year: +top.p.year || null,
          checked: same.filter((e) => e.value === top.value).every((e) => e.checked),
          source: `Table ${top.table + 1} (${top.source})`, paper: top.p.title || top.p.key, ownText: top.own ? "✓" : "",
        };
      });
      rows.sort((a, b) => (ascending ? a.value - b.value : b.value - a.value) || a.system.toLowerCase().localeCompare(b.system.toLowerCase()));
      let previous = null, rank = 0;
      rows.forEach((r, i) => { if (r.value !== previous) { rank = i + 1; previous = r.value; } r.rank = rank; });
      rows.ascending = ascending;
      return rows;
    }
    function options(dk) {
      const group = byDataset.get(dk) || [];
      const out = {};
      [["metric", "mk"], ["split", "spk"], ["setting", "sek"]].forEach(([name, key]) => {
        const lab = labels(group, key, name), papers = new Map();
        group.forEach((e) => { if (!papers.has(e[key])) papers.set(e[key], new Set()); papers.get(e[key]).add(e.p.key); });
        out[name] = [...papers].map(([k, s]) => ({ key: k, label: lab.get(k), papers: s.size }))
          .sort((a, b) => b.papers - a.papers || a.label.toLowerCase().localeCompare(b.label.toLowerCase()));
      });
      return out;
    }

    // -- sortable table ---------------------------------------------------------------
    function table(parent, cols, rows, opt) {
      const t = el("table", "ex-table", parent), hr = el("tr", "", el("thead", "", t)), tb = el("tbody", "", t);
      let sort = null;
      const heads = cols.map((c) => {
        const th = el("th", c.num ? "num" : "", hr);
        th.onclick = () => { sort = sort && sort.key === c.key ? { key: c.key, dir: -sort.dir } : { key: c.key, dir: c.num ? -1 : 1 }; body(); };
        return th;
      });
      function body() {
        heads.forEach((th, i) => { th.textContent = cols[i].label + (sort && sort.key === cols[i].key ? (sort.dir > 0 ? " ▲" : " ▼") : ""); });
        let rs = rows;
        if (sort) {
          const c = cols.find((x) => x.key === sort.key), get = c.sort || ((r) => r[c.key]);
          rs = rows.slice().sort((a, b) => {
            const x = get(a), y = get(b);
            if (x == null || x === "") return y == null || y === "" ? 0 : 1;
            if (y == null || y === "") return -1;
            return sort.dir * (c.num ? x - y : String(x).localeCompare(String(y), undefined, { numeric: true, sensitivity: "base" }));
          });
        }
        tb.innerHTML = "";
        const limit = opt.limit || Infinity;
        rs.slice(0, limit).forEach((r) => {
          const tr = el("tr", opt.rowClass ? opt.rowClass(r) : "", tb);
          if (opt.onRow) { tr.classList.add("pick"); tr.onclick = () => opt.onRow(r); }
          cols.forEach((c) => {
            const td = el("td", (c.num ? "num " : "") + (c.cls || ""), tr);
            if (c.cell) c.cell(r, td); else td.textContent = r[c.key] == null ? "" : String(r[c.key]);
          });
        });
        if (rs.length > limit) {
          const td = el("td", "ex-note", el("tr", "", tb), `${rs.length - limit} more: search to narrow the list.`);
          td.colSpan = cols.length;
        }
      }
      body();
    }
    function paperCell(r, td) {
      const key = r.p.key, text = r.p.title || key;
      if (net.byKey.has(key)) {
        const a = el("span", "ex-link", td, text);
        a.title = "Open this paper in the citation network";
        a.onclick = (e) => { e.stopPropagation(); net.open(key); };
      } else td.textContent = text;
    }
    const fmt = (v) => String(+v.toPrecision(6));

    // -- left list: datasets or models --------------------------------------------------
    function drawList() {
      const box = $("perf-list"), text = nkey(state.search), mode = state.mode;
      box.innerHTML = "";
      document.querySelectorAll("#listmode button").forEach((b) => b.classList.toggle("on", b.dataset.mode === mode));
      $("perf-search").placeholder = mode === "dataset" ? "Search a dataset" : "Search a model";
      let rows;
      if (mode === "dataset") {
        const pool = items.filter((e) => e.dk && (!state.model || e.sk === state.model));
        rows = d3.groups(pool, (e) => e.dk).map(([key, g]) => {
          const mets = d3.rollups(g.filter((e) => e.mk), (v) => v.length, (e) => e.mk).sort((a, b) => b[1] - a[1]).map((m) => metLabel.get(m[0]));
          return {
            key, label: dsLabel.get(key), papers: new Set(g.map((e) => e.p.key)).size, systems: new Set(g.map((e) => e.sk)).size,
            results: g.length, metrics: mets.slice(0, 3).join(", ") + (mets.length > 3 ? " …" : ""),
          };
        });
      } else {
        const pool = items.filter((e) => e.sk && (!state.dataset || e.dk === state.dataset));
        rows = d3.groups(pool, (e) => e.sk).map(([key, g]) => ({
          key, label: sysLabel.get(key), papers: new Set(g.map((e) => e.p.key)).size,
          datasets: new Set(g.map((e) => e.dk)).size, results: g.length,
          own: new Set(g.filter((e) => e.own).map((e) => e.p.key)).size,
        }));
      }
      rows = rows.filter((r) => !text || r.key.includes(text));
      rows.sort((a, b) => b.papers - a.papers || b.results - a.results || a.label.toLowerCase().localeCompare(b.label.toLowerCase()));
      const chosen = mode === "dataset" ? state.dataset : state.model;
      const cols = mode === "dataset"
        ? [{ key: "label", label: "Dataset", cls: "wrap" }, { key: "papers", label: "Papers", num: true }, { key: "systems", label: "Systems", num: true },
          { key: "results", label: "Scores", num: true }, { key: "metrics", label: "Metrics", cls: "wrap" }]
        : [{ key: "label", label: "Model", cls: "wrap" }, { key: "papers", label: "Papers", num: true }, { key: "own", label: "Proposed in", num: true },
          { key: "datasets", label: "Datasets", num: true }, { key: "results", label: "Scores", num: true }];
      if (!rows.length) { el("div", "ex-note", box, "Nothing matches.").style.padding = "8px"; return; }
      table(box, cols, rows, {
        limit: LIST_MAX, rowClass: (r) => (r.key === chosen ? "on" : ""),
        onRow: (r) => {
          if (mode === "dataset") pick(r.key === state.dataset ? null : r.key, state.model);
          else pick(state.dataset, r.key === state.model ? null : r.key);
        },
      });
    }

    // -- selection ----------------------------------------------------------------------
    function pick(dk, sk, bench) {
      const datasetChanged = dk !== state.dataset;
      state.dataset = dk; state.model = sk;
      if (dk && (datasetChanged || bench || !state.metric)) {
        const opts = options(dk);
        let metric = bench ? bench.mk : null;
        if (metric == null && sk) {  // the metric most papers report for this model on this dataset
          const mine = new Set((byDataset.get(dk) || []).filter((e) => e.sk === sk).map((e) => e.mk));
          const m = opts.metric.find((o) => mine.has(o.key));
          metric = m ? m.key : null;
        }
        if (metric == null) metric = opts.metric.length ? opts.metric[0].key : null;
        state.metric = metric;
        state.split = bench ? bench.spk : ANY;
        state.setting = bench ? bench.sek : ANY;
      }
      redraw();
    }
    function redraw() {
      drawChips(); drawList(); drawBoard();
      if (view === "perf") setHash("perf/" + encodeURIComponent(state.dataset || "") + (state.model ? "/" + encodeURIComponent(state.model) : ""));
    }
    function refresh() {
      items = $("checked").checked ? entries.filter((e) => e.checked) : entries;
      byDataset = d3.group(items.filter((e) => e.dk), (e) => e.dk);
      const checked = items.filter((e) => e.checked).length;
      $("perf-summary").textContent = `${items.length.toLocaleString("en")} scores` + (anyUnchecked ? ` (${checked.toLocaleString("en")} checked)` : "")
        + ` from ${new Set(items.map((e) => e.p.key)).size} papers on ${byDataset.size} datasets.`;
      if (state.dataset && !byDataset.has(state.dataset)) state.dataset = null;
      redraw();
    }
    function selectedPapers() {
      return new Set(items.filter((e) => (!state.dataset || e.dk === state.dataset) && (!state.model || e.sk === state.model)).map((e) => e.p.key));
    }
    function drawChips() {
      const box = $("perf-chips");
      box.innerHTML = "";
      const add = (text, clear) => {
        const c = el("span", "sx-chip", box, text + " ×");
        c.title = "Clear this selection";
        c.onclick = clear;
      };
      if (state.dataset) add("Dataset: " + dsLabel.get(state.dataset), () => pick(null, state.model));
      if (state.model) add("Model: " + sysLabel.get(state.model), () => pick(state.dataset, null));
      if (!box.children.length) el("span", "", box, "No selection: pick a dataset and/or a model in the list.");
      $("perf-net").disabled = !state.dataset && !state.model;
    }
    $("perf-net").onclick = () => {
      const what = [state.model ? sysLabel.get(state.model) : "", state.dataset ? "on " + dsLabel.get(state.dataset) : ""].filter(Boolean).join(" ");
      net.subset(selectedPapers(), "Papers reporting scores " + (state.model ? "of " : "") + what);
    };

    // -- right: leaderboard of a dataset, or profile of a model --------------------------
    function drawBoard() {
      const box = $("perf-board");
      box.innerHTML = "";
      boardRows = [];
      if (state.dataset) drawLeaderboard(box);
      else if (state.model) drawProfile(box);
      else {
        el("div", "ex-heading", box, "Pick a dataset or a model");
        el("div", "ex-note", box, "A dataset opens its leaderboard (choose the metric, split and setting to compare like with like). "
          + "A model lists every score the papers report for it, with its rank on each benchmark. "
          + "With both, the model is highlighted in the leaderboard of the dataset.");
      }
    }
    function select(parent, label, opts, value, withAny, onchange) {
      const wrap = el("label", "", parent, label + " ");
      const s = el("select", "", wrap);
      if (withAny) el("option", "", s, "Any").value = ANY;
      opts.forEach((o) => {
        let text = o.label || "(not stated)";
        if (text.length > LABEL_MAX) text = text.slice(0, LABEL_MAX - 1) + "…";
        const op = el("option", "", s, `${text} · ${o.papers} papers`);
        op.value = o.key; op.title = o.label;
      });
      s.value = value;
      s.onchange = () => onchange(s.value);
      return s;
    }
    function drawLeaderboard(box) {
      const dk = state.dataset, opts = options(dk);
      if (!opts.metric.some((o) => o.key === state.metric)) state.metric = opts.metric.length ? opts.metric[0].key : null;
      if (state.split !== ANY && !opts.split.some((o) => o.key === state.split)) state.split = ANY;
      if (state.setting !== ANY && !opts.setting.some((o) => o.key === state.setting)) state.setting = ANY;
      const controls = el("div", "sx-controls", box);
      select(controls, "Metric", opts.metric, state.metric, false, (v) => { state.metric = v; drawBoard(); });
      select(controls, "Split", opts.split, state.split, true, (v) => { state.split = v; drawBoard(); });
      select(controls, "Setting", opts.setting, state.setting, true, (v) => { state.setting = v; drawBoard(); });
      const dl = el("button", "sx-more", controls, "CSV");
      dl.title = "Download this leaderboard";
      dl.onclick = download;
      const rows = boardRows = state.metric == null ? [] : leaderboard(dk, state.metric, state.split, state.setting, $("own").checked);
      const metric = rows.length ? rows[0].metric : "";
      const settings = new Set(rows.map((r) => r.sek)), splits = new Set(rows.map((r) => r.spk));
      const mixed = [settings.size > 1 ? settings.size + " settings" : "", splits.size > 1 ? splits.size + " splits" : ""].filter(Boolean);
      if (mixed.length) el("div", "ex-warn", box, `Scores of ${mixed.join(" and ")} are mixed here: pick one to compare like with like.`);
      el("div", "ex-heading", box, `${dsLabel.get(dk)} · ${metric || "(metric not stated)"} — ${rows.length} systems from ${new Set(rows.map((r) => r.p.key)).size} papers`
        + (rows.ascending ? " (lower is better)" : ""));
      const hit = (r) => state.model && r.sk === state.model;
      if (state.model) {
        const hits = rows.filter(hit);
        el("div", "ex-note", box, hits.length
          ? `${sysLabel.get(state.model)}: ${hits.length} row${hits.length > 1 ? "s" : ""} (highlighted), best rank #${hits[0].rank} of ${rows.length} with ${fmt(hits[0].value)}.`
          : `${sysLabel.get(state.model)} has no score on this benchmark: try another metric, split or setting.`);
      }
      if (!rows.length) return;
      chart(box, rows, metric, hit);
      if (rows.length > CHART_TOP) el("div", "ex-note", box, `Chart: the first ${CHART_TOP}; all of them below.`);
      const cols = [
        { key: "rank", label: "#", num: true },
        { key: "system", label: "System", cls: "wrap", cell: (r, td) => {
          const a = el("span", "ex-link", td, r.system);
          a.title = "Every score reported for this model";
          a.onclick = () => pick(state.dataset, r.sk === state.model ? null : r.sk);
        } },
        { key: "ownText", label: "Own", cell: (r, td) => { td.textContent = r.ownText; td.className = "ex-own"; } },
        { key: "value", label: "Score", num: true, cell: (r, td) => { td.textContent = fmt(r.value); } },
        { key: "paper", label: "Paper", cls: "wrap", cell: paperCell },
        { key: "year", label: "Year", num: true },
        { key: "metric", label: "Metric" }, { key: "split", label: "Split" }, { key: "setting", label: "Setting", cls: "wrap" },
        ...(anyUnchecked ? [{ key: "checked", label: "Checked", cell: (r, td) => { td.textContent = r.checked ? "✓" : "to check"; } }] : []),
        { key: "source", label: "Source" },
      ];
      table(el("div", "ex-scroll", box), cols, rows, { rowClass: (r) => (hit(r) ? "hit" : "") });
    }
    function chart(box, rows, metric, hit) {
      const shown = rows.slice(0, CHART_TOP);
      const LW = 280, RW = 52, BH = 20, top = 4, bottom = 34;
      const width = Math.max(520, box.clientWidth || 760), height = top + BH * shown.length + bottom;
      const low = d3.min(shown, (r) => r.value), high = d3.max(shown, (r) => r.value);
      const x0 = low > 10 ? Math.max(0, Math.floor(low) - 5) : Math.min(0, low);
      const x = d3.scaleLinear().domain([x0, high > x0 ? high : x0 + 1]).range([LW, width - RW]);
      const svg = d3.select(box).append("svg").attr("class", "ex-chart").attr("viewBox", `0 0 ${width} ${height}`)
        .attr("role", "img").attr("aria-label", "Best scores, best first");
      const cut = (s) => (s.length > 44 ? s.slice(0, 43) + "…" : s);
      const g = svg.selectAll("g.row").data(shown).join("g").attr("class", "row").attr("transform", (r, i) => `translate(0,${top + i * BH})`);
      g.append("text").attr("x", LW - 6).attr("y", BH / 2).attr("dy", "0.35em").attr("text-anchor", "end")
        .attr("class", (r) => (hit(r) ? "hit" : "")).text((r) => cut(`${r.system} (${r.p.year || r.p.key})`));
      g.append("rect").attr("x", LW).attr("y", 3).attr("height", BH - 6).attr("rx", 2)
        .attr("width", (r) => Math.max(1, x(r.value) - LW))
        .attr("class", (r) => "ex-bar " + (r.own ? "own" : "base") + (r.checked ? "" : " unchecked") + (hit(r) ? " hit" : ""))
        .on("click", (ev, r) => { if (net.byKey.has(r.p.key)) net.open(r.p.key); })
        .append("title").text((r) => `${r.system}: ${fmt(r.value)} ${r.metric}\n${r.p.title || r.p.key} (${r.p.year || "?"})\n${r.source}`
          + (r.setting ? "\nSetting: " + r.setting : "") + (r.split ? "\nSplit: " + r.split : ""));
      g.append("text").attr("x", (r) => Math.max(LW + 1, x(r.value)) + 4).attr("y", BH / 2).attr("dy", "0.35em").text((r) => fmt(r.value));
      const axis = svg.append("g").attr("class", "ex-axis").attr("transform", `translate(0,${top + BH * shown.length + 2})`)
        .call(d3.axisBottom(x).ticks(6).tickSizeOuter(0));
      axis.append("text").attr("x", (LW + width - RW) / 2).attr("y", 28).attr("text-anchor", "middle").text(metric);
      const keys = el("div", "ex-keys", box);
      const key = (colour, text, opacity) => {
        const k = el("span", "", keys);
        const d = el("span", "sx-dot", k); d.style.background = colour; d.style.opacity = opacity || 1;
        k.appendChild(document.createTextNode(text));
      };
      key("var(--sx-primary)", "the paper's own system");
      key("var(--sx-grey)", "baseline reported by the paper");
      if (anyUnchecked) key("var(--sx-grey)", "still to check", 0.45);
      el("span", "", keys, "Click a bar to open its paper in the network.");
    }
    function drawProfile(box) {
      const sk = state.model, mine = items.filter((e) => e.sk === sk);
      const benches = new Map();
      mine.forEach((e) => { if (e.dk) benches.set([e.dk, e.mk, e.spk, e.sek].join("\u0001"), e); });
      const rows = [];
      benches.forEach((e) => {
        const lb = leaderboard(e.dk, e.mk, e.spk, e.sek, false);
        lb.filter((r) => r.sk === sk && (r.own || !$("own").checked)).forEach((r) => rows.push(Object.assign({}, r, {
          dk: e.dk, dataset: dsLabel.get(e.dk), of: lb.length, rankText: `${r.rank} / ${lb.length}` + (lb.ascending ? " ↓" : ""),
        })));
      });
      rows.sort((a, b) => b.of - a.of || a.dataset.localeCompare(b.dataset) || a.rank - b.rank);
      el("div", "ex-heading", box, `${sysLabel.get(sk)} — ${rows.length} scores on ${new Set(rows.map((r) => r.dk)).size} datasets, from ${new Set(rows.map((r) => r.p.key)).size} papers`);
      const spell = [...new Set(mine.map((e) => e.system))].filter((s) => s !== sysLabel.get(sk));
      if (spell.length) el("div", "ex-note", box, "Also written: " + spell.slice(0, 12).join(", ") + (spell.length > 12 ? " …" : ""));
      const own = [...new Map(mine.filter((e) => e.own).map((e) => [e.p.key, e.p])).values()];
      if (own.length) {
        const line = el("div", "ex-note", box, "Reported as the paper's own system in: ");
        own.slice(0, 6).forEach((p, i) => {
          if (i) line.appendChild(document.createTextNode("; "));
          const text = (p.title || p.key) + (p.year ? ` (${p.year})` : "");
          if (net.byKey.has(p.key)) { const a = el("a", "", line, text); a.href = "#net/" + p.key; a.onclick = (ev) => { ev.preventDefault(); net.open(p.key); }; }
          else line.appendChild(document.createTextNode(text));
        });
        if (own.length > 6) line.appendChild(document.createTextNode(` … and ${own.length - 6} more`));
      }
      el("div", "ex-note", box, "A model is the same across papers only by name: a baseline re-run by another paper is a row of that paper. "
        + "Rank: position among the systems scored on the same dataset, metric, split and setting. Click a dataset to open that leaderboard.");
      if (!rows.length) return;
      const cols = [
        { key: "dataset", label: "Dataset", cls: "wrap", cell: (r, td) => {
          const a = el("span", "ex-link", td, r.dataset);
          a.title = "Open this leaderboard";
          a.onclick = () => pick(r.dk, sk, r);
        } },
        { key: "metric", label: "Metric" }, { key: "split", label: "Split" }, { key: "setting", label: "Setting", cls: "wrap" },
        { key: "value", label: "Score", num: true, cell: (r, td) => { td.textContent = fmt(r.value); } },
        { key: "rank", label: "Rank", num: true, cell: (r, td) => { td.textContent = r.rankText; } },
        { key: "ownText", label: "Own", cell: (r, td) => { td.textContent = r.ownText; td.className = "ex-own"; } },
        { key: "paper", label: "Paper", cls: "wrap", cell: paperCell },
        { key: "year", label: "Year", num: true },
        { key: "source", label: "Source" },
      ];
      table(el("div", "ex-scroll", box), cols, rows, {});
    }
    function download() {
      if (!boardRows.length) return;
      const q = (v) => { const s = String(v == null ? "" : v); return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
      const lines = [["rank", "system", "own", "score", "metric", "split", "setting", "paper_key", "title", "year", "checked", "source"]]
        .concat(boardRows.map((r) => [r.rank, r.system, +r.own, fmt(r.value), r.metric, r.split, r.setting, r.p.key, r.p.title, r.p.year, +r.checked, r.source]));
      const a = el("a", "", document.body);
      a.href = URL.createObjectURL(new Blob(["﻿" + lines.map((l) => l.map(q).join(",")).join("\n")], { type: "text/csv" }));
      a.download = `leaderboard-${state.dataset}-${state.metric || "scores"}.csv`;
      a.click();
      setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
    }

    // -- controls ---------------------------------------------------------------------
    document.querySelectorAll("#listmode button").forEach((b) => {
      b.onclick = () => { state.mode = b.dataset.mode; state.search = ""; $("perf-search").value = ""; drawList(); };
    });
    let timer = null;
    $("perf-search").oninput = (e) => { clearTimeout(timer); timer = setTimeout(() => { state.search = e.target.value; drawList(); }, 150); };
    $("checked").onchange = refresh;
    $("own").onchange = drawBoard;

    return {
      shown() { if (!ready) { ready = true; refresh(); } else redraw(); },
      open(dk, sk) {
        if (!ready) { ready = true; view = "perf"; refresh(); }
        state.mode = dk || !sk ? "dataset" : "model";
        state.search = ""; $("perf-search").value = "";
        view = "perf";
        pick(dk && byDataset.has(dk) ? dk : null, sk && sysLabel.has(sk) ? sk : null);
        show("perf");
      },
      ofPaper(key) {
        const g = key && byPaper.get(key);
        if (!g) return null;
        const ds = d3.rollups(g.filter((e) => e.dk), (v) => v.length, (e) => e.dk).sort((a, b) => b[1] - a[1])
          .map(([k, n]) => ({ key: k, label: dsLabel.get(k), n }));
        const sys = [...new Set(g.filter((e) => e.own && e.sk).map((e) => e.sk))].map((k) => ({ key: k, label: sysLabel.get(k) }));
        return { scores: g.length, datasets: ds, systems: sys };
      },
    };
  }

  // -- go ---------------------------------------------------------------------------
  const net = Network();
  const board = Board();
  net.start();
  function route() {
    const parts = location.hash.slice(1).split("/").map(decodeURIComponent);
    if (parts[0] === "perf") board.open(parts[1] || null, parts[2] || null);
    else if (parts[0] === "net" || !parts[0]) { show("net"); if (parts[1]) net.open(parts[1]); }
    else if (!net.open(parts[0])) show("net");  // #<Zotero key>, as in index.html
  }
  window.addEventListener("hashchange", route);
  route();
})();
