// Page: about (_about.scss). "How the Node works": as the reader scrolls past five steps, the picture beside them
// changes – photos of people gather into the member map, the members link up, flow through a funnel of communities and
// projects into services and knowledge, and join ELIXIR across Europe, with arrows travelling out and back.
// Also: the opening photos drift at different speeds and the vision's photo strip slides sideways.
// Everything that moves is a transform or an opacity, updated only when the page scrolls; nothing moves for people who
// ask for reduced motion. Measurements are divided by the large-screen zoom (_global.scss).
const story = document.querySelector("[data-story]");
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
const SVG = "http://www.w3.org/2000/svg";

// The page zoom on large screens (1, 1.125 or 1.3): measured sizes are in zoomed pixels, CSS positions are not
const zoom = () => parseFloat(getComputedStyle(document.documentElement).zoom) || 1;
const svgEl = (tag, attrs) => {
  const el = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  return el;
};

if (story) {
  const stage = story.querySelector(".fn__stage");
  const europe = story.querySelector(".fn__l3 svg");
  // The stage's box in CSS pixels, so dots placed inside it line up at any zoom
  const stageBox = () => {
    const r = stage.getBoundingClientRect(), z = zoom();
    return { left: r.left, top: r.top, width: r.width / z, height: r.height / z };
  };
  const start = stageBox();

  // Step 0 → 1: each photo shrinks towards the middle of the stage
  story.querySelectorAll(".fn-ph").forEach((photo) => {
    const r = photo.getBoundingClientRect();
    photo.style.setProperty("--tx", `${start.left + start.width / 2 - (r.left + r.width / 2)}px`);
    photo.style.setProperty("--ty", `${start.top + start.height / 2 - (r.top + r.height / 2)}px`);
  });

  // Step 1: the member map. Each city links to its three nearest neighbours, plus the shortest links that join every
  // city into one network – distributed, with no centre. Lines are drawn behind the dots.
  const mapDots = [...story.querySelectorAll(".fn-uk .ukmap__dot")];
  const cities = mapDots.map((d) => {
    const c = d.querySelector("circle") || d;
    return { x: +c.getAttribute("cx"), y: +c.getAttribute("cy") };
  });
  const dist = (i, j) => Math.hypot(cities[i].x - cities[j].x, cities[i].y - cities[j].y);
  const links = new Set();
  const link = (i, j) => links.add(i < j ? `${i}-${j}` : `${j}-${i}`);
  cities.forEach((_, i) => {
    cities.map((_, j) => j).filter((j) => j !== i).sort((a, b) => dist(i, a) - dist(i, b)).slice(0, 3).forEach((j) => link(i, j));
  });
  const joined = new Set([0]);
  while (joined.size < cities.length) {
    let best = null;
    joined.forEach((i) => cities.forEach((_, j) => {
      if (!joined.has(j) && (!best || dist(i, j) < best.d)) best = { i, j, d: dist(i, j) };
    }));
    link(best.i, best.j);
    joined.add(best.j);
  }
  const mesh = svgEl("g", { class: "fn-mesh" });
  [...links].forEach((key, n) => {
    const [i, j] = key.split("-").map(Number);
    const line = svgEl("line", { x1: cities[i].x, y1: cities[i].y, x2: cities[j].x, y2: cities[j].y });
    line.style.setProperty("--len", Math.ceil(dist(i, j)));   // for drawing the line in
    line.style.setProperty("--d", n);                          // a small delay each, so the network grows
    mesh.append(line);
  });
  mapDots[0].parentNode.insertBefore(mesh, mapDots[0]);

  // Step 2: the funnel – members on the left, communities and projects in the middle, services and knowledge on the
  // right, narrowing as it goes. A fixed seed keeps the same "organic" shape on every visit.
  const funnel = story.querySelector(".fn__l2").getBoundingClientRect();
  const z0 = zoom();
  const fx = (funnel.left - start.left) / z0, fy = (funnel.top - start.top) / z0;
  const W = funnel.width / z0, H = funnel.height / z0;
  let seed = 7;
  const random = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  const spots = cities.map((_, i) => {
    const t = i / (cities.length - 1);
    const x = W * (0.08 + 0.84 * t + (random() - 0.5) * 0.05);
    const spread = H * (0.62 - 0.38 * t);
    return { x, y: H * 0.55 + (random() - 0.5) * spread, zone: t < 0.34 ? 0 : t < 0.67 ? 1 : 2 };
  });
  const paths = story.querySelector(".fn-mx");
  spots.forEach((a) => {   // each spot flows to its two nearest spots further right
    spots.filter((b) => b.x > a.x).sort((p, q) => Math.hypot(p.x - a.x, p.y - a.y) - Math.hypot(q.x - a.x, q.y - a.y)).slice(0, 2).forEach((b) => {
      const mid = (a.x + b.x) / 2;
      paths.append(svgEl("path", { d: `M${a.x},${a.y} C${mid},${a.y} ${mid},${b.y} ${b.x},${b.y}` }));
    });
  });

  // Steps 3–4: where the UK Node sits in the European network (measured with the layer at its final size)
  const layer3 = story.querySelector(".fn__l3");
  layer3.style.transform = "none";
  const uk = europe.querySelector(".d-node.uk").getBoundingClientRect();
  layer3.style.transform = "";
  const ukX = (uk.left + uk.width / 2 - start.left) / zoom(), ukY = (uk.top + uk.height / 2 - start.top) / zoom();

  // The dots that travel: on the map (step 1), into the funnel (step 2), into the UK Node (steps 3–4)
  const box = story.querySelector(".fn-dots");
  const dots = cities.map((_, i) => {
    const dot = document.createElement("span");
    dot.className = `fn-dot z${spots[i].zone}`;
    dot.style.setProperty("--d", i);
    box.append(dot);
    return dot;
  });
  const onMap = () => {
    const s = stageBox(), z = zoom();
    return mapDots.map((d) => {
      const r = (d.querySelector("circle") || d).getBoundingClientRect();
      return [(r.left + r.width / 2 - s.left) / z, (r.top + r.height / 2 - s.top) / z];
    });
  };
  const place = (step) => {
    const map = onMap();
    dots.forEach((dot, i) => {
      let [x, y] = map[i], opacity = step >= 1 ? 1 : 0, scale = 1;
      if (step === 2) { x = fx + spots[i].x; y = fy + spots[i].y; }
      if (step >= 3) { x = ukX; y = ukY; opacity = 0; scale = 0.2; }
      dot.style.setProperty("--x", `${x}px`);
      dot.style.setProperty("--y", `${y}px`);
      dot.style.setProperty("--op", opacity);
      dot.style.setProperty("--sc", scale);
    });
  };

  // Step 4: arrows travelling along every link, outwards (orange) and back (navy)
  const arrows = svgEl("g", { class: "fn-arrows" });
  [...europe.querySelectorAll(".d-coord, .d-uk-link")].forEach((line, i) => {
    const [x1, y1, x2, y2] = ["x1", "y1", "x2", "y2"].map((a) => line.getAttribute(a));
    [["", `M${x2},${y2} L${x1},${y1}`], ["back", `M${x1},${y1} L${x2},${y2}`]].forEach(([cls, route], k) => {
      const arrow = svgEl("path", { d: "M-4,-3 L4,0 L-4,3 Z", class: `fn-arrow ${cls}` });
      arrow.append(svgEl("animateMotion", { dur: `${2.4 + (i % 5) * 0.3}s`, repeatCount: "indefinite", rotate: "auto", path: route, begin: `${-(i * 0.37 + k * 1.2)}s` }));
      arrows.append(arrow);
    });
  });
  europe.append(arrows);

  // Scrolling: the step whose text has passed 55% of the window is the current one
  const steps = [...story.querySelectorAll(".fn__step")];
  const rail = [...story.querySelectorAll(".fn__rail li")];
  const drifting = [...document.querySelectorAll("[data-speed]")];
  const strip = document.querySelector("[data-strip]");
  const counted = new Set();
  let current = -1;
  const update = () => {
    const vh = innerHeight;
    if (!still) {
      drifting.forEach((el) => { el.style.transform = `translate3d(0, ${-scrollY * el.dataset.speed}px, 0)`; });
      if (strip) strip.style.transform = `translate3d(${-(vh - strip.getBoundingClientRect().top) * 0.4 + 120}px, 0, 0)`;
    }
    story.classList.toggle("is-in", steps[0].getBoundingClientRect().top < vh * 0.8);
    let on = steps[0];
    steps.forEach((s) => { if (s.getBoundingClientRect().top < vh * 0.55) on = s; });
    steps.forEach((s, i) => { s.classList.toggle("on", s === on); rail[i]?.classList.toggle("on", s === on); });
    const step = +on.dataset.s;
    if (step !== current) { current = step; story.dataset.s = step; place(step); }
    // Figures count up the first time their step arrives (the real figure is already in the page)
    if (!still && !counted.has(on)) {
      counted.add(on);
      on.querySelectorAll("[data-n]").forEach((b) => {
        const n = +b.dataset.n;
        let k = 0;
        const tick = () => { k = Math.min(n, k + Math.ceil(n / 28)); b.textContent = k; if (k < n) requestAnimationFrame(tick); };
        tick();
      });
    }
  };
  let queued = false;
  const ask = () => { if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; update(); }); } };
  addEventListener("scroll", ask, { passive: true });
  addEventListener("resize", () => { place(current); ask(); });
  place(0);
  update();
}
