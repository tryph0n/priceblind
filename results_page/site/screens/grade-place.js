/* The bar that stays at the top of the page to grade: the number of the answer on a shelf label, how many are left, and
 * a rail with a tick for each answer. */

import { isGraded, listLeft } from "../calc/way.js";
import { el } from "../parts/dom.js";
import { writeLeft, writeTotal } from "./grade-words.js";

/** @typedef {import("../data/to-grade.js").Answer} Answer */

/**
 * @param {Answer[]} answers
 * @param {number} number the one on the screen
 * @param {import("../calc/way.js").Grades} grades
 */
export function drawPlace(answers, number, grades) {
  const ticks = answers.map((answer) => {
    const name = answer.number === number ? "is-here" : isGraded(answer, grades) ? "is-done" : "";
    return el("i", { class: name });
  });
  return [
    el(
      "p",
      { class: "where" },
      el("b", { class: "number" }, String(number)),
      " ",
      el("span", {}, writeTotal(answers.length), " ", el("small", {}, writeLeft(listLeft(answers, grades).length))),
    ),
    el("div", { class: "rail", "aria-hidden": "true" }, ...ticks),
  ];
}
