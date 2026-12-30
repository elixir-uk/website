// Opportunity page: a link in "On this page" to a closed section (Scope, Eligibility…) opens it,
// and so does arriving at the page with that section in the address.
const open = (id) => {
  const el = id && document.getElementById(decodeURIComponent(id));
  if (el && el.tagName === "DETAILS") el.open = true;
};
open(location.hash.slice(1));
window.addEventListener("hashchange", () => open(location.hash.slice(1)));
document.querySelectorAll(".opp-toc a").forEach((a) => a.addEventListener("click", () => open(a.hash.slice(1))));
