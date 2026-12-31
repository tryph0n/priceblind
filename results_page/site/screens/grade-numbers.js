/* The list of the numbers: which answers are graded, begun or left, and the way to any of them. It never says a grade: the
 * grades given before would weigh on the next one.
 */

import { findState, listLeft } from "../calc/way.js";
import { el } from "../parts/dom.js";
import { NOTICES, NUMBERS, STATES, writeAll, writeLeft, writeRange } from "./grade-words.js";

/** @typedef {import("../data/to-grade.js").Answer} Answer */
/** @typedef {(answer: Answer) => void} Open */

/**
 * The list is drawn again after each gesture. The field stays, because the person can be typing in it.
 * @param {Answer[]} answers
 * @param {Open} open
 */
export function makeNumbers(answers, open) {
  const left = el("p", { class: "quiet" });
  const grid = el("ol", { class: "hundred" });
  const { node: form, field } = makeGoTo(answers, open);
  const legend = Object.entries(STATES).map(([state, name]) => el("li", {}, el("i", { class: `is-${state}` }), name));
  return {
    node: el(
      "section",
      { class: "numbers", "aria-label": writeAll(answers.length) },
      el("h2", {}, writeAll(answers.length)),
      left,
      grid,
      el("ul", { class: "legend", "aria-hidden": "true" }, ...legend),
      form,
    ),
    field,
    /**
     * @param {number | null} number the answer on the screen, or null at the end
     * @param {import("../state/notebook.js").Notebook} notebook
     */
    follow(number, { grades, isRefused }) {
      left.replaceChildren(writeLeft(listLeft(answers, grades).length));
      if (isRefused()) left.append(", ", el("b", {}, NOTICES.unkept));
      grid.replaceChildren(...answers.map((answer) => drawNumber(answer, answer.number === number, grades, open)));
    },
  };
}

/**
 * @param {Answer} answer
 * @param {boolean} isHere
 * @param {import("../calc/way.js").Grades} grades
 * @param {Open} open
 */
function drawNumber(answer, isHere, grades, open) {
  const { number } = answer;
  const state = findState(answer, grades);
  const name = `${number}, ${STATES[state]}`;
  const button = el(
    "button",
    { type: "button", class: `is-${state}`, id: `go-${number}`, "aria-label": name, "aria-current": String(isHere) },
    String(number),
  );
  button.addEventListener("click", () => open(answer));
  return el("li", {}, button);
}

/**
 * @param {Answer[]} answers
 * @param {Open} open
 */
function makeGoTo(answers, open) {
  const field = /** @type {HTMLInputElement} */ (
    el("input", {
      type: "text",
      id: "go-to",
      inputmode: "numeric",
      autocomplete: "off",
      "aria-describedby": "go-to-said",
    })
  );
  const said = el("p", { id: "go-to-said", role: "status" });
  const button = el("button", { type: "submit" }, NUMBERS.go);
  const node = el("form", { class: "go-to" }, el("label", { for: "go-to" }, NUMBERS.go_to), field, button, said);
  node.addEventListener("submit", (event) => {
    event.preventDefault();
    const found = answers.find(({ number }) => String(number) === field.value.trim());
    field.setAttribute("aria-invalid", String(!found));
    said.textContent = found ? "" : writeRange(answers[0].number, answers[answers.length - 1].number);
    if (!found) return;
    field.value = "";
    open(found);
  });
  return { node, field };
}
