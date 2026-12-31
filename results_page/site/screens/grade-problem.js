/* What is on the page to grade beside the answers: the band of invented ones, and the sentence when there is none. */

import { el } from "../parts/dom.js";
import { PROBLEMS, READ } from "./grade-words.js";

/** @param {import("../data/to-grade.js").ToGrade} data */
export function drawBand({ is_invented }) {
  return is_invented ? [el("p", {}, el("b", {}, READ.invented), ". ", READ.invented_why)] : [];
}

/**
 * Nothing to grade, or answers that did not come: the button loads the page again, with its present version.
 * @param {import("../data/to-grade.js").Problem} problem
 */
export function drawProblem(problem) {
  const { title, text, again } = PROBLEMS[problem];
  const button = el("button", { type: "button" }, again);
  button.addEventListener("click", () => location.reload());
  return [el("div", { role: "alert" }, el("h1", {}, title), el("p", {}, text), el("p", {}, button))];
}
