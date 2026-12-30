// Members page: membership timeline (_timeline.scss). Draws the step line – flat across each year at that year's total,
// rising where members joined – measured from the columns, and redrawn when the width changes. Drawn in once on screen.
const tl = document.querySelector("[data-timeline]");
if (tl) {
  const svg = tl.querySelector(".tl__line"), path = svg.querySelector("path"), cols = [...tl.querySelectorAll(".tl__col")];
  const draw = () => {
    if (!svg.getClientRects().length) return;                       // hidden on phones
    const z = parseFloat(getComputedStyle(document.documentElement).zoom) || 1, box = svg.getBoundingClientRect();
    const W = box.width / z, H = box.height / z;
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    let d = "";
    cols.forEach((c, k) => {
      const r = c.getBoundingClientRect(), x0 = (r.left - box.left) / z, x1 = (r.right - box.left) / z;
      const y = H - H * parseFloat(getComputedStyle(c).getPropertyValue("--h"));
      d += `${k ? "L" : "M"}${x0.toFixed(1)},${y.toFixed(1)} L${x1.toFixed(1)},${y.toFixed(1)} `;
    });
    path.setAttribute("d", d.trim());
    path.style.setProperty("--len", Math.ceil(path.getTotalLength()));
  };
  draw();
  new ResizeObserver(draw).observe(tl.querySelector(".tl__cols"));
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches && tl.getBoundingClientRect().top > innerHeight) {
    tl.classList.add("will-animate");
    new IntersectionObserver((es, o) => es.forEach((e) => { if (e.isIntersecting) { tl.classList.add("is-in"); o.disconnect(); } }), { threshold: 0.3 }).observe(tl);
  }
}
