// DirectoryList
const bar = document.querySelector("[data-member-filter]");
const cardsM = document.querySelectorAll(".members__list li");
document.addEventListener("ukmap:select", (ev) => {
  const { city, slugs } = ev.detail;
  cardsM.forEach((li) => li.hidden = !slugs.includes(li.dataset.slug ?? ""));
  if (bar) {
    bar.hidden = false;
    bar.querySelector("span").textContent = `${slugs.length} ${slugs.length === 1 ? "member" : "members"} in ${city}.`;
  }
});
document.querySelector("[data-member-clear]")?.addEventListener("click", () => {
  cardsM.forEach((li) => li.hidden = false);
  if (bar) bar.hidden = true;
  document.querySelector(".members__map .ukmap")?.dispatchEvent(new CustomEvent("ukmap:clear"));
});
const chips = document.querySelectorAll("[data-filter]");
const items = document.querySelectorAll(".dir-item");
const empty = document.querySelector(".filters__empty");
const status = document.querySelector(".filters__status");
const apply = (tag) => {
  let shown = 0;
  items.forEach((c) => {
    const ok = !tag || (c.dataset.tags ?? "").split(" ").includes(tag);
    c.hidden = !ok;
    if (ok) shown++;
  });
  chips.forEach((ch) => {
    const on = ch.dataset.filter === tag;
    ch.classList.toggle("is-active", on);
    ch.setAttribute("aria-pressed", String(on));
  });
  if (empty) empty.hidden = shown > 0 || !items.length;
  if (status) status.textContent = tag ? `Showing ${shown} of ${items.length}` : "";
};
chips.forEach((ch) => ch.addEventListener("click", () => {
  const tag = ch.dataset.filter ?? "";
  history.replaceState(null, "", tag ? `#${tag}` : location.pathname);
  apply(tag);
}));
if (items.length) apply(decodeURIComponent(location.hash.slice(1)));

// Projects: filter by search text, member organisation, current or past, year and funder, and show the result
// as a list or a timeline. Groups and funder headings with nothing left are hidden. The choices are kept in the
// address (?member=…&when=current&view=timeline) so a view can be shared.
// Search ignores accents and case: "lopez" finds López
const fold = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
const pf = document.querySelector("[data-pfilter]");
if (pf) {
  const rows = [...document.querySelectorAll(".prow")];
  const groups = [...document.querySelectorAll(".group")];
  const jump = document.querySelector(".jump");
  const tl = document.querySelector("[data-ptimeline]");
  const statusEl = pf.querySelector("[data-pfilter-status]");
  const resetBtn = pf.querySelector("[data-pfilter-reset]");
  const emptyEl = document.querySelector("[data-pfilter-empty]");
  const viewBtns = [...pf.querySelectorAll("[data-pview]")];
  const fields = ["q", "member", "when", "year", "funder"].map((n) => pf.elements.namedItem(n)).filter(Boolean);
  const today = new Date();
  const day = (s) => (s ? new Date(`${s}T00:00:00`) : null);
  const info = new Map(rows.map((r) => [r, {
    text: fold(r.textContent),
    start: day(r.dataset.start), end: day(r.dataset.end),
    name: r.querySelector(".plist__name")?.textContent ?? "",
    href: r.querySelector("a")?.getAttribute("href") ?? "#",
    years: r.querySelector(".plist__years")?.textContent ?? "",
    group: r.closest(".group"),
  }]));
  const when = (i) => (!i.start ? "" : i.start > today ? "upcoming" : i.end && i.end < today ? "past" : "current");
  // Offer "Starting soon" only when something is starting soon
  const soon = pf.querySelector('option[value="upcoming"]');
  if (soon && !rows.some((r) => when(info.get(r)) === "upcoming")) soon.remove();
  let view = "list";

  const drawTimeline = (shown) => {
    tl.replaceChildren();
    const dated = shown.filter((r) => info.get(r).start);
    if (!dated.length) return;
    const y0 = Math.min(...dated.map((r) => info.get(r).start.getFullYear()));
    const y1 = Math.max(...dated.map((r) => (info.get(r).end ?? info.get(r).start).getFullYear()), today.getFullYear());
    const from = new Date(y0, 0, 1).getTime(), to = new Date(y1 + 1, 0, 1).getTime();
    const pos = (d) => ((d.getTime() - from) / (to - from)) * 100;
    const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };
    const wrap = el("div", "ptl__scroll");
    const inner = el("div", "ptl__inner");
    inner.style.setProperty("--years", String(y1 - y0 + 1));
    const axis = el("div", "ptl__axis");
    axis.append(el("span", "ptl__corner"));
    const scale = el("div", "ptl__scale");
    for (let y = y0; y <= y1; y++) scale.append(el("span", "", String(y)));
    axis.append(scale);
    inner.append(axis);
    const now = el("div", "ptl__today");
    now.style.setProperty("--x", String(pos(today)));
    now.title = "Today";
    groups.forEach((g) => {
      const mine = dated.filter((r) => info.get(r).group === g);
      if (!mine.length) return;
      inner.append(el("h2", "ptl__group", g.querySelector("h2")?.textContent.trim() ?? ""));
      mine.sort((a, b) => info.get(a).start - info.get(b).start).forEach((r) => {
        const i = info.get(r);
        const row = el("div", "ptl__row");
        const label = el("a", "ptl__name", i.name);
        label.href = i.href;
        label.title = i.name;
        const track = el("div", "ptl__track");
        const bar = el("a", `ptl__bar ptl__bar--${when(i)}`);
        bar.href = i.href;
        bar.setAttribute("aria-label", `${i.name}, ${i.years}`);
        bar.title = `${i.name} · ${i.years}`;
        const left = pos(i.start), right = pos(i.end ?? i.start);
        bar.style.left = `${left}%`;
        bar.style.width = `max(6px, ${right - left}%)`;
        track.append(bar);
        row.append(label, track);
        inner.append(row);
      });
    });
    inner.append(now);
    // Key: only the kinds of bar on show, then today's line
    const key = el("p", "ptl__key");
    const kinds = new Set(dated.map((r) => when(info.get(r))));
    [["current", "Current"], ["upcoming", "Starting soon"], ["past", "Past"]].filter(([k]) => kinds.has(k)).forEach(([k, t]) => {
      const item = el("span", "ptl__keyitem", t);
      item.prepend(el("span", `ptl__swatch ptl__bar--${k}`));
      key.append(item);
    });
    const t = el("span", "ptl__keyitem", "Today");
    t.prepend(el("span", "ptl__swatch ptl__swatch--today"));
    key.append(t);
    wrap.append(inner);
    tl.append(key, wrap);
  };

  const run = () => {
    const v = Object.fromEntries(fields.map((f) => [f.name, f.value.trim()]));
    const q = fold(v.q || "");
    const year = Number(v.year) || 0;
    const shown = [];
    rows.forEach((r) => {
      const i = info.get(r);
      const ok = (!q || i.text.includes(q))
        && (!v.member || r.dataset.members.split(" ").includes(v.member))
        && (!v.when || when(i) === v.when)
        && (!year || (Number(r.dataset.from) <= year && year <= Number(r.dataset.to)))
        && (!v.funder || r.dataset.funder === v.funder);
      r.hidden = !ok;
      if (ok) shown.push(r);
    });
    groups.forEach((g) => {
      let n = 0;
      g.querySelectorAll(".plist__sub").forEach((s) => {
        const k = s.querySelectorAll(".prow:not([hidden])").length;
        s.hidden = k === 0;
        n += k;
      });
      g.hidden = n === 0 || view === "timeline";
      const link = document.querySelector(`[data-pgroup-link="${g.id}"]`);
      if (link) link.hidden = n === 0;
    });
    if (jump) jump.hidden = view === "timeline";
    tl.hidden = view !== "timeline";
    if (view === "timeline") drawTimeline(shown);
    viewBtns.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.pview === view)));
    const active = fields.some((f) => f.value);
    statusEl.textContent = active ? `Showing ${shown.length} of ${rows.length} projects` : "";
    resetBtn.hidden = !active;
    if (emptyEl) emptyEl.hidden = shown.length > 0;
    const params = new URLSearchParams();
    fields.forEach((f) => { if (f.value) params.set(f.name, f.value); });
    if (view === "timeline") params.set("view", "timeline");
    const qs = params.toString();
    history.replaceState(null, "", qs ? `?${qs}` : location.pathname);
  };
  const start = new URLSearchParams(location.search);
  fields.forEach((f) => { if (start.has(f.name)) f.value = start.get(f.name); });
  if (start.get("view") === "timeline") view = "timeline";
  viewBtns.forEach((b) => b.addEventListener("click", () => { view = b.dataset.pview; run(); }));
  pf.addEventListener("input", run);
  pf.addEventListener("submit", (e) => e.preventDefault());
  pf.addEventListener("reset", () => setTimeout(run));
  document.querySelector("[data-pfilter-clear]")?.addEventListener("click", () => pf.reset());
  run();
}
