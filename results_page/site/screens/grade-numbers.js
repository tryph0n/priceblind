/* The list of the numbers: which answers are graded, begun or left, and the way to any of them. It never says a grade: the
 * grades given before would weigh on the next one.
 */

import { findState, listLeft, listWay, WAYS } from "../calc/way.js";
import { el } from "../parts/dom.js";
import { makeGroup, makeRow } from "../parts/options.js";
import { NOTICES, NUMBERS, STATES, WAY_WORDS, writeAll, writeLeft, writeRange } from "./grade-words.js";

/** @typedef {import("../data/to-grade.js").Answer} Answer */
/** @typedef {(answer: Answer) => void} Open */
/** @typedef {import("../calc/way.js").Way} Way */

/**
 * The list is drawn again after each gesture. The field stays, because the person can be typing in it.
 * @param {Answer[]} answers
 * @param {Open} open
 * @param {(way: Way) => void} choose the way of the arrows
 */
export function makeNumbers(answers, open, choose) {
  const left = el("p", { class: "quiet" });
  const grid = el("ol", { class: "hundred" });
  const { node: form, field } = makeGoTo(answers, open);
  const ways = makeWays(choose);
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
      ways.node,
    ),
    field,
    /**
     * @param {number | null} number the answer on the screen, or null at the end
     * @param {import("../state/notebook.js").Notebook} notebook
     * @param {Way} way the one of the arrows
     */
    follow(number, { grades, isRefused }, way) {
      left.replaceChildren(writeLeft(listLeft(answers, grades).length));
      if (isRefused()) left.append(", ", el("b", {}, NOTICES.unkept));
      grid.replaceChildren(...answers.map((answer) => drawNumber(answer, answer.number === number, grades, open)));
      ways.follow(way, (one) => listWay(answers, grades, one).length);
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
  const node = drawLink(answer, grades, open);
  const button = /** @type {HTMLElement} */ (node.firstChild);
  button.id = `go-${answer.number}`;
  button.setAttribute("aria-current", String(isHere));
  return node;
}

/**
 * The button that opens an answer, in a list.
 * @param {Answer} answer
 * @param {import("../calc/way.js").Grades} grades
 * @param {Open} open
 */
export function drawLink(answer, grades, open) {
  const { number } = answer;
  const state = findState(answer, grades);
  const attributes = { type: "button", class: `is-${state}`, "aria-label": `${number}, ${STATES[state]}` };
  const button = el("button", attributes, String(number));
  button.addEventListener("click", () => open(answer));
  return el("li", {}, button);
}

/** @param {(way: Way) => void} choose */
function makeWays(choose) {
  const rows = WAYS.map((way) => {
    const row = makeRow("radio", "way", WAY_WORDS[way].name);
    row.input.addEventListener("change", () => choose(way));
    if (way === "all") row.node.classList.add("is-usual");
    return { way, ...row };
  });
  return {
    node: makeGroup(WAY_WORDS.title, ...rows.map(({ node }) => node)).node,
    /**
     * @param {Way} chosen
     * @param {(way: Way) => number} count
     */
    follow(chosen, count) {
      for (const { way, input, note } of rows) {
        const found = count(way);
        note.textContent = String(found);
        input.disabled = found === 0; // the arrows would lead nowhere
        input.checked = way === chosen;
      }
    },
  };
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
