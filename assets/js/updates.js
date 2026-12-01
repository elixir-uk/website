// Quick updates: filter by search text and by ticking years, source websites, Communities and members.
// Within a filter any ticked box matches; across filters every one with something ticked has to match.
// The choices are kept in the address so a view can be shared.
const fold = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
const uf = document.querySelector("[data-ufilter]");
if (uf) {
  const rows = [...document.querySelectorAll("[data-updlist] li")];
  const q = uf.elements.namedItem("q");
  const multis = [...uf.querySelectorAll("[data-multi]")];
  const names = multis.map((m) => m.dataset.multi);
  const statusEl = uf.querySelector("[data-ufilter-status]");
  const resetBtn = uf.querySelector("[data-ufilter-reset]");
  const emptyEl = document.querySelector("[data-ufilter-empty]");
  const text = new Map(rows.map((r) => [r, fold(r.textContent)]));
  const values = {
    year: (r) => [r.dataset.year],
    host: (r) => [r.dataset.host],
    act: (r) => r.dataset.acts.split(" "),
    mem: (r) => r.dataset.mems.split(" "),
  };
  const ticked = (n) => [...uf.querySelectorAll(`input[name="${n}"]:checked`)].map((c) => c.value);
  const label = (m) => {
    const out = m.querySelector("[data-multi-value]");
    const on = [...m.querySelectorAll("input:checked")];
    out.textContent = !on.length ? out.dataset.all : on.length === 1 ? on[0].nextElementSibling.textContent : `${on.length} selected`;
  };
  document.addEventListener("click", (e) => multis.forEach((m) => { if (!m.contains(e.target)) m.querySelector("details").open = false; }));
  uf.addEventListener("keydown", (e) => {
    const d = e.target.closest("details");
    if (e.key === "Escape" && d?.open) { d.open = false; d.querySelector("summary").focus(); }
  });
  const run = () => {
    const v = Object.fromEntries(names.map((n) => [n, ticked(n)]));
    const s = fold(q.value.trim());
    multis.forEach(label);
    let shown = 0;
    rows.forEach((r) => {
      const ok = (!s || text.get(r).includes(s))
        && Object.entries(values).every(([n, get]) => !v[n]?.length || v[n].some((x) => get(r).includes(x)));
      r.hidden = !ok;
      if (ok) shown += 1;
    });
    const active = !!s || names.some((n) => v[n].length);
    statusEl.textContent = active ? `Showing ${shown} of ${rows.length} updates` : "";
    resetBtn.hidden = !active;
    if (emptyEl) emptyEl.hidden = shown > 0;
    const params = new URLSearchParams();
    if (q.value.trim()) params.set("q", q.value.trim());
    names.forEach((n) => { if (v[n].length) params.set(n, v[n].join(",")); });
    const qs = params.toString();
    history.replaceState(null, "", (qs ? `?${qs}` : location.pathname) + location.hash);
  };
  const start = new URLSearchParams(location.search);
  if (start.has("q")) q.value = start.get("q");
  names.forEach((n) => (start.get(n) || "").split(",").filter(Boolean).forEach((val) => {
    uf.querySelectorAll(`input[name="${n}"]`).forEach((c) => { if (c.value === val) c.checked = true; });
  }));
  uf.addEventListener("input", run);
  uf.addEventListener("submit", (e) => e.preventDefault());
  uf.addEventListener("reset", () => setTimeout(run));
  document.querySelector("[data-ufilter-clear]")?.addEventListener("click", () => uf.reset());
  run();
}
