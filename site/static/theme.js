// The page is white. A reader can switch it to dark, and the browser keeps the choice for the next page.
// The file stands in the head, so that a dark page is dark from its first moment.
// It also takes a reader who came with http to https. After that, the browser uses only https for this site.
if (location.protocol === "http:" && location.hostname === "language3.tamnd.com") location.protocol = "https:";
const root = document.documentElement;
let theme = "light";
try { theme = localStorage.getItem("theme") ?? theme; } catch { /* the browser lets no page keep a value */ }
root.dataset.theme = theme === "dark" ? "dark" : "light";

document.addEventListener("DOMContentLoaded", () => {
  const button = document.querySelector(".theme");
  button.hidden = false;
  button.addEventListener("click", () => {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    try { localStorage.setItem("theme", root.dataset.theme); } catch { /* the choice is then only for this page */ }
  });
});
