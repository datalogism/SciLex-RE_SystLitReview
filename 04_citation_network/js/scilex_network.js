/* Citation network of the SciLEx RE review: SciLEx-dashboard look (canvas + d3 zoom,
 * cross-filtered facet cards, clickable legend) and a read-only Explore notice.
 * Data: data_core.json (core_view.py). Filters combine with AND across facets and OR
 * within a facet; each card counts the papers passing the other filters. */
(function () {
  "use strict";
  const PALETTE = ["#4269d0", "#efb118", "#ff725c", "#6cc5b0", "#3ca951",
    "#ff8ab7", "#a463f2", "#97bbf5", "#9c6b4e", "#9498a0"];
  const OTHER = "#c8c8c8";
  const ROWS = 8;
  const DEFAULT_CARDS = ["year", "TASK", "DOMAIN", "LANG", "BACKBONE_FAMILY", "LLM_ROLE", "EVAL_SETTING", "DATASET_EVAL", "access"];
  const HIDDEN_DIMS = new Set(["KEEP", "EXCLUSION", "INCLUSION_EXCEPTION", "KEY_FINDINGS"]);
  const BUILTIN = {
    year: { name: "Publication year" },
    access: { name: "Access", get: (p) => [p.n.access] },
    code: { name: "Code available", get: (p) => [p.n.code ? "yes" : "no"] },
    itemType: { name: "Item type", get: (p) => [p.n.itemType || "(none)"] },
  };
  const ACCESS_COLORS = { "open (PDF)": "positive", open: "positive", restricted: "negative", unknown: "grey" };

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

  fetch("data_core.json").then((r) => r.json()).then(start).catch((e) => {
    $("help").textContent = "The network data could not be loaded (" + e + "). Open this page through a web server.";
  });

  function start(data) {
    const d3 = window.d3;
    const grid = new Map(data.grid.map((g) => [g.tag, g]));
    // -- papers -----------------------------------------------------------------
    const papers = data.nodes.map((nd, i) => {
      const n = nd.notice, a = nd.attributes;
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
        i, id: nd.id, label: nd.label, n, dims, raw, linked: nd.linked,
        year: parseInt(n.year, 10) || null,
        types: n.types, type: n.types[0],
        in_corpus: +a["Cited by review papers"] || 0, citations: +a["In-Degree"] || 0, pagerank: +a.PageRank || 0,
        search: (n.title + " " + n.authors + " " + nd.label + " " + n.venue).toLowerCase(),
      };
    });
    const byId = new Map(papers.map((p) => [p.id, p]));
    const links = data.edges.map((e) => ({ s: byId.get(e.source), t: byId.get(e.target) })).filter((l) => l.s && l.t);
    papers.forEach((p) => { p.out = []; p.inn = []; });
    links.forEach((l) => { l.s.out.push(l.t); l.t.inn.push(l.s); });

    // colours as in the SciLEx dashboard: palette by frequency of the main type
    const typeCounts = d3.rollup(papers, (v) => v.length, (p) => p.type);
    const typeOrder = [...typeCounts.entries()].sort((a, b) => b[1] - a[1]).map((e) => e[0]);
    const colour = new Map(typeOrder.map((t, i) => [t, PALETTE[i] || OTHER]));
    const allTypes = [...new Set(papers.flatMap((p) => p.types))]
      .sort((a, b) => typeOrder.indexOf(a) - typeOrder.indexOf(b));

    // -- filter state -----------------------------------------------------------
    const state = { types: new Set(), facets: new Map(), years: null, search: "", hood: null, selected: null };
    const valuesOf = (p, f) => {
      if (f === "year") return p.year ? [p.year] : [];
      if (BUILTIN[f] && BUILTIN[f].get) return BUILTIN[f].get(p).map(norm);
      return p.dims.has(f) ? [...p.dims.get(f)] : [];
    };
    function passes(p, except) {
      if (except !== "type" && state.types.size && p.types.every((t) => state.types.has(t))) return false;
      if (except !== "year" && state.years && !(p.year && p.year >= state.years[0] && p.year <= state.years[1])) return false;
      if (state.search && !p.search.includes(state.search)) return false;
      if (state.hood && !state.hood.has(p)) return false;
      for (const [f, sel] of state.facets) {
        if (f === except || !sel.size) continue;
        const v = valuesOf(p, f);
        if (!v.some((x) => sel.has(x))) return false;
      }
      return true;
    }
    let on = new Set();
    function update() {
      on = new Set(papers.filter((p) => passes(p)));
      cards.forEach((c) => c.redraw());
      drawLegend(); drawChips(); drawStats();
      $("neighbours").disabled = !state.selected;
      draw();
    }

    // -- stats tiles ------------------------------------------------------------
    function drawStats() {
      const box = $("stats");
      box.innerHTML = "";
      const shownLinks = links.filter((l) => on.has(l.s) && on.has(l.t)).length;
      const tiles = [["Papers", on.size + (on.size < papers.length ? " / " + papers.length : "")],
        ["Citation links between them", shownLinks.toLocaleString("en")],
        ...allTypes.map((t) => [t, papers.filter((p) => on.has(p) && p.types.includes(t)).length]),
        ["Linked to no other paper", papers.filter((p) => on.has(p) && !p.linked).length]];
      tiles.forEach(([label, v]) => {
        const t = el("div", "sx-tile", box);
        el("div", "sx-value", t, String(v)); el("div", "sx-label", t, label);
      });
    }

    // -- legend (filter by type) ------------------------------------------------
    let clickTimer = null;
    function drawLegend() {
      const box = $("legend");
      box.innerHTML = "";
      allTypes.forEach((t) => {
        const k = el("span", "sx-key" + (state.types.has(t) ? " off" : ""), box);
        k.title = "Click: hide/show these papers. Double-click: keep only them.";
        el("span", "sx-dot", k).style.background = colour.get(t) || OTHER;
        el("span", "sx-name", k, t);
        el("span", "sx-n", k, String(papers.filter((p) => p.types.includes(t) && passes(p, "type")).length));
        k.onclick = () => {
          clearTimeout(clickTimer);
          clickTimer = setTimeout(() => {
            state.types.has(t) ? state.types.delete(t) : state.types.add(t);
            update();
          }, 220);
        };
        k.ondblclick = () => {
          clearTimeout(clickTimer);
          state.types = new Set(allTypes.filter((o) => o !== t));
          update();
        };
      });
      if (allTypes.some((t) => colour.get(t) === undefined)) return;
      el("span", "sx-xs", box, "Colour: main paper type; a paper with several types stays shown while one of them is.");
    }

    // -- active filter chips ----------------------------------------------------
    const facetName = (f) => (BUILTIN[f] ? BUILTIN[f].name : f);
    const shownValue = (v) => (v === "?" ? "to fill" : v);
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
      if (state.hood) add("Neighbours of " + state.hoodLabel, () => { state.hood = null; });
      for (const [f, sel] of state.facets) {
        if (!sel.size) continue;
        add(facetName(f) + ": " + [...sel].map((v) => shownValue(displayOf(f, v))).join(" or "), () => state.facets.delete(f));
      }
      if (!box.children.length) el("span", "", box, "No filter: all papers of the review are shown.");
      $("reset").disabled = !box.querySelector(".sx-chip");
    }
    $("reset").onclick = () => {
      state.types.clear(); state.facets.clear(); state.years = null; state.search = ""; state.hood = null;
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

    // -- facet cards ------------------------------------------------------------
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
      let all = false;
      more.onclick = () => { all = !all; redraw(); };
      function redraw() {
        const counts = new Map();
        papers.forEach((p) => { if (passes(p, f)) valuesOf(p, f).forEach((v) => counts.set(v, (counts.get(v) || 0) + 1)); });
        const sel = state.facets.get(f) || new Set();
        sel.forEach((v) => { if (!counts.has(v)) counts.set(v, 0); });
        const rows = [...counts.entries()].sort((a, b) => b[1] - a[1] || String(a[0]).localeCompare(String(b[0])));
        const shown = all ? rows : rows.slice(0, ROWS);
        const max = d3.max(rows, (r) => r[1]) || 1;
        body.innerHTML = "";
        if (!rows.length) el("div", "sx-xs", body, "No value among the papers shown.");
        shown.forEach(([v, c]) => {
          const r = el("div", "sx-row" + (sel.has(v) ? " on" : sel.size ? " off" : ""), body);
          const name = el("span", "sx-name", r, shownValue(displayOf(f, v)));
          name.title = shownValue(displayOf(f, v));
          const track = el("span", "sx-track", r);
          el("span", "sx-fill", track).style.width = (100 * c / max) + "%";
          el("span", "sx-count", r, String(c));
          r.onclick = () => toggleValue(f, v);
        });
        more.style.display = rows.length > ROWS ? "" : "none";
        more.textContent = all ? "Show fewer" : "Show all " + rows.length;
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
    // "add a filter" menu: grid dimensions by group, then paper metadata
    function fillAddSelect() {
      const s = $("addfacet");
      s.innerHTML = "";
      el("option", "", s, "Add a filter…").value = "";
      const used = new Set(cards.map((c) => c.facet));
      const present = new Set(papers.flatMap((p) => [...p.dims.keys()]));
      const meta = el("optgroup", "", s); meta.label = "Paper";
      Object.keys(BUILTIN).filter((f) => !used.has(f)).forEach((f) => { el("option", "", meta, BUILTIN[f].name).value = f; });
      d3.groups(data.grid.filter((g) => present.has(g.tag) && !HIDDEN_DIMS.has(g.tag) && !used.has(g.tag)), (g) => g.group)
        .forEach(([group, dims]) => {
          const og = el("optgroup", "", s); og.label = "Annotation · " + group;
          dims.forEach((g) => { const o = el("option", "", og, g.tag); o.value = g.tag; o.title = g.detail; });
        });
    }
    $("addfacet").onchange = (e) => { if (e.target.value) { addCard(e.target.value); update(); } };

    // -- canvas -----------------------------------------------------------------
    const canvas = $("canvas"), tip = $("tip"), wrap = canvas.parentNode;
    let transform = d3.zoomIdentity, W = 800, H = 600;
    const sizeSel = $("size");
    let radius = () => 4;
    function scales() {
      const m = sizeSel.value;
      const r = d3.scaleSqrt().domain([0, d3.max(papers, (p) => p[m]) || 1]).range([3, 16]);
      radius = (p) => r(p[m]);
    }
    const visible = (p) => p.x !== undefined && (p.linked || $("isolated").checked) && (!$("hide").checked || on.has(p));
    // layout of the SciLEx dashboard (d3-force: links, charge, centring, collision), run to rest
    function layout() {
      const nodes = papers.filter((p) => p.linked || $("isolated").checked);
      nodes.forEach((p) => { p.x = undefined; p.y = undefined; p.vx = 0; p.vy = 0; });
      const keep = new Set(nodes);
      const ls = links.filter((l) => keep.has(l.s) && keep.has(l.t)).map((l) => ({ source: l.s, target: l.t }));
      const sim = d3.forceSimulation(nodes)
        .force("link", d3.forceLink(ls).distance(30).strength(0.4))
        .force("charge", d3.forceManyBody().strength(-25).distanceMax(300))
        .force("x", d3.forceX().strength(0.04))
        .force("y", d3.forceY().strength(0.04))
        .force("collide", d3.forceCollide((p) => radius(p) + 1))
        .stop();
      const n = Math.ceil(Math.log(sim.alphaMin()) / Math.log(1 - sim.alphaDecay()));
      for (let i = 0; i < n; i++) sim.tick();
    }
    function resize() {
      const ratio = window.devicePixelRatio || 1;
      W = wrap.clientWidth || 800;
      H = Math.max(420, Math.round(window.innerHeight * 0.7));
      canvas.width = W * ratio; canvas.height = H * ratio;
      canvas.style.width = W + "px"; canvas.style.height = H + "px";
    }
    function draw() {
      const ctx = canvas.getContext("2d"), ratio = window.devicePixelRatio || 1;
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
      ctx.clearRect(0, 0, W, H);
      ctx.save();
      ctx.translate(transform.x, transform.y); ctx.scale(transform.k, transform.k);
      const sel = state.selected, hide = $("hide").checked;
      const edge = css("--sx-edge"), edgeOff = css("--sx-edge-off");
      ctx.lineWidth = 0.7 / transform.k;
      links.forEach((l) => {
        if (!visible(l.s) || !visible(l.t)) return;
        const lit = on.has(l.s) && on.has(l.t);
        if (hide && !lit) return;
        const touch = sel && (l.s === sel || l.t === sel);
        ctx.strokeStyle = touch ? "rgba(255,114,92,0.9)" : lit ? edge : edgeOff;
        ctx.lineWidth = (touch ? 1.6 : 0.7) / transform.k;
        ctx.beginPath(); ctx.moveTo(l.s.x, l.s.y); ctx.lineTo(l.t.x, l.t.y); ctx.stroke();
      });
      const order = papers.filter(visible).sort((a, b) => radius(a) - radius(b));
      order.forEach((p) => {
        ctx.globalAlpha = on.has(p) ? (sel && sel !== p && !sel.out.includes(p) && !sel.inn.includes(p) ? 0.35 : 1) : 0.12;
        ctx.fillStyle = colour.get(p.type) || OTHER;
        ctx.beginPath(); ctx.arc(p.x, p.y, radius(p), 0, 2 * Math.PI); ctx.fill();
        ctx.lineWidth = 0.8 / transform.k; ctx.strokeStyle = css("--sx-card"); ctx.stroke();
        if (p === sel) { ctx.globalAlpha = 1; ctx.lineWidth = 2.5 / transform.k; ctx.strokeStyle = css("--sx-fg"); ctx.stroke(); }
      });
      ctx.globalAlpha = 1;
      ctx.restore();
      if ($("labels").checked) drawLabels(ctx, order);
    }
    function drawLabels(ctx, order) {
      const sel = state.selected, boxes = [];
      ctx.font = "11px Roboto, 'Segoe UI', Arial, sans-serif";
      ctx.textBaseline = "middle";
      const fg = css("--sx-label"), halo = css("--sx-card");
      const cand = order.filter((p) => on.has(p)).slice().reverse();
      cand.sort((a, b) => (b === sel || (sel && sel.out.includes(b)) || (sel && sel.inn.includes(b))) - (a === sel || (sel && sel.out.includes(a)) || (sel && sel.inn.includes(a))));
      cand.forEach((p) => {
        const r = radius(p) * transform.k;
        const near = sel && (p === sel || sel.out.includes(p) || sel.inn.includes(p));
        if (!near && r < 6.5) return;
        const sx = transform.applyX(p.x) + r + 3, sy = transform.applyY(p.y);
        const w = ctx.measureText(p.label).width, b = [sx, sy - 7, sx + w, sy + 7];
        if (sx > W || sy < 0 || sy > H) return;
        if (boxes.some((o) => b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1])) return;
        boxes.push(b);
        ctx.lineWidth = 3; ctx.strokeStyle = halo; ctx.strokeText(p.label, sx, sy);
        ctx.fillStyle = fg; ctx.fillText(p.label, sx, sy);
      });
    }
    function find(ev) {
      const rect = canvas.getBoundingClientRect();
      const [x, y] = transform.invert([ev.clientX - rect.left, ev.clientY - rect.top]);
      let best = null, dist = Infinity;
      papers.forEach((p) => {
        if (!visible(p)) return;
        const d = Math.hypot(p.x - x, p.y - y);
        if (d < radius(p) + 4 / transform.k && d < dist) { best = p; dist = d; }
      });
      return best;
    }
    const zoom = d3.zoom().scaleExtent([0.1, 12]).on("zoom", (e) => { transform = e.transform; draw(); });
    const cv = d3.select(canvas).call(zoom).on("dblclick.zoom", null);
    function fit(animate) {
      const pts = papers.filter((p) => visible(p) && on.has(p) && p.x !== undefined);
      if (!pts.length) return;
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
      tip.textContent = `${p.n.title} (${p.n.year || "?"}) — ${p.out.length + p.inn.length} links`;
      tip.style.display = "block";
      tip.style.left = Math.min(ev.clientX - rect.left + 12, W - 300) + "px";
      tip.style.top = (ev.clientY - rect.top + 12) + "px";
    }).on("mouseleave", () => { tip.style.display = "none"; })
      .on("click", (ev) => { const p = find(ev); select(p); });

    // -- notice (read-only Explore card) -----------------------------------------
    function select(p, centre) {
      state.selected = p || null;
      try { history.replaceState(null, "", p ? "#" + encodeURIComponent(p.n.key || p.label) : location.pathname + location.search); } catch (e) { /* file:// */ }
      notice(p);
      $("neighbours").disabled = !p;
      if (p && centre) cv.transition().duration(450).call(zoom.translateTo, p.x, p.y);
      draw();
    }
    $("neighbours").onclick = () => {
      const p = state.selected;
      if (!p) return;
      state.hood = new Set([p, ...p.out, ...p.inn]); state.hoodLabel = p.label;
      update(); fit(true);
    };
    function badge(parent, text, colour, title) {
      const b = el("span", "sx-badge " + colour, parent, text);
      if (title) b.title = title;
      return b;
    }
    function chip(parent, text, fill, onclick, title) {
      const c = el("span", "sx-tagchip" + (fill ? " fill" : "") + (onclick ? " click" : ""), parent, text);
      if (title) c.title = title;
      if (onclick) c.onclick = onclick;
      return c;
    }
    function notice(p) {
      const box = $("notice");
      box.innerHTML = "";
      if (!p) { el("div", "sx-empty", box, "Select a paper to read its notice."); return; }
      const n = p.n;
      const top = el("div", "sx-row", box);
      el("span", "sx-xs", top, p.label);
      el("span", "", top).style.flex = "1";
      el("div", "sx-ntitle", box, n.title || "(no title)");
      if (n.authors) el("div", "sx-nauthors", box, n.authors);
      const meta = [n.year, n.venue, n.itemType].filter(Boolean).join(" · ");
      if (meta) el("div", "sx-nmeta", box, meta);
      const badges = el("div", "sx-row", box);
      n.types.forEach((t) => badge(badges, t, "primary", "Paper type (PAPER_TYPE tag)"));
      badge(badges, n.access, ACCESS_COLORS[n.access] || "grey", "Access");
      if (n.code) badge(badges, "code", "secondary");
      if (!n.doi) badge(badges, "no DOI", "warning");
      if (n.links.length) {
        const ls = el("div", "sx-links", box);
        n.links.forEach(([label, url]) => {
          const a = el("a", "", ls, label); a.href = url;
          if (!url.startsWith("zotero:")) { a.target = "_blank"; a.rel = "noopener"; }
        });
      }
      if (n.collections.length) el("div", "sx-xs", box, "Origin: " + n.collections.join(", "));
      const wf = el("div", "sx-row", box);
      badge(wf, n.validated.length ? "validated" : n.assigned.length ? "assigned" : "unassigned", "plain");
      const who = [];
      if (n.assigned.length) who.push("assigned to " + n.assigned.join(", "));
      if (n.validated.length) who.push("validated by " + n.validated.join(", "));
      if (who.length) el("span", "sx-xs", wf, who.join("; "));
      if (n.counts.length) el("div", "sx-xs", box, n.counts.map(([k, v]) => k + ": " + v).join(" · "));
      const ab = el("details", "sx-exp", box); ab.open = true;
      el("summary", "", ab, "Abstract");
      el("div", "sx-abstract", ab, n.abstract || "No abstract.");
      if (n.collections.length) {
        const f = el("div", "sx-facet", box);
        el("div", "sx-flabel", f, "Zotero collection");
        const r = el("div", "sx-row", f);
        n.collections.forEach((c) => chip(r, c));
      }
      // annotations grouped by dimension (grid order), pending values highlighted
      const dims = [...p.raw.keys()].filter((d) => d !== "KEEP");
      const rank = (d) => (grid.has(d) ? data.grid.findIndex((g) => g.tag === d) : 1000);
      dims.sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
      const pending = dims.reduce((s, d) => s + p.raw.get(d).filter((v) => v === "?").length, 0);
      const an = el("details", "sx-exp", box); an.open = true;
      el("summary", "", an, `Annotations (${dims.length} dimensions` + (pending ? `, ${pending} to fill)` : ")"));
      if (!dims.length) el("div", "sx-xs", an, "No annotation yet.");
      dims.forEach((d) => {
        const row = el("div", "sx-dim", an);
        const name = el("div", "sx-dname", row, d);
        if (grid.has(d)) name.title = grid.get(d).detail;
        const vals = el("div", "sx-row", row);
        [...new Set(p.raw.get(d))].forEach((v) => chip(vals, v === "?" ? "to fill" : v, v === "?",
          () => toggleValue(d, norm(v)), "Filter on " + d + ":" + v));
      });
      const others = n.tags.filter((t) => t.indexOf(":") < 1);
      if (others.length) {
        const row = el("div", "sx-dim", an);
        el("div", "sx-dname", row, "Other tags");
        const vals = el("div", "sx-row", row);
        others.forEach((t) => chip(vals, t));
      }
      // citations with the other review papers
      const net = el("details", "sx-exp", box); net.open = true;
      el("summary", "", net, `In the review's citation network (cites ${p.out.length}, cited by ${p.inn.length})`);
      [["Cites", p.out], ["Cited by", p.inn]].forEach(([label, list]) => {
        if (!list.length) return;
        el("div", "sx-flabel", net, label + " (" + list.length + ")");
        const ul = el("div", "sx-plist", net);
        list.slice().sort((a, b) => (b.year || 0) - (a.year || 0)).forEach((q) => {
          const a = el("a", "", ul); a.href = "#" + encodeURIComponent(q.n.key || q.label);
          el("span", "sx-dot", a).style.background = colour.get(q.type) || OTHER;
          el("span", "", a, q.n.title || q.label);
          el("span", "sx-py", a, q.n.year || "");
          a.onclick = (e) => { e.preventDefault(); select(q, true); };
        });
      });
      box.scrollTop = 0;
    }

    // -- controls ---------------------------------------------------------------
    sizeSel.onchange = () => { scales(); layout(); draw(); fit(true); };
    $("hide").onchange = draw;
    $("labels").onchange = draw;
    $("isolated").onchange = () => { layout(); draw(); fit(true); };
    let searchTimer = null;
    $("search").oninput = (e) => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => { state.search = e.target.value.trim().toLowerCase(); update(); }, 200);
    };
    window.addEventListener("resize", () => { resize(); draw(); });
    if (window.matchMedia) window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", draw);

    // -- go ---------------------------------------------------------------------
    DEFAULT_CARDS.forEach((f) => { if (f === "year" || BUILTIN[f] || papers.some((p) => p.dims.has(f))) addCard(f); });
    fillAddSelect();
    scales(); layout(); resize(); update(); fit(false);
    const h = decodeURIComponent(location.hash.slice(1));
    if (h) { const p = papers.find((q) => q.n.key === h || q.label === h); if (p) select(p, true); }
  }
})();
