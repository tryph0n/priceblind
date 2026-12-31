/* The bar that stays at the top of the page to grade: the number of the answer on a shelf label, how many are left, and
 * a rail with a tick for each answer. A touch on it opens the list of the numbers. */

import { isGraded, listWay } from "../calc/way.js";
import { el } from "../parts/dom.js";
import { NOTICES, NUMBERS, writeTotal, writeWay } from "./grade-words.js";

/** @typedef {import("../data/to-grade.js").Answer} Answer */

/**
 * @param {Answer[]} answers
 * @param {number | null} number the one on the screen, or null at the end
 * @param {import("../state/notebook.js").Notebook} notebook
 * @param {import("../calc/way.js").Way} way the one of the arrows
 * @param {() => void} openNumbers
 */
export function drawPlace(answers, number, { grades, isRefused }, way, openNumbers) {
  const ticks = answers.map((answer) => {
    const name = answer.number === number ? "is-here" : isGraded(answer, grades) ? "is-done" : "";
    return el("i", { class: name });
  });
  const [left, marked] = [listWay(answers, grades, "left").length, listWay(answers, grades, "marked").length];
  // The sentence about it is above the answer, out of view for a person who reads the end of a long one.
  const unkept = isRefused() ? [", ", el("b", {}, NOTICES.unkept)] : [];
  const where = el(
    "button",
    { type: "button", class: "where", id: "where", "aria-haspopup": "dialog" },
    el("b", { class: "number" }, String(number ?? answers.length)),
    " ",
    el("span", {}, writeTotal(answers.length), " ", el("small", {}, writeWay(way, left, marked), ...unkept)),
    el("span", { class: "unseen" }, `. ${NUMBERS.see}`),
  );
  where.addEventListener("click", openNumbers);
  return [where, el("div", { class: "rail", "aria-hidden": "true" }, ...ticks)];
}
