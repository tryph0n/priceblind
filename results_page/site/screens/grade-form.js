/* The buttons of a grade: is the expected answer on the screen, is something wrong there, and the way to the next
 * answer. On a phone they stay at the bottom, under the thumb, and never move.
 */

import { describeMistake, findMissing, saysMore } from "../calc/grade.js";
import { findNeighbour } from "../calc/way.js";
import { el } from "../parts/dom.js";
import { drawResultMark } from "../parts/marks.js";
import { FORM, GRADES, MISSING } from "./grade-form-words.js";
import { WAY_WORDS } from "./grade-words.js";

/** @typedef {import("../data/to-grade.js").Answer} Answer */
/** @typedef {import("../calc/grade.js").Grade} Grade */
/** @typedef {import("../calc/grade.js").Missing} Missing */

/**
 * What a gesture does. `change`: the person said something, `isLast` when it can be the last gesture of a grade: the
 * next answer then opens if nothing is missing, unless the page opened this answer already graded: a correction stays
 * on its own. `pass`: go on to the next answer to grade. `open`: go to this one.
 * `help`: go to the place of what is missing. `explain`: show this part of the rule of grading. `copy`: copy the grades,
 * and show what came of it. `note`: the person left a doubt or a remark, which is no part of the grade.
 * @typedef {object} Gestures
 * @property {(grade: Grade, isLast?: boolean) => void} change
 * @property {() => void} pass
 * @property {(answer: Answer) => void} open
 * @property {(missing: Missing) => void} help
 * @property {(part: import("./grade-help-words.js").Part) => void} explain
 * @property {() => void} copy
 * @property {(said: Partial<Pick<Grade, "hasDoubt" | "remark" | "question">>) => void} note
 */

/**
 * A button that is on or off. Its id gives the focus back after a drawing.
 * @param {string} id
 * @param {boolean} isOn
 * @param {() => void} press
 * @param {...(string | Node)} name
 */
export function makeButton(id, isOn, press, ...name) {
  const button = el("button", { type: "button", class: "cell-button", id, "aria-pressed": String(isOn) }, ...name);
  button.addEventListener("click", press);
  return button;
}

/**
 * @param {string} question what a screen reader says of these buttons, or a text of the page
 * @param {string} look
 * @param {...Node} buttons
 */
export function makeButtons(question, look, ...buttons) {
  return el("div", { class: look, role: "group", "aria-label": question }, ...buttons);
}

/**
 * The key of a button is its first letter.
 * @param {string} name
 */
function showKey(name) {
  return [el("span", { class: "key-letter" }, name[0]), name.slice(1)];
}

/**
 * @param {Grade} grade
 * @param {Gestures} gestures
 */
export function drawGrades(grade, { change }) {
  const { isOn } = describeMistake(grade);
  const answered = GRADES.map(({ value, mark, name }) => {
    // The grade is the last gesture only for a person who began with "no mistake".
    const press = () => change({ ...grade, answered: value }, grade.hasMistake === false);
    return makeButton(`answered-${value}`, grade.answered === value, press, drawResultMark(mark), ...showKey(name));
  });
  const none = () => change({ ...grade, hasMistake: false }, true);
  const some = () => change({ ...grade, hasMistake: true });
  return el(
    "div",
    { class: "six" },
    makeButtons(FORM.is_answered, "three", ...answered),
    makeButtons(
      FORM.is_wrong,
      "two",
      makeButton("mistake-no", isOn === false, none, ...showKey(FORM.no_mistake)),
      makeButton("mistake-yes", isOn === true, some, ...showKey(FORM.a_mistake)),
    ),
  );
}

/**
 * The button that goes on. While something is missing it says what, and leads there. It comes after the two gestures
 * that each answer needs, or as soon as the person says more than them: a grade that has only begun is not told what it
 * lacks.
 * @param {Answer} answer
 * @param {Grade} grade
 * @param {boolean} isLastOne no other answer is left to grade
 * @param {Gestures} gestures
 */
export function drawPass(answer, grade, isLastOne, { pass, help }) {
  const isBegun = grade.answered === null || describeMistake(grade).isOn === null;
  if (isBegun && !saysMore(grade)) return [];
  const missing = findMissing(answer, grade);
  const name = missing ? MISSING[missing] : isLastOne ? FORM.end : FORM.pass;
  const button = el("button", { type: "button", class: missing ? "pass is-waiting" : "pass", id: "pass" }, name);
  button.addEventListener("click", () => (missing ? help(missing) : pass()));
  return [button];
}

/**
 * The answers before and after on the way of the arrows. The button at an end stays, so that the other never moves.
 * @param {Answer[]} answers those of this way
 * @param {import("../calc/way.js").Way} chosen
 * @param {number} number
 * @param {Gestures} gestures
 */
export function drawTurns(answers, chosen, number, { open }) {
  return /** @type {const} */ ([-1, 1]).map((way) => {
    const next = findNeighbour(answers, number, way);
    const [id, look, name] =
      way === 1
        ? ["after", "turn is-next", WAY_WORDS[chosen].after]
        : ["before", "turn is-back", WAY_WORDS[chosen].before];
    const button = el("button", { type: "button", class: look, id, "aria-label": name });
    if (next) button.addEventListener("click", () => open(next));
    else button.setAttribute("aria-disabled", "true");
    return button;
  });
}
