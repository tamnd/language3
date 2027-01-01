// The pages of a language and of a book show what this browser has done. The lessons write it:
// localStorage.lessons = {"vi/a1/1": 1}. The pages are complete without this file: then the button starts the first unit.
let done = {};
try { done = JSON.parse(localStorage.getItem("lessons")) ?? {}; } catch { /* no unit is done */ }
const units = [];
for (const book of document.querySelectorAll("[data-units]")) { // the page of a language: one line for each book
  const mine = book.dataset.units.split(" ").map((n) => ({ key: `${book.dataset.way}/${n}`, name: `${book.parentNode.querySelector("h3").textContent} \u00b7 ${n}` }));
  const count = mine.filter((unit) => done[unit.key]).length;
  const word = book.querySelector("b");
  word.textContent = `${count} /`;
  word.hidden = !count;
  units.push(...mine);
}
for (const unit of document.querySelectorAll("[data-unit]")) { // the page of a book: one line for each unit
  const key = unit.dataset.unit;
  units.push({ key, name: unit.querySelector(".number").textContent });
  unit.classList.toggle("done", Boolean(done[key]));
  unit.querySelector(".done-word").hidden = !done[key];
}
// The button goes on after the last unit that is done, because a learner can start in the middle. At the end it goes
// back to the first unit that is not done.
const last = units.findLastIndex((unit) => done[unit.key]);
const next = units[last + 1] ?? units.find((unit) => !done[unit.key]);
const button = document.querySelector("[data-continue]");
if (last >= 0 && next) {
  button.href = button.href.replace(/learn\/[^?]*/, `learn/${next.key}/`);
  button.textContent = `${button.dataset.continue}: ${next.name}`;
}
