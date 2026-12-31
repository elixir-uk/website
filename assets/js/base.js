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

// Event times are printed in the event's own time zone ("14:00 – 15:00 GMT"). On an event's page, visitors whose
// time zone differs from the event's get a second line with the time where they are, named: "Your time: 15:00 – 16:00 CET".
// The day is added when it differs from the event's.
if (document.body.classList.contains("pg-event")) {
  const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
  const fmt = (d, tz, opts) => new Date(d).toLocaleString("en-GB", { timeZone: tz, ...opts });
  const clock = (d) => fmt(d, zone, { hour: "2-digit", minute: "2-digit", hour12: false });
  const day = (d, tz) => fmt(d, tz, { day: "numeric", month: "short" });
  const label = (d) => new Intl.DateTimeFormat("en-GB", { timeZone: zone, timeZoneName: "short" })
    .formatToParts(new Date(d)).find((p) => p.type === "timeZoneName").value;
  document.querySelectorAll("time.t-local[datetime]").forEach((t) => {
    const start = t.getAttribute("datetime");
    const end = t.dataset.end;
    const eventZone = t.dataset.zone || "Europe/London";
    if (fmt(start, zone) === fmt(start, eventZone)) return;   // same clock time where the visitor is
    // The visitor's day is named only when it isn't the event's day, or when the event runs past their midnight
    const dStart = day(start, zone);
    const other = dStart !== day(start, eventZone);
    let text;
    if (!end) text = `${clock(start)}${other ? ` on ${dStart}` : ""}`;
    else if (day(end, zone) === dStart) text = `${clock(start)} – ${clock(end)}${other ? ` on ${dStart}` : ""}`;
    else text = `${clock(start)} on ${dStart} – ${clock(end)} on ${day(end, zone)}`;
    const mine = document.createElement("span");
    mine.className = "t-local__mine";
    mine.textContent = `Your time: ${text} ${label(start)}`;
    t.after(mine);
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
