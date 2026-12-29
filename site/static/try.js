// The question works without this file. The file adds a message for screen readers and more questions.
const questions = [...document.querySelectorAll(".question")];

questions.forEach((question, i) => {
  const live = question.querySelector(".live");
  const next = question.querySelector(".next");
  question.addEventListener("change", (event) => {
    const choice = event.target.closest(".choice");
    live.textContent = choice.querySelector(".result").textContent;
    if ("right" in choice.dataset && questions[i + 1]) next.hidden = false;
  });
  next.addEventListener("click", () => {
    question.hidden = true;
    questions[i + 1].hidden = false;
    questions[i + 1].querySelector("input").focus();
  });
});
