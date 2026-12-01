// Page: activity
document.querySelectorAll("[data-more-people]").forEach((b) => b.addEventListener("click", () => {
  (b.previousElementSibling ?? b.parentElement)?.querySelectorAll("li[hidden]").forEach((li) => li.hidden = false);
  b.remove();
}));

// Past calls: folded until asked for
document.querySelectorAll("[data-past-toggle]").forEach((b) => {
  const label = b.textContent;
  b.addEventListener("click", () => {
    const list = document.getElementById(b.getAttribute("aria-controls"));
    const open = list.hidden;
    list.hidden = !open;
    b.setAttribute("aria-expanded", String(open));
    b.textContent = open ? "Hide past " + (label.includes("calls") ? "calls" : "events") : label;
  });
});
