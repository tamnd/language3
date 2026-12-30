// The way of the units shows what this browser has done. The lessons write it: localStorage.lessons = {"vi/a1/1": 1}.
// The page is complete without this file: then the button starts the first unit.
let done = {};
try { done = JSON.parse(localStorage.getItem("lessons")) ?? {}; } catch { /* no unit is done */ }
const units = [...document.querySelectorAll(".path .ready")];
for (const unit of units) {
  if (!done[unit.dataset.unit]) continue;
  unit.classList.add("done");
  unit.querySelector(".done-word").hidden = false;
}
const next = units.find((unit) => !unit.classList.contains("done"));
const button = document.querySelector(".button[data-continue]");
if (button && next && next !== units[0]) {
  button.href = next.querySelector("a").href;
  button.textContent = `${button.dataset.continue}: ${next.querySelector(".number").textContent}`;
}
