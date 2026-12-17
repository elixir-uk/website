// Page: story – reading progress along the top (_story.scss): how far through the text the reader is, from 0 to 1.
const bar = document.querySelector("[data-progress]");
const text = document.querySelector("[data-content]");
const header = document.querySelector(".site-header");
if (bar && text) {
  let queued = false;
  const place = () => bar.style.setProperty("--under-header", `${header ? header.getBoundingClientRect().bottom : 0}px`);
  const update = () => {
    queued = false;
    const r = text.getBoundingClientRect();
    const read = Math.min(1, Math.max(0, (innerHeight * 0.4 - r.top) / r.height));
    bar.style.setProperty("--read", read.toFixed(4));
    bar.classList.toggle("is-on", read > 0);
  };
  const ask = () => { if (!queued) { queued = true; requestAnimationFrame(update); } };
  addEventListener("scroll", ask, { passive: true });
  addEventListener("resize", () => { place(); ask(); });
  place();
  update();
}
