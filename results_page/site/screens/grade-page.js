/* The page to grade: one answer at a time, and the way from one to the next. */

import { findNeighbour, findNextToGrade } from "../calc/way.js";
import { el, focusTitle } from "../parts/dom.js";
import { hasAddress, putAddress, readAnswer } from "../state/grade-address.js";
import { drawPeek } from "./grade-peek.js";
import { drawPlace } from "./grade-place.js";
import { drawAsked, drawExpected, drawScreen } from "./grade-read.js";
import { READ, writeTitle } from "./grade-words.js";

/** @typedef {import("../data/to-grade.js").Answer} Answer */

/** From this width the grades are beside the answer, and the expected answer is with them: `48rem` of grade-read.css. */
const WIDE = matchMedia("(min-width: 48rem)");

/**
 * @param {import("../data/to-grade.js").ToGrade} data
 * @param {HTMLElement} main
 */
export function openPage({ answers }, main) {
  const grades = {};
  const [place, view] = [el("div", { class: "place" }), el("div", { class: "open-answer" })];
  let answer = answers[0];
  let notice = "";

  const draw = () => {
    document.title = writeTitle(answer.number, answers.length);
    const [key, isWide] = [drawExpected(answer), WIDE.matches];
    place.replaceChildren(...drawPlace(answers, answer.number, grades), drawPeek(answer.key, key));
    const notices = notice === "" ? [] : [el("p", { class: "notice" }, notice)];
    view.replaceChildren(
      el("div", { class: "read" }, ...notices, drawAsked(answer), ...(isWide ? [] : [key]), drawScreen(answer)),
      el("div", { class: "judge" }, ...(isWide ? [key] : []), drawTurns(answers, answer.number, move)),
    );
  };
  const move = (/** @type {Answer} */ next) => {
    [answer, notice] = [next, ""];
    putAddress(answer.number);
    show();
  };
  const show = () => {
    draw();
    // The next answer begins where this one did, under the bar, and a header that is out of the window stays out.
    scrollTo(0, Math.min(scrollY, main.offsetTop));
    focusTitle(view);
  };
  const follow = () => {
    const asked = readAnswer(answers);
    notice = !asked && hasAddress() ? READ.out : "";
    answer = asked ?? findNextToGrade(answers, grades, 0) ?? answers[0];
    putAddress(answer.number, { isStep: false });
  };

  history.scrollRestoration = "manual";
  follow();
  main.replaceChildren(place, view);
  draw();
  WIDE.addEventListener("change", draw);
  addEventListener("hashchange", () => {
    follow();
    show();
  });
}

/**
 * The answers before and after, whatever is graded. The button at an end stays, so that the other never moves.
 * @param {Answer[]} answers
 * @param {number} number
 * @param {(next: Answer) => void} move
 */
function drawTurns(answers, number, move) {
  const drawTurn = (/** @type {1 | -1} */ way) => {
    const next = findNeighbour(answers, number, way);
    const [look, name] = way === 1 ? ["turn is-next", READ.after] : ["turn", READ.before];
    const button = el("button", { type: "button", class: look, "aria-label": name });
    if (next) button.addEventListener("click", () => move(next));
    else button.setAttribute("aria-disabled", "true");
    return button;
  };
  return el("div", { class: "keys" }, drawTurn(-1), drawTurn(1));
}
