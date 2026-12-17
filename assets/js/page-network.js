// Page: Explore the network – the ELIXIR-UK knowledge graph, drawn in the browser with no library.
// Layout: a small force simulation. Linked records pull together, all records push apart, and each kind is drawn towards
// its own ring (communities in the middle, projects at the edge), so the picture keeps the orbit of the brand.
// Choosing a node lights up its links and lists them in the side panel; the address keeps it (#members/university-of-manchester).
// Zoom with the buttons, the wheel or a pinch-free drag to pan. With reduced motion the layout is worked out before it is shown.
const raw = document.getElementById("net-data");
const svg = document.querySelector("[data-net-svg]");
const side = document.querySelector("[data-net-side]");
if (raw && svg && side) {
  const data = JSON.parse(raw.textContent);
  const { kinds } = data;
  const NS = "http://www.w3.org/2000/svg";
  const SPELL = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  // Each kind: its ring (share of the radius) and its colour, from the site's palette – told apart by lightness as well as hue
  const KIND = {
    area: { ring: 0.0, fill: "#b8520a" },
    activities: { ring: 0.24, fill: "#f47d21" },
    services: { ring: 0.42, fill: "#047eaa" },
    members: { ring: 0.6, fill: "#023452" },
    projects: { ring: 0.8, fill: "#9fbcd0" },
    collaborations: { ring: 0.95, fill: "#5d6d79" },
  };
  const ORDER = ["area", "activities", "services", "members", "projects", "collaborations"];
  const R = 460;                       // radius of the outer ring in drawing units (the drawing is 1160 × 1160, room for cluster names)
  const text = (html) => new DOMParser().parseFromString(html, "text/html").body.textContent;
  const el = (tag, attrs = {}, kids = []) => {
    const e = document.createElement(tag);
    Object.entries(attrs).forEach(([k, v]) => (k === "text" ? (e.textContent = v) : e.setAttribute(k, v)));
    kids.forEach((k) => e.append(k));
    return e;
  };
  const sv = (tag, attrs = {}) => {
    const e = document.createElementNS(NS, tag);
    Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v));
    return e;
  };
  const cap = (s) => s[0].toUpperCase() + s.slice(1);
  const count = (n, kind) => `${n < 10 ? SPELL[n] : n} ${n === 1 ? kinds[kind].one : kinds[kind].many}`;

  // ---------------------------------------------------------------- the graph
  const nodes = Object.values(data.nodes).map((n, i) => ({ ...n, i, label: text(n.name), deg: (data.links[n.id] || []).length }));
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const edges = [];
  nodes.forEach((a) => (data.links[a.id] || []).forEach((bid) => {
    const b = byId.get(bid);
    if (b && a.i < b.i) edges.push([a, b]);
  }));
  const near = new Map(nodes.map((n) => [n.id, new Set((data.links[n.id] || []).filter((x) => byId.has(x)))]));
  nodes.forEach((n) => { n.r = Math.min(18, 3.5 + Math.sqrt(n.deg) * 1.7); });

  // ---------------------------------------------------------------- layout
  // Clusters (found at build time, views.louvain) each take a slice of the circle, sized to how many records they hold,
  // with a small gap between slices. Within its slice a record sits on the ring for its kind.
  const perKind = {};
  nodes.forEach((n) => { (perKind[n.kind] ||= []).push(n); });
  const GAP = 0.05;
  const total = data.groups.reduce((a, g) => a + g.size, 0);
  let at = -Math.PI / 2;
  const slices = data.groups.map((g) => {
    const width = (g.size / total) * (Math.PI * 2 - GAP * data.groups.length);
    const sl = { ...g, a0: at, a1: at + width, mid: at + width / 2 };
    at += width + GAP;
    return sl;
  });
  nodes.forEach((n) => { n.sl = slices[n.group] || slices.at(-1); });
  slices.forEach((sl) => ORDER.forEach((k) => {
    const list = nodes.filter((n) => n.sl === sl && n.kind === k);
    list.forEach((n, j) => {
      const a = sl.a0 + ((j + 0.5) / list.length) * (sl.a1 - sl.a0);
      const rr = KIND[k].ring * R + ((j % 3) - 1) * 10;
      n.x = Math.cos(a) * rr; n.y = Math.sin(a) * rr; n.vx = 0; n.vy = 0;
    });
  }));
  const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));
  let alpha = 1;
  const tick = () => {
    for (let i = 0; i < nodes.length; i++) {                 // everything pushes everything else away, nearby things most
      const a = nodes[i];
      for (let j = i + 1; j < nodes.length; j++) {
        const b = nodes[j];
        let dx = b.x - a.x, dy = b.y - a.y, d2 = dx * dx + dy * dy || 0.01;
        if (d2 > 6400) continue;
        const min = a.r + b.r + 4;
        const f = (d2 < min * min ? 6 : 1) * 45 * alpha / d2;
        a.vx -= dx * f; a.vy -= dy * f; b.vx += dx * f; b.vy += dy * f;
      }
    }
    edges.forEach(([a, b]) => {                               // links pull their two ends together
      const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1;
      const f = ((d - 50) / d) * 0.004 * alpha;
      a.vx += dx * f; a.vy += dy * f; b.vx -= dx * f; b.vy -= dy * f;
    });
    nodes.forEach((n) => {                                    // every node is drawn back to its own ring, inside its own slice
      const d = Math.hypot(n.x, n.y) || 1, target = KIND[n.kind].ring * R;
      const f = ((target - d) / d) * 0.35 * alpha;
      n.vx += n.x * f; n.vy += n.y * f;
      const half = (n.sl.a1 - n.sl.a0) / 2, off = wrap(Math.atan2(n.y, n.x) - n.sl.mid);
      const out = Math.abs(off) > half ? off - Math.sign(off) * half : 0;
      const turn = -(out * 1.2 + off * 0.04) * alpha;            // firmly back if outside the slice, gently towards its middle
      n.vx += -n.y * turn; n.vy += n.x * turn;
      n.vx *= 0.6; n.vy *= 0.6;
      n.x += n.vx; n.y += n.vy;
    });
    alpha *= 0.985;
  };

  // ---------------------------------------------------------------- drawing
  svg.setAttribute("viewBox", "-580 -580 1160 1160");
  const view = sv("g", { class: "net__view" });
  const ringsG = sv("g", { class: "net__rings", "aria-hidden": "true" });
  [0.24, 0.42, 0.6, 0.8].forEach((f) => ringsG.append(sv("circle", { cx: 0, cy: 0, r: f * R })));
  const groupsG = sv("g", { class: "net__groups", "aria-hidden": "true" });
  slices.forEach((sl) => {
    const a = sl.a0 - GAP / 2;
    groupsG.append(sv("line", { x1: Math.cos(a) * 0.14 * R, y1: Math.sin(a) * 0.14 * R, x2: Math.cos(a) * 0.9 * R, y2: Math.sin(a) * 0.9 * R }));
    const lx = Math.cos(sl.mid) * 1.0 * R, ly = Math.sin(sl.mid) * 1.0 * R;
    const name = sv("text", { x: lx.toFixed(1), y: ly.toFixed(1), "text-anchor": "middle" });
    const words = text(sl.label).split(" ");                     // two lines: "Around" (or the first word) above the name
    [words[0], words.slice(1).join(" ")].forEach((line, i) => {
      const ts = sv("tspan", { x: lx.toFixed(1), dy: i ? "1.2em" : "-0.4em" });
      ts.textContent = line;
      name.append(ts);
    });
    groupsG.append(name);
  });
  ringsG.append(groupsG);
  const linesG = sv("g", { class: "net__lines", "aria-hidden": "true" });
  const nodesG = sv("g", { class: "net__nodes" });
  const labelsG = sv("g", { class: "net__labels", "aria-hidden": "true" });
  view.append(ringsG, linesG, nodesG, labelsG);
  svg.append(view);
  edges.forEach((e) => { e.el = sv("line", { class: `k-${e[0].kind} k-${e[1].kind}` }); e.el.dataset.a = e[0].id; e.el.dataset.b = e[1].id; linesG.append(e.el); });
  nodes.forEach((n) => {
    n.el = sv("circle", { r: n.r, fill: KIND[n.kind].fill, class: `net__node k-${n.kind}` });
    n.el.dataset.id = n.id;
    const title = sv("title"); title.textContent = `${n.label} (${kinds[n.kind].one})`;
    n.el.append(title);
    nodesG.append(n.el);
    n.lab = sv("text", { class: `net__label k-${n.kind}${n.kind === "area" ? " is-big" : ""}` });
    n.lab.textContent = n.label.length > 34 ? `${n.label.slice(0, 32)}…` : n.label;
    labelsG.append(n.lab);
  });
  const paint = () => {
    edges.forEach(([a, b], i) => {
      const l = edges[i].el;
      l.setAttribute("x1", a.x.toFixed(1)); l.setAttribute("y1", a.y.toFixed(1));
      l.setAttribute("x2", b.x.toFixed(1)); l.setAttribute("y2", b.y.toFixed(1));
    });
    nodes.forEach((n) => {
      n.el.setAttribute("cx", n.x.toFixed(1)); n.el.setAttribute("cy", n.y.toFixed(1));
      n.lab.setAttribute("x", n.x.toFixed(1)); n.lab.setAttribute("y", (n.y - n.r - 4).toFixed(1));
    });
  };

  // ---------------------------------------------------------------- zoom and pan
  let zoom = { k: 1, x: 0, y: 0 };
  const apply = () => {
    view.setAttribute("transform", `translate(${zoom.x.toFixed(1)} ${zoom.y.toFixed(1)}) scale(${zoom.k.toFixed(3)})`);
    svg.classList.toggle("is-close", zoom.k >= 2.2);
    svg.style.setProperty("--k", zoom.k);
  };
  const toUnits = (ev) => {                                   // a pointer position in drawing units
    const b = svg.getBoundingClientRect();
    return { x: ((ev.clientX - b.left) / b.width) * 1160 - 580, y: ((ev.clientY - b.top) / b.height) * 1160 - 580 };
  };
  const zoomAt = (p, f) => {
    const k = Math.min(6, Math.max(0.8, zoom.k * f));
    zoom = { k, x: p.x - ((p.x - zoom.x) / zoom.k) * k, y: p.y - ((p.y - zoom.y) / zoom.k) * k };
    apply();
  };
  let glide = 0;
  const flyTo = (target) => {                                 // ease the view to a new position, or jump with reduced motion
    cancelAnimationFrame(glide);
    if (still.matches) { zoom = target; apply(); return; }
    const from = { ...zoom }, t0 = performance.now();
    const step = (t) => {
      const p = Math.min(1, (t - t0) / 600), e = 1 - (1 - p) ** 3;
      zoom = { k: from.k + (target.k - from.k) * e, x: from.x + (target.x - from.x) * e, y: from.y + (target.y - from.y) * e };
      apply();
      if (p < 1) glide = requestAnimationFrame(step);
    };
    glide = requestAnimationFrame(step);
  };
  svg.addEventListener("wheel", (e) => { e.preventDefault(); zoomAt(toUnits(e), e.deltaY < 0 ? 1.15 : 1 / 1.15); }, { passive: false });
  document.querySelectorAll("[data-zoom]").forEach((b) => b.addEventListener("click", () => {
    if (b.dataset.zoom === "reset") flyTo({ k: 1, x: 0, y: 0 });
    else zoomAt({ x: 0, y: 0 }, b.dataset.zoom === "in" ? 1.4 : 1 / 1.4);
  }));
  let drag = null;
  svg.addEventListener("pointerdown", (e) => { drag = { p: toUnits(e), z: { ...zoom }, moved: false }; svg.setPointerCapture(e.pointerId); });
  svg.addEventListener("pointermove", (e) => {
    if (drag) {
      const p = toUnits(e), dx = p.x - drag.p.x, dy = p.y - drag.p.y;
      if (Math.hypot(dx, dy) > 4) drag.moved = true;
      if (drag.moved) { zoom = { ...drag.z, x: drag.z.x + dx, y: drag.z.y + dy }; apply(); }
      return;
    }
    const id = e.target.dataset?.id;
    hover(id && byId.has(id) ? id : null);
  });
  svg.addEventListener("pointerup", (e) => {
    const was = drag;
    drag = null;
    if (was && !was.moved) {
      const id = e.target.dataset?.id;
      if (id && byId.has(id)) go(id); else go(null);
    }
  });
  svg.addEventListener("pointerleave", () => hover(null));

  // ---------------------------------------------------------------- kinds shown
  const hidden = new Set();
  const kindsBox = document.querySelector("[data-net-kinds]");
  ORDER.filter((k) => perKind[k]).forEach((k) => {
    const b = el("button", { type: "button", class: "net__chip", "aria-pressed": "true" }, [
      el("span", { class: "net__swatch", style: `background:${KIND[k].fill}`, "aria-hidden": "true" }),
      document.createTextNode(`${cap(kinds[k].many)} `),
      el("span", { class: "net__n", text: String(perKind[k].length) }),
    ]);
    b.addEventListener("click", () => {
      if (hidden.has(k)) hidden.delete(k); else hidden.add(k);
      b.setAttribute("aria-pressed", String(!hidden.has(k)));
      svg.classList.toggle(`hide-${k}`, hidden.has(k));
    });
    kindsBox.append(b);
  });

  // ---------------------------------------------------------------- choosing a node
  let chosen = null;
  const light = (id) => {                                     // one node and its neighbours stand out; the rest fade
    svg.classList.toggle("is-focused", !!id);
    const set = id ? near.get(id) : null;
    nodes.forEach((n) => {
      n.el.classList.toggle("is-on", !!id && (n.id === id || set.has(n.id)));
      n.el.classList.toggle("is-me", n.id === id);
      n.lab.classList.toggle("is-on", !!id && (n.id === id || set.has(n.id)));
    });
    edges.forEach(({ 0: a, 1: b, el: l }) => l.classList.toggle("is-on", !!id && (a.id === id || b.id === id)));
  };
  const hover = (id) => light(id || chosen);
  const panel = (id) => {
    if (!id) {
      side.replaceChildren(
        el("p", { class: "net__kind", text: "The whole network" }),
        el("h2", { class: "net__name", text: `${data.count_nodes} records, ${data.count_links} links` }),
        el("p", { text: "Communities sit in the middle, then services and members, with projects towards the edge. Larger nodes have more links. Choose one to see what it connects to." }),
      );
      return;
    }
    const me = byId.get(id);
    const around = [...near.get(id)].map((x) => byId.get(x));
    const counts = {};
    around.forEach((n) => { counts[n.kind] = (counts[n.kind] || 0) + 1; });
    const words = ORDER.filter((k) => counts[k]).map((k) => count(counts[k], k));
    side.replaceChildren(
      el("p", { class: "net__kind", text: cap(kinds[me.kind].one) }),
      el("h2", { class: "net__name", text: me.label }),
      el("p", { text: words.length ? `Linked to ${words.length > 1 ? `${words.slice(0, -1).join(", ")} and ${words.at(-1)}` : words[0]}.` : "Not linked to anything else yet." }),
      el("a", { class: "btn btn--line", href: me.href, text: "Open its page" }),
    );
    ORDER.forEach((k) => {
      const items = around.filter((n) => n.kind === k).sort((a, b) => a.label.localeCompare(b.label));
      if (!items.length) return;
      const ul = el("ul", { class: "net__list" });
      items.forEach((n) => {
        const b = el("button", { type: "button", class: "linkish", text: n.label });
        b.addEventListener("click", () => go(n.id));
        ul.append(el("li", {}, [b]));
      });
      side.append(el("h3", { text: `${cap(kinds[k].many)} (${items.length})` }), ul);
    });
  };
  const choose = (id, fly) => {
    chosen = id && byId.has(id) ? id : null;
    light(chosen);
    panel(chosen);
    document.title = chosen ? `${byId.get(chosen).label} – Explore the network | ELIXIR-UK` : "Explore the network | ELIXIR-UK";
    if (fly && chosen) { const n = byId.get(chosen); const k = Math.max(zoom.k, 1.8); flyTo({ k, x: -n.x * k, y: -n.y * k }); }
  };
  const go = (id) => {
    const hash = id ? `#${id}` : "";
    if (hash !== location.hash) history.pushState(null, "", hash || location.pathname + location.search);
    choose(id, true);
  };
  addEventListener("popstate", () => choose(location.hash.slice(1), true));

  // Search box: every record by name, with its kind so two records with one name can be told apart
  const byLabel = new Map();
  const list = document.getElementById("net-names");
  [...nodes].sort((a, b) => a.label.localeCompare(b.label)).forEach((n) => {
    const label = `${n.label} (${kinds[n.kind].one})`;
    byLabel.set(label, n.id);
    list.append(el("option", { value: label }));
  });
  const q = document.getElementById("net-q");
  const pick = () => { const id = byLabel.get(q.value); if (id) { go(id); q.value = ""; } };
  q.addEventListener("change", pick);
  q.form.addEventListener("submit", (e) => { e.preventDefault(); pick(); });

  // ---------------------------------------------------------------- start
  const start = () => choose(location.hash.slice(1), true);
  if (still.matches) {
    for (let i = 0; i < 320; i++) tick();
    paint(); apply(); start();
  } else {
    for (let i = 0; i < 160; i++) tick();                     // most of the work before the first frame, then let it settle on screen
    paint(); apply(); start();
    let frames = 0;
    const run = () => { tick(); paint(); if (++frames < 160) requestAnimationFrame(run); };
    requestAnimationFrame(run);
  }
}
