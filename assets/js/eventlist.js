// Past events: filter by search text and by ticking types, years, Communities or Clubs, members and materials.
// Within a filter any ticked box matches; across filters every one with something ticked has to match.
// Years with nothing left are hidden. The choices are kept in the address so a view can be shared.
const fold = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
const ef = document.querySelector("[data-efilter]");
if (ef) {
  const rows = [...document.querySelectorAll("[data-past] li")];
  const years = [...document.querySelectorAll("[data-yeargroup]")];
  const q = ef.elements.namedItem("q");
  const ext = ef.elements.namedItem("ext");
  const multis = [...ef.querySelectorAll("[data-multi]")];
  const names = multis.map((m) => m.dataset.multi);
  const statusEl = ef.querySelector("[data-efilter-status]");
  const resetBtn = ef.querySelector("[data-efilter-reset]");
  const emptyEl = document.querySelector("[data-efilter-empty]");
  const text = new Map(rows.map((r) => [r, fold(r.textContent)]));
  const values = {
    type: (r) => [r.dataset.type],
    year: (r) => [r.dataset.year],
    act: (r) => r.dataset.acts.split(" "),
    mem: (r) => r.dataset.mems.split(" "),
  };
  const ticked = (n) => [...ef.querySelectorAll(`input[name="${n}"]:checked`)].map((c) => c.value);
  const label = (m) => {
    const out = m.querySelector("[data-multi-value]");
    const on = [...m.querySelectorAll("input:checked")];
    out.textContent = !on.length ? out.dataset.all : on.length === 1 ? on[0].nextElementSibling.textContent : `${on.length} selected`;
  };
  document.addEventListener("click", (e) => multis.forEach((m) => { if (!m.contains(e.target)) m.querySelector("details").open = false; }));
  ef.addEventListener("keydown", (e) => {
    const d = e.target.closest("details");
    if (e.key === "Escape" && d?.open) { d.open = false; d.querySelector("summary").focus(); }
  });
  const run = () => {
    const v = Object.fromEntries(names.map((n) => [n, ticked(n)]));
    const s = fold(q.value.trim());
    multis.forEach(label);
    let shown = 0;
    rows.forEach((r) => {
      const has = r.dataset.extras.split(" ");
      const ok = (r.dataset.external === undefined || !!ext?.checked)
        && (!s || text.get(r).includes(s))
        && Object.entries(values).every(([n, get]) => !v[n]?.length || v[n].some((x) => get(r).includes(x)))
        // Materials: each ticked box is required, so "recording" and "slides" together means both
        && (v.extra || []).every((x) => has.includes(x));
      r.hidden = !ok;
      if (ok) shown += 1;
    });
    years.forEach((y) => { y.hidden = !y.querySelector("li:not([hidden])"); });
    const active = !!s || names.some((n) => v[n].length) || !!ext?.checked;
    const total = rows.filter((r) => r.dataset.external === undefined || ext?.checked).length;
    statusEl.textContent = active ? `Showing ${shown} of ${total} past events` : "";
    resetBtn.hidden = !active;
    if (emptyEl) emptyEl.hidden = shown > 0;
    const params = new URLSearchParams();
    if (q.value.trim()) params.set("q", q.value.trim());
    names.forEach((n) => { if (v[n].length) params.set(n, v[n].join(",")); });
    if (ext?.checked) params.set("ext", "1");
    const qs = params.toString();
    history.replaceState(null, "", (qs ? `?${qs}` : location.pathname) + location.hash);
  };
  const start = new URLSearchParams(location.search);
  if (start.has("q")) q.value = start.get("q");
  if (ext && start.get("ext") === "1") ext.checked = true;
  names.forEach((n) => (start.get(n) || "").split(",").filter(Boolean).forEach((val) => {
    ef.querySelectorAll(`input[name="${n}"]`).forEach((c) => { if (c.value === val) c.checked = true; });
  }));
  ef.addEventListener("input", run);
  ef.addEventListener("submit", (e) => e.preventDefault());
  ef.addEventListener("reset", () => setTimeout(run));
  document.querySelector("[data-efilter-clear]")?.addEventListener("click", () => ef.reset());
  run();
}

// Upcoming: show everything, or only ELIXIR-UK's own events
const evSwitch = document.querySelectorAll("[data-evswitch]");
evSwitch.forEach((b) => b.addEventListener("click", () => {
  const ours = b.dataset.evswitch === "ours";
  evSwitch.forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
  document.querySelectorAll("[data-upcoming] [data-external]").forEach((li) => { li.hidden = ours; });
}));
