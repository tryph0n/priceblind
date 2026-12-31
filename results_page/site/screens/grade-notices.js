/* What the page tells the person above an answer: what the browser does not save, and what they just graded. */

import { describeMistake } from "../calc/grade.js";
import { el } from "../parts/dom.js";
import { writeDone } from "./grade-form-words.js";
import { SEND } from "./grade-send-words.js";
import { NOTICES, writeCorrect, writeDamaged } from "./grade-words.js";

/** @typedef {import("../data/to-grade.js").Answer} Answer */

/**
 * @param {import("../state/notebook.js").Notebook} notebook
 * @param {Pick<import("./grade-draw.js").Page, "answer" | "done" | "isOut" | "isNew">} now
 * @param {import("./grade-form.js").Gestures} gestures
 */
export function drawNotices(notebook, { answer, done, isOut, isNew }, { open, copy }) {
  const [isRefused, damaged] = [notebook.isRefused(), notebook.listDamaged()];
  const canCopy = answer !== null && !notebook.copies.write().isEmpty; // at the end, the way out is the next thing
  return [
    ...(isRefused ? [drawRefused(canCopy ? [drawCopy(copy)] : [])] : []),
    ...(damaged.length > 0 ? [el("p", { class: "notice is-problem" }, writeDamaged(damaged))] : []),
    ...(isOut ? [el("p", { class: "notice" }, NOTICES.out)] : []),
    ...(isNew ? [el("p", { class: "notice" }, NOTICES.start, isRefused ? "" : ` ${NOTICES.kept}`)] : []),
    ...(done ? [drawDone(done, notebook.grades[done.number], open)] : []),
  ];
}

/**
 * Inside the page of another site, many browsers save nothing: the page alone can.
 * @param {HTMLElement[]} ways what the person can do about it
 */
function drawRefused(ways) {
  const link = { href: location.href, target: "_blank", rel: "noopener" };
  const isFramed = window.self !== window.top;
  return el(
    "p",
    { class: "notice is-problem" },
    NOTICES.refused,
    ...ways.flatMap((way) => [" ", way]),
    ...(isFramed ? [" ", el("a", link, NOTICES.alone)] : []),
  );
}

/** @param {() => void} copy */
function drawCopy(copy) {
  const button = el("button", { type: "button", class: "link", id: "copy-now" }, SEND.copy_now);
  button.addEventListener("click", copy);
  return button;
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
