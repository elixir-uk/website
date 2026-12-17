// Every page: scroll reveal and tabs rebuilt from WordPress content
const els = document.querySelectorAll("[data-reveal]");
if (!("IntersectionObserver" in window)) {
  els.forEach((el) => el.classList.add("is-visible"));
} else {
  const io = new IntersectionObserver(
    (entries) => entries.forEach((e) => {
      if (e.isIntersecting) {
        e.target.classList.add("is-visible");
        io.unobserve(e.target);
      }
    }),
    { rootMargin: "0px 0px -10% 0px" }
  );
  els.forEach((el) => io.observe(el));
}
document.querySelectorAll("[data-tabs]").forEach((box) => {
  const tabs = [...box.querySelectorAll("[role=tab]")];
  const show = (t) => tabs.forEach((b) => {
    const on = b === t;
    b.setAttribute("aria-selected", String(on));
    b.tabIndex = on ? 0 : -1;
    const p = document.getElementById(b.getAttribute("aria-controls"));
    if (p) p.hidden = !on;
  });
  tabs.forEach((b, i) => {
    b.addEventListener("click", () => show(b));
    b.addEventListener("keydown", (e) => {
      const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
      if (d) {
        const n = tabs[(i + d + tabs.length) % tabs.length];
        n.focus();
        show(n);
      }
    });
  });
});

// Event times are printed in UK time (GMT or BST). Visitors whose own time zone is different also get the time
// where they are, worked out by the browser: "10:00 AM GMT (11:00 AM your time)".
{
  const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
  const sameAsUK = (d) => new Date(d).toLocaleString("en-GB", { timeZone: zone }) === new Date(d).toLocaleString("en-GB", { timeZone: "Europe/London" });
  const clock = (d) => new Date(d).toLocaleTimeString("en-GB", { hour: "numeric", minute: "2-digit", hour12: true, timeZone: zone }).toUpperCase().replace(/\s+/g, " ");
  document.querySelectorAll("time.t-local[datetime]").forEach((t) => {
    const start = t.getAttribute("datetime");
    if (!zone || sameAsUK(start)) return;
    const end = t.dataset.end;
    const local = document.createElement("span");
    local.className = "t-local__mine";
    const day = (d) => new Date(d).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: zone });
    const multi = end && day(start) !== day(end);
    local.textContent = multi
      ? ` (${clock(start)} on ${day(start)} – ${clock(end)} on ${day(end)} your time)`
      : ` (${clock(start)}${end ? " – " + clock(end) : ""} your time)`;
    t.after(local);
  });
}

// Publications with a DOI: a button to copy the citation
document.querySelectorAll(".publication [data-cite]").forEach((cite) => {
  if (!navigator.clipboard) return;
  const b = document.createElement("button");
  b.type = "button";
  b.className = "linkish";
  b.textContent = "Copy citation";
  b.addEventListener("click", () => navigator.clipboard.writeText(cite.textContent.trim()).then(() => {
    b.textContent = "Copied";
    setTimeout(() => { b.textContent = "Copy citation"; }, 2000);
  }));
  cite.parentNode.querySelector(".publication__act").append(b);
});

// Page transitions: name the clicked card's photo so it grows into the photo at the top of the next page (_global.scss).
// Only one element may carry the name, so it is cleared again when the page comes back from the browser's history.
document.addEventListener("click", (e) => {
  const card = e.target.closest?.("a.pcard, a.feature");
  const media = card?.querySelector(".pcard__media, .feature__media");
  if (media) media.style.viewTransitionName = "vt-photo";
});
addEventListener("pageshow", () => document.querySelectorAll(".pcard__media, .feature__media").forEach((m) => { m.style.viewTransitionName = ""; }));
