/* For an answer on a rule of the shop: what the AI had written, and what the program did with each sentence. */

import { asksForLaw, asksForLost, markRule, toggleNoRule } from "../calc/grade.js";
import { el } from "../parts/dom.js";
import { makeButton, makeButtons } from "./grade-form.js";
import { FATES, FORM, KIND_WORDS, writeIsLost, writeMessage } from "./grade-form-words.js";
import { makeAsk } from "./grade-help.js";
import { HELP_NAMES } from "./grade-help-words.js";
import { makeChoice } from "./grade-kinds.js";

/** @typedef {import("../data/to-grade.js").Answer} Answer */
/** @typedef {import("../calc/grade.js").Grade} Grade */
/** @typedef {import("./grade-form.js").Gestures} Gestures */

/**
 * @param {Answer} answer
 * @param {Grade} grade
 * @param {Gestures} gestures
 */
export function drawWritten(answer, grade, gestures) {
  if (answer.written.length === 0) return [];
  const noRule = makeButton("no-rule", grade.hasNoRule, () => gestures.change(toggleNoRule(grade)), FORM.no_rule);
  return [
    el(
      "section",
      { class: "part written", id: "written", "aria-labelledby": "written-title" },
      el("h2", { id: "written-title" }, FORM.written),
      el(
        "p",
        { class: "quiet" },
        FORM.look_for_rules,
        " ",
        makeAsk("how-written", HELP_NAMES.written, "written", gestures.explain),
      ),
      el("ol", {}, ...answer.written.map((_, place) => drawSentence(answer, grade, place, gestures))),
      noRule,
      ...drawLaw(answer, grade, gestures),
    ),
    ...drawLost(answer, grade, gestures),
  ];
}

/**
 * @param {Answer} answer
 * @param {Grade} grade
 * @param {number} place
 * @param {Gestures} gestures
 */
function drawSentence(answer, grade, place, { change }) {
  const { message, sentence, fate } = answer.written[place];
  const mark = grade.rules.find((rule) => rule.place === place);
  const makeMark = (/** @type {boolean} */ isTrue) =>
    makeButton(
      `rule-${place}-${isTrue}`,
      mark?.isTrue === isTrue,
      () => change(markRule(grade, answer, place, isTrue)),
      isTrue ? FORM.true_rule : FORM.false_rule,
    );
  const isFirst = message !== answer.written[place - 1]?.message;
  const heads = isFirst && answer.messages.length > 1 ? [el("p", { class: "quiet" }, writeMessage(message))] : [];
  return el(
    "li",
    {},
    ...heads,
    el("p", { class: "sentence", lang: answer.language }, sentence),
    el("p", { class: `fate is-${fate === "kept" ? "kept" : "removed"}` }, FATES[fate]),
    makeButtons(sentence, "pair", makeMark(true), makeMark(false)),
  );
}

/**
 * @param {Answer} answer
 * @param {Grade} grade
 * @param {Gestures} gestures
 */
function drawLaw(answer, grade, { change }) {
  const isHere = asksForLaw(answer, grade) && grade.rules.some(({ isTrue }) => !isTrue);
  return isHere
    ? [makeChoice("is-law", KIND_WORDS.law, grade.isLaw, () => change({ ...grade, isLaw: !grade.isLaw }))]
    : [];
}

/**
 * @param {Answer} answer
 * @param {Grade} grade
 * @param {Gestures} gestures
 */
function drawLost(answer, grade, { change, explain }) {
  if (!asksForLost(answer, grade)) return [];
  const make = (/** @type {boolean} */ isLost) =>
    makeButton(
      `lost-${isLost}`,
      grade.isLost === isLost,
      () => change({ ...grade, isLost }),
      isLost ? FORM.lost : FORM.not_lost,
    );
  const question = writeIsLost(answer);
  return [
    el(
      "section",
      { class: "part under", id: "lost" },
      el("p", {}, question, " ", makeAsk("how-lost", HELP_NAMES.lost, "lost", explain)),
      makeButtons(question, "pair", make(false), make(true)),
    ),
  ];
}
