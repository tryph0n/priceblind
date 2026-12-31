/* The bar that stays at the top of the page to grade: the number of the answer on a shelf label, how many are left, and
 * a rail with a tick for each answer. */

import { isGraded, listLeft } from "../calc/way.js";
import { el } from "../parts/dom.js";
import { NOTICES, writeLeft, writeTotal } from "./grade-words.js";

/** @typedef {import("../data/to-grade.js").Answer} Answer */

/**
 * @param {Answer[]} answers
 * @param {number | null} number the one on the screen, or null at the end
 * @param {import("../state/notebook.js").Notebook} notebook
 */
export function drawPlace(answers, number, { grades, isRefused }) {
  const ticks = answers.map((answer) => {
    const name = answer.number === number ? "is-here" : isGraded(answer, grades) ? "is-done" : "";
    return el("i", { class: name });
  });
  const left = writeLeft(listLeft(answers, grades).length);
  // The sentence about it is above the answer, out of view for a person who reads the end of a long one.
  const unkept = isRefused() ? [", ", el("b", {}, NOTICES.unkept)] : [];
  return [
    el(
      "p",
      { class: "where" },
      el("b", { class: "number" }, String(number ?? answers.length)),
      " ",
      el("span", {}, writeTotal(answers.length), " ", el("small", {}, left, ...unkept)),
    ),
    el("div", { class: "rail", "aria-hidden": "true" }, ...ticks),
  ];
}
