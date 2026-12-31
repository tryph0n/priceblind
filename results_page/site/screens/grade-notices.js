/* What the page tells the person above an answer: what the browser does not save, and what they just graded. */

import { describeMistake } from "../calc/grade.js";
import { el } from "../parts/dom.js";
import { writeDone } from "./grade-form-words.js";
import { NOTICES, writeCorrect, writeDamaged } from "./grade-words.js";

/** @typedef {import("../data/to-grade.js").Answer} Answer */

/**
 * @param {import("../state/notebook.js").Notebook} notebook
 * @param {{ done: Answer | null, isOut: boolean, isNew: boolean }} now `done`: the answer that the person just graded
 * @param {(answer: Answer) => void} open
 */
export function drawNotices(notebook, { done, isOut, isNew }, open) {
  const [isRefused, damaged] = [notebook.isRefused(), notebook.listDamaged()];
  return [
    ...(isRefused ? [drawRefused()] : []),
    ...(damaged.length > 0 ? [el("p", { class: "notice is-problem" }, writeDamaged(damaged))] : []),
    ...(isOut ? [el("p", { class: "notice" }, NOTICES.out)] : []),
    ...(isNew ? [el("p", { class: "notice" }, NOTICES.start, isRefused ? "" : ` ${NOTICES.kept}`)] : []),
    ...(done ? [drawDone(done, notebook.grades[done.number], open)] : []),
  ];
}

/** Inside the page of another site, many browsers save nothing: the page alone can. */
function drawRefused() {
  const link = { href: location.href, target: "_blank", rel: "noopener" };
  const isFramed = window.self !== window.top;
  return el(
    "p",
    { class: "notice is-problem" },
    NOTICES.refused,
    ...(isFramed ? [" ", el("a", link, NOTICES.alone)] : []),
  );
}

/**
 * @param {Answer} answer
 * @param {import("../calc/grade.js").Grade} grade a whole one
 */
export function tellDone(answer, grade) {
  return writeDone(answer.number, grade.answered, describeMistake(grade).isOn === true);
}

/**
 * @param {Answer} answer
 * @param {import("../calc/grade.js").Grade} grade
 * @param {(answer: Answer) => void} open
 */
function drawDone(answer, grade, open) {
  const button = el("button", { type: "button", class: "link", id: "correct" }, writeCorrect(answer.number));
  button.addEventListener("click", () => open(answer));
  return el("p", { class: "notice" }, tellDone(answer, grade), " ", button);
}
