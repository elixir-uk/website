// Page: Explore the network – one record in the middle, what it links to on rings around it (inside out: organisations;
// communities, services and thematic areas; projects). Choosing a disc moves it to the middle; the address keeps the
// record (#members/university-of-manchester) so a view can be shared. The side panel lists every link as text.
const raw = document.getElementById("net-data");
const orbitEl = document.querySelector("[data-net-orbit]");
const side = document.querySelector("[data-net-side]");
if (raw && orbitEl && side) {
  const data = JSON.parse(raw.textContent);
  const { nodes, links, rings, kinds } = data;
  const GEO = [{ r: 24, size: 11, most: 10 }, { r: 36, size: 9.5, most: 16 }, { r: 47, size: 8, most: 24 }];
  const SPELL = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  const text = (html) => new DOMParser().parseFromString(html, "text/html").body.textContent;
  const el = (tag, attrs = {}, kids = []) => {
    const e = document.createElement(tag);
    Object.entries(attrs).forEach(([k, v]) => (k === "text" ? (e.textContent = v) : e.setAttribute(k, v)));
    kids.forEach((k) => e.append(k));
    return e;
  };
  const disc = (n, cls) => {
    const inner = n.img ? el("img", { src: n.img, alt: "", loading: "lazy", decoding: "async" }) : el("b", { text: n.letter });
    return el("span", { class: cls }, [inner]);
  };
  const count = (n, kind) => `${n < 10 ? SPELL[n] : n} ${n === 1 ? kinds[kind].one : kinds[kind].many}`;

  // Search box: every record by name, with its kind so two records with one name can be told apart
  const byLabel = new Map();
  const list = document.getElementById("net-names");
  Object.values(nodes).sort((a, b) => text(a.name).localeCompare(text(b.name))).forEach((n) => {
    const label = `${text(n.name)} (${kinds[n.kind].one})`;
    byLabel.set(label, n.id);
    list.append(el("option", { value: label }));
  });
  const q = document.getElementById("net-q");
  q.addEventListener("change", () => { const id = byLabel.get(q.value); if (id) { go(id); q.value = ""; } });
  q.form.addEventListener("submit", (e) => { e.preventDefault(); const id = byLabel.get(q.value); if (id) { go(id); q.value = ""; } });

  const draw = (id) => {
    const me = nodes[id];
    const around = (links[id] || []).map((x) => nodes[x]).filter(Boolean);
    const groups = rings.map((ring) => around.filter((n) => ring.kinds.includes(n.kind)));

    // The picture
    orbitEl.replaceChildren();
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("class", "orbit__lines");
    svg.setAttribute("viewBox", "0 0 100 100");
    svg.setAttribute("aria-hidden", "true");
    orbitEl.append(svg);
    orbitEl.append(disc(me, "orbit__core"));
    groups.forEach((items, k) => {
      if (!items.length) return;
      const g = GEO[k];
      const c = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      Object.entries({ cx: 50, cy: 50, r: g.r }).forEach(([a, v]) => c.setAttribute(a, v));
      svg.append(c);
      const shown = items.slice(0, g.most);
      const ul = el("ul", { class: "orbit__ring", style: `--dur:${140 + 50 * k}s; --dir:${k % 2 ? "reverse" : "normal"}`, "aria-label": rings[k].label });
      shown.forEach((n, i) => {
        const b = disc(n, `orbit__item${n.logo ? " orbit__item--logo" : ""}`);
        const btn = el("button", { type: "button", class: "net__disc", title: text(n.name), "aria-label": `Move ${text(n.name)} to the middle` }, [b]);
        btn.addEventListener("click", () => go(n.id));
        ul.append(el("li", { style: `--deg:${(i / shown.length) * 360 + k * 23}deg; --r:${g.r}; --s:${g.size}` }, [btn]));
      });
      orbitEl.append(ul);
    });

    // The side panel: what it is, a link to its page, and everything it links to as text
    const counts = {};
    around.forEach((n) => { counts[n.kind] = (counts[n.kind] || 0) + 1; });
    // In ring order, inside out
    const words = rings.flatMap((ring) => ring.kinds).filter((k) => counts[k]).map((k) => count(counts[k], k));
    const summary = words.length ? `Linked to ${words.length > 1 ? `${words.slice(0, -1).join(", ")} and ${words.at(-1)}` : words[0]}.` : "Not linked to anything else yet.";
    side.replaceChildren(
      el("p", { class: "net__kind", text: kinds[me.kind].one[0].toUpperCase() + kinds[me.kind].one.slice(1) }),
      el("h2", { class: "net__name", text: text(me.name) }),
      el("p", { text: summary }),
      el("a", { class: "btn btn--line", href: me.href, text: "Open its page" }),
    );
    rings.forEach((ring, k) => ring.kinds.forEach((kind) => {
      const items = groups[k].filter((n) => n.kind === kind);
      if (!items.length) return;
      const ul = el("ul", { class: "net__list" });
      items.forEach((n) => {
        const b = el("button", { type: "button", class: "linkish", text: text(n.name) });
        b.addEventListener("click", () => go(n.id));
        ul.append(el("li", {}, [b]));
      });
      side.append(el("h3", { text: `${kinds[kind].many[0].toUpperCase()}${kinds[kind].many.slice(1)} (${items.length})` }), ul);
    }));
    document.title = `${text(me.name)} – Explore the network | ELIXIR-UK`;
  };

  // Moving to another record: a smooth change where the browser can, otherwise at once
  const show = (id) => {
    if (!nodes[id]) id = data.start;
    if (document.startViewTransition && !still.matches) document.startViewTransition(() => draw(id));
    else draw(id);
  };
  const go = (id) => {
    if (`#${id}` !== location.hash) history.pushState(null, "", `#${id}`);
    show(id);
    orbitEl.scrollIntoView({ block: "nearest", behavior: still.matches ? "auto" : "smooth" });
  };
  addEventListener("popstate", () => show(location.hash.slice(1)));
  draw(nodes[location.hash.slice(1)] ? location.hash.slice(1) : data.start);
}
