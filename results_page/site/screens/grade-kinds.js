/* What a person says of a mistake: its kinds, and what they touched on the screen as its proof. */

import { asksForLaw, asksForProgram, describeMistake, KINDS, toggleKind } from "../calc/grade.js";
import { el } from "../parts/dom.js";
import { makeRow } from "../parts/options.js";
import { FORM, KIND_WORDS } from "./grade-form-words.js";
import { makeAsk } from "./grade-help.js";
import { HELP_NAMES } from "./grade-help-words.js";

/** @typedef {import("../data/to-grade.js").Answer} Answer */
/** @typedef {import("../calc/grade.js").Grade} Grade */
/** @typedef {import("./grade-form.js").Gestures} Gestures */

/**
 * A choice to tick, with what it means under its name.
 * @param {string} id
 * @param {{ name: string, means: string }} words
 * @param {boolean} isOn
 * @param {(() => void) | null} toggle null: it follows from another choice
 * @param {number} [digit] its key
 */
export function makeChoice(id, { name, means }, isOn, toggle, digit) {
  const { node, input, note } = makeRow("checkbox", id, name, el("small", {}, means));
  Object.assign(input, { id, checked: isOn, disabled: toggle === null });
  if (toggle) input.addEventListener("change", toggle);
  if (digit) note.append(el("kbd", { "aria-hidden": "true" }, String(digit)));
  return node;
}

/**
 * @param {Answer} answer
 * @param {Grade} grade
 * @param {Gestures} gestures
 */
export function drawKinds(answer, grade, { change, explain }) {
  const { isOn, isRuleRead, kinds, proof } = describeMistake(grade);
  if (!isOn) return [];
  const rows = KINDS.map((kind, index) => {
    const isDeduced = kind === "rule" && isRuleRead;
    const words = isDeduced ? { ...KIND_WORDS.rule, means: FORM.rule_read } : KIND_WORDS[kind];
    return makeChoice(
      `kind-${kind}`,
      words,
      kinds.includes(kind),
      isDeduced ? null : () => change(toggleKind(grade, kind)),
      index + 1,
    );
  });
  const flip = (/** @type {"isOtherAmount" | "isProgram" | "isLaw"} */ name) => () =>
    change({ ...grade, [name]: !grade[name] });
  const program = [
    el("p", {}, FORM.where_from),
    makeChoice("is-program", KIND_WORDS.program, grade.isProgram, flip("isProgram")),
  ];
  const isLawHere = asksForLaw(answer, grade) && !grade.rules.some(({ isTrue }) => !isTrue);
  if (isLawHere) program.push(makeChoice("is-law", KIND_WORDS.law, grade.isLaw, flip("isLaw")));
  return [
    el(
      "section",
      { class: "part kinds", id: "kinds", "aria-labelledby": "kinds-title" },
      el("h2", { id: "kinds-title" }, FORM.which),
      el("p", { class: "quiet" }, FORM.several, " ", makeAsk("how-kinds", HELP_NAMES.mistakes, "mistakes", explain)),
      ...rows,
      ...(asksForProgram(answer, grade) ? [el("div", { class: "under", id: "program" }, ...program)] : []),
      el("p", { class: "but" }, FORM.but),
      makeChoice(
        "is-other-amount",
        KIND_WORDS.other_amount,
        grade.isOtherAmount,
        flip("isOtherAmount"),
        KINDS.length + 1,
      ),
    ),
    drawProof(proof),
  ];
}

/** @param {string[]} proof */
function drawProof(proof) {
  const told =
    proof.length === 0
      ? el("p", { class: "quiet" }, FORM.untouched)
      : el("ul", { class: "quotes" }, ...proof.map((text) => el("li", {}, text)));
  return el("section", { class: "part" }, el("h2", {}, FORM.touched), told);
}
