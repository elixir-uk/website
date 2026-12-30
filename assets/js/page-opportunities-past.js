// Past opportunities: filter the cards by words in them and by type, as you type
const form = document.querySelector("[data-past-filter]");
const items = [...document.querySelectorAll("[data-past-list] > li")];
const count = document.querySelector("[data-past-count]");
const none = document.querySelector("[data-past-none]");
const norm = (s) => s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
const run = () => {
  const words = norm(form.q.value).split(/\s+/).filter(Boolean);
  const type = form.type.value;
  let shown = 0;
  items.forEach((li) => {
    const text = norm(li.textContent);
    const meta = li.querySelector(".card__meta");
    const ok = words.every((w) => text.includes(w)) && (!type || (meta && meta.textContent.trim() === type));
    li.hidden = !ok;
    if (ok) shown += 1;
  });
  count.textContent = shown;
  none.hidden = shown > 0;
};
form.addEventListener("input", run);
form.addEventListener("submit", (e) => e.preventDefault());
