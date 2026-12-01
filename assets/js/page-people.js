// Page: people – search, role in ELIXIR-UK, member or collaborator and organisation, kept in the address (?q=&role=&kind=&org=)
const form = document.querySelector("[data-people-filter]");
const items = [...document.querySelectorAll(".people-grid li")];
const status = document.querySelector("[data-people-status]");
const reset = document.querySelector("[data-people-reset]");
const empty = document.querySelector("[data-people-empty]");
// Search ignores accents and case: "xenia" finds Xènia, "lopez" finds López
const fold = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
items.forEach((li) => { li.dataset.q = fold(li.dataset.q ?? ""); });
const fields = { q: form.q, role: form.role, kind: form.kind, org: form.org };

const run = () => {
  const q = fold(fields.q.value.trim());
  const role = fields.role.value;
  const kind = fields.kind.value;
  // The organisation list only offers organisations of the chosen kind
  fields.org.querySelectorAll("optgroup").forEach((g) => {
    const off = Boolean(kind) && g.dataset.kind !== kind;
    g.hidden = off;
    g.disabled = off;
    if (off && g.contains(fields.org.selectedOptions[0])) fields.org.value = "";
  });
  const org = fields.org.value;
  let n = 0;
  items.forEach((li) => {
    const ok = (!q || (li.dataset.q ?? "").includes(q))
      && (!role || (li.dataset.g ?? "").split(" ").includes(role))
      && (!kind || li.dataset.kind === kind)
      && (!org || li.dataset.org === org);
    li.hidden = !ok;
    if (ok) n++;
  });
  const on = Boolean(q || role || kind || org);
  status.textContent = on ? `${n} ${n === 1 ? "person" : "people"}` : "";
  reset.hidden = !on;
  empty.hidden = n > 0;
  const params = new URLSearchParams();
  Object.entries(fields).forEach(([k, el]) => { if (el.value.trim()) params.set(k, el.value.trim()); });
  const qs = params.toString();
  history.replaceState(null, "", qs ? `?${qs}` : location.pathname);
};

// Start from the address; old links used #steering-committee etc.
const params = new URLSearchParams(location.search);
Object.entries(fields).forEach(([k, el]) => {
  const v = params.get(k);
  if (v && (el.tagName !== "SELECT" || [...el.options].some((o) => o.value === v))) el.value = v;
});
const hash = location.hash.slice(1);
if (hash && [...fields.role.options].some((o) => o.value === hash)) fields.role.value = hash;

form.addEventListener("input", run);
form.addEventListener("change", run);
form.addEventListener("submit", (e) => e.preventDefault());
form.addEventListener("reset", () => setTimeout(run));
document.querySelector("[data-people-clear]").addEventListener("click", () => { form.reset(); run(); });
run();
