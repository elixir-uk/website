// Page: story (_story.scss)
const still = matchMedia("(prefers-reduced-motion: reduce)");

// Reading progress: a bar along the bottom of the menu bar showing how far through the text the reader is (0 to 1)
const bar = document.querySelector("[data-progress]");
const text = document.querySelector("[data-content]");
const header = document.querySelector(".site-header");
if (bar && text && header) {
  header.append(bar);
  let queued = false;
  const update = () => {
    queued = false;
    const r = text.getBoundingClientRect();
    const read = Math.min(1, Math.max(0, (innerHeight * 0.4 - r.top) / r.height));
    bar.style.setProperty("--read", read.toFixed(4));
    bar.classList.toggle("is-on", read > 0);
  };
  const ask = () => { if (!queued) { queued = true; requestAnimationFrame(update); } };
  addEventListener("scroll", ask, { passive: true });
  addEventListener("resize", ask);
  update();
}

// Lead photo drifts a little inside its frame while it is on screen (the photo is 14% taller than its frame)
const lead = document.querySelector(".a-lead img");
if (lead && !still.matches) {
  let queued = false;
  const drift = () => {
    queued = false;
    const r = lead.parentElement.getBoundingClientRect();
    if (r.bottom < 0 || r.top > innerHeight) return;
    const k = Math.min(1, Math.max(0, (innerHeight - r.top) / (innerHeight + r.height)));
    lead.style.setProperty("--py", `${((0.5 - k) * 12).toFixed(2)}%`);
  };
  addEventListener("scroll", () => { if (!queued) { queued = true; requestAnimationFrame(drift); } }, { passive: true });
  drift();
}
