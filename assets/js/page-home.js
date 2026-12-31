// Page: home
const dlg = document.getElementById("story-video");
document.querySelectorAll("[data-video]").forEach((b) => b.addEventListener("click", () => {
  if (!dlg) return;
  const src = `https://www.youtube-nocookie.com/embed/${b.dataset.video}?autoplay=1&rel=0`;
  dlg.querySelector(".video-dialog__frame").innerHTML =
    `<iframe src="${src}" title="ELIXIR-UK \u2013 our story" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen></iframe>`;
  dlg.showModal();
}));
const close = () => {
  if (!dlg) return;
  dlg.close();
  dlg.querySelector(".video-dialog__frame").innerHTML = "";
};
dlg?.querySelector("[data-close]")?.addEventListener("click", close);
dlg?.addEventListener("click", (e) => {
  if (e.target === dlg) close();
});
dlg?.addEventListener("cancel", () => setTimeout(close));

// Hero orbit: turn the rings with the scroll (_heroorbit.scss). Nothing moves for people who ask for reduced motion.
const orbit = document.querySelector("[data-orbit]");
const still = matchMedia("(prefers-reduced-motion: reduce)");
if (orbit) {
  let queued = false;
  const turn = () => {
    queued = false;
    orbit.style.setProperty("--sr", still.matches ? 0 : (scrollY * 0.06).toFixed(2));
  };
  addEventListener("scroll", () => { if (!queued) { queued = true; requestAnimationFrame(turn); } }, { passive: true });
  still.addEventListener("change", turn);
}

// Numbers count up once when they come into view (the real figure is already in the page, so nothing is lost without this)
if (!still.matches && "IntersectionObserver" in window) {
  const io = new IntersectionObserver((es) => es.forEach((e) => {
    if (!e.isIntersecting) return;
    io.unobserve(e.target);
    const b = e.target, n = +b.dataset.count, t0 = performance.now();
    const step = (t) => { const k = Math.min(1, (t - t0) / 1400); b.textContent = Math.round(n * (1 - Math.pow(1 - k, 3))); if (k < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  }), { threshold: 0.6 });
  document.querySelectorAll("[data-count]").forEach((b) => { if (b.getBoundingClientRect().top > innerHeight) { b.textContent = "0"; io.observe(b); } });
}
