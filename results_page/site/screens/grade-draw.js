/* The parts of an answer on the page to grade: what is drawn once, when it opens, and what each gesture draws again. */

import { NOTHING } from "../calc/grade.js";
import { findNextToGrade, listWay, settleWay } from "../calc/way.js";
import { el } from "../parts/dom.js";
import { drawGrades, drawPass, drawTurns } from "./grade-form.js";
import { FORM } from "./grade-form-words.js";
import { makeAsk } from "./grade-help.js";
import { HELP_NAMES } from "./grade-help-words.js";
import { drawKinds } from "./grade-kinds.js";
import { WIDE } from "./grade-layout.js";
import { drawNotices } from "./grade-notices.js";
import { drawLink } from "./grade-numbers.js";
import { drawPeek } from "./grade-peek.js";
import { drawPlace } from "./grade-place.js";
import { drawAsked, drawEnd, drawExpected, drawScreen } from "./grade-read.js";
import { drawRemarks, followRemarks } from "./grade-remarks.js";
import { drawWritten } from "./grade-written.js";

/** @typedef {import("../data/to-grade.js").Answer} Answer */
/** @typedef {import("./grade-form.js").Gestures} Gestures */

/**
 * `answer`: the one on the screen, or null at the end. `done`: the one that the person just graded. `isOut`: the address
 * named an answer that is not in the set. `isNew`: nothing was graded when this answer opened.
 * @typedef {object} Page
 * @property {Answer[]} answers
 * @property {import("../state/notebook.js").Notebook} notebook
 * @property {Answer | null} answer
 * @property {Answer | null} done
 * @property {boolean} isOut
 * @property {boolean} isNew
 * @property {boolean} isCorrection its grade was whole when it opened
 * @property {import("./grade-layout.js").Parts} parts
 * @property {ReturnType<typeof import("./grade-numbers.js").makeNumbers>} numbers the list of them
 * @property {import("./grade-send.js").Send} send the way out of the grades
 * @property {HTMLElement} sendPlace where it is while an answer is open: at the end it is in the page itself
 * @property {ReturnType<typeof import("./grade-former.js").makeFormer>} former the grades of the sets before this one
 * @property {ReturnType<typeof import("./grade-help.js").makeHelp>} help the rule of grading
 * @property {HTMLDialogElement} sheet where the list is while the window has no room for it
 * @property {import("../calc/way.js").Way} way what the person chose for the arrows. It ends with the visit: in a week, they
 *   would not know why some answers are passed over.
 * @property {HTMLElement} main
 * @property {HTMLElement} heard
 */

/**
 * Draw a new answer.
 * @param {Page} page
 * @param {Gestures} gestures
 */
export function drawAnswer(page, gestures) {
  const { answer, answers, parts } = page;
  const key = answer ? [drawExpected(answer)] : [];
  parts.key.replaceChildren(...key);
  parts.peek.replaceChildren(...(answer ? [drawPeek(answer.key, parts.key)] : []));
  const { send, sendPlace } = page;
  if (answer) sendPlace.append(send.node);
  parts.former.replaceChildren(...page.former.draw());
  parts.asked.replaceChildren(
    answer ? drawAsked(answer) : drawEnd(answers.length, send.node, drawMarked(page, gestures)),
  );
  parts.remarks.replaceChildren(...(answer ? [drawRemarks(readGrade(page), gestures)] : []));
  drawChange(page, gestures);
}

/**
 * Draw what a gesture changes. The control that has the focus is made again: the new one gets it, by its id.
 * @param {Page} page
 * @param {Gestures} gestures
 */
export function drawChange(page, gestures) {
  const { answer, answers, notebook, parts } = page;
  const held = document.activeElement?.id;
  const number = answer?.number ?? null;
  const way = settleWay(answers, notebook.grades, page.way);
  parts.where.replaceChildren(
    ...drawPlace(answers, number, notebook, way, () => page.sheet.showModal()),
    makeAsk("how", HELP_NAMES.title, "grades", gestures.explain),
  );
  page.numbers.follow(number, notebook, way);
  page.send.follow(number);
  parts.notices.replaceChildren(...drawNotices(notebook, page, gestures));
  const grade = readGrade(page);
  parts.screen.replaceChildren(...(answer ? [drawScreen(answer, grade, gestures)] : []));
  parts.written.replaceChildren(...(answer ? drawWritten(answer, grade, gestures) : []));
  parts.kinds.replaceChildren(...(answer ? drawKinds(answer, grade, gestures) : []));
  if (answer) followRemarks(grade);
  drawForm(page, gestures);
  if (held) document.getElementById(held)?.focus({ preventScroll: true });
}

/**
 * @param {Page} page
 * @param {Gestures} gestures
 */
function drawMarked(page, gestures) {
  const { answers, notebook } = page;
  return listWay(answers, notebook.grades, "marked").map((one) => drawLink(one, notebook.grades, gestures.open));
}

/**
 * @param {Page} page
 * @param {Gestures} gestures
 */
export function drawForm(page, gestures) {
  const { answer, answers, notebook, parts } = page;
  const grade = readGrade(page);
  const way = settleWay(answers, notebook.grades, page.way);
  const turns = listWay(answers, notebook.grades, way);
  const [before, after] = drawTurns(turns, way, answer?.number ?? Infinity, gestures);
  if (!answer) {
    parts.pass.replaceChildren();
    parts.form.replaceChildren(el("div", { class: "keys" }, before, after));
    return;
  }
  const isLastOne =
    findNextToGrade(answers, { ...notebook.grades, [answer.number]: NOTHING }, answer.number) === answer;
  parts.pass.replaceChildren(...drawPass(answer, grade, isLastOne, gestures));
  const six = drawGrades(grade, gestures);
  parts.form.replaceChildren(
    ...(WIDE.matches
      ? [drawTitle(gestures), el("div", { class: "keys" }, six, before, after)]
      : [el("div", { class: "keys" }, before, six, after)]),
  );
}

/** @param {Gestures} gestures */
function drawTitle({ explain }) {
  const ask = makeAsk("how-beside", HELP_NAMES.title, "grades", explain);
  return el("div", { class: "form-title" }, el("h2", {}, FORM.title), ask);
}

/** @param {Page} page */
export function readGrade({ answer, notebook }) {
  return (answer && notebook.grades[answer.number]) ?? NOTHING;
}
