const quiz = document.getElementById("finder-quiz");
const steps = Array.from(quiz.querySelectorAll("[data-step]"));
const next = quiz.querySelector("#finder-next");
const back = quiz.querySelector("#finder-back");
const submit = quiz.querySelector('[type="submit"]');
const progress = quiz.querySelector("#finder-progress");
const meter = quiz.querySelector("#finder-meter");
const budget = quiz.querySelector("#id_budget");
const presets = quiz.querySelector("#budget-presets");
presets.hidden = false;
function syncBudget() {
  for (const button of presets.children) button.setAttribute("aria-pressed", String(button.dataset.budget === budget.value));
}
for (const button of presets.children) button.onclick = () => {
  budget.value = button.dataset.budget;
  syncBudget();
};
budget.addEventListener("input", syncBudget);
syncBudget();
let current = 0;

function showStep(index, moveFocus) {
  current = index;
  steps.forEach((step, i) => { step.hidden = i !== index; });
  back.hidden = index === 0;
  next.hidden = index === steps.length - 1;
  submit.hidden = !next.hidden;
  meter.hidden = false;
  meter.value = index + 1;
  progress.hidden = false;
  progress.textContent = "Question " + (index + 1) + " of " + steps.length;
  if (moveFocus) (steps[index].querySelector("input:checked") || steps[index].querySelector("input")).focus();
}

function advance() {
  if (steps[current].querySelector("input,select").reportValidity()) showStep(current + 1, true);
}

back.addEventListener("click", () => showStep(current - 1, true));
next.addEventListener("click", advance);
quiz.addEventListener("submit", event => {
  if (current < steps.length - 1) {
    event.preventDefault();
    advance();
  }
});
const invalid = steps.findIndex(step => step.querySelector(".errorlist"));
showStep(Math.max(0, invalid), false);
