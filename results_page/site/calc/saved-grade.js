/* The text of a grade in the storage of the browser. Anything can be found there: a text cut by a full disk, one of
 * another page of the same address. A value of a wrong type makes the whole text unreadable: it is never half read.
 */

import { KINDS, NOTHING } from "./grade.js";

/** @typedef {import("./grade.js").Grade} Grade */
/** @typedef {import("./grade.js").Graded} Graded */

/**
 * What the checks read of the answer goes with its grade: another set can take its number, or not have it at all, and the
 * columns of the grade still come from this text alone.
 * @param {Graded} answer
 * @param {Grade} grade
 */
export function writeGrade({ code, is_on_rules, written }, grade) {
  return JSON.stringify({ code, is_on_rules, written: written.map(({ fate }) => ({ fate })), ...grade });
}

/**
 * A field that an older page did not save has its value of `NOTHING`. One that this page does not know is left out.
 * @param {string} text
 * @returns {{ answer: Graded, grade: Grade } | null} null: this is no grade
 */
export function readGrade(text) {
  let saved;
  try {
    saved = JSON.parse(text) ?? {};
  } catch {
    return null;
  }
  const { code, is_on_rules, written } = saved;
  const isRead = isText(code) && isBoolean(is_on_rules) && areFates(written);
  const entries = Object.entries({ ...NOTHING, ...saved }).filter(([name]) => name in NOTHING);
  if (!isRead || !entries.every(([name, value]) => CHECKS[name]?.(value))) return null;
  return { answer: { code, is_on_rules, written }, grade: /** @type {any} */ (Object.fromEntries(entries)) };
}

/**
 * Is this text the grade of this answer? The code stands for the screen and the expected answer. It does not hold what the
 * AI had written, so each mark must be on the same sentence, with the same fate.
 * @param {import("../data/to-grade.js").Answer} answer
 * @param {NonNullable<ReturnType<typeof readGrade>>} saved
 */
export function isGradeOf({ code, written }, { answer, grade }) {
  const isSame = (/** @type {import("./grade.js").Rule} */ { place, sentence, isKept }) =>
    written[place]?.sentence === sentence && (written[place].fate === "kept") === isKept;
  return answer.code === code && grade.rules.every(isSame);
}

const isBoolean = (/** @type {unknown} */ value) => typeof value === "boolean";
const isText = (/** @type {unknown} */ value) => typeof value === "string";
const isBooleanOrNull = (/** @type {unknown} */ value) => value === null || isBoolean(value);
const isListOf = (/** @type {(item: any) => boolean} */ fits) => (/** @type {unknown} */ value) =>
  Array.isArray(value) && value.every(fits);
const areFates = isListOf((one) => isText(one?.fate));

/** @type {Record<string, (value: unknown) => boolean>} */
const CHECKS = {
  answered: (value) => value === null || value === 0 || value === 1 || value === 2,
  hasMistake: isBooleanOrNull,
  kinds: isListOf((kind) => KINDS.includes(kind)),
  isOtherAmount: isBoolean,
  proof: isListOf((one) => Number.isInteger(one?.place) && isText(one.text)),
  rules: isListOf(
    (one) => Number.isInteger(one?.place) && isBoolean(one.isTrue) && isBoolean(one.isKept) && isText(one.sentence),
  ),
  hasNoRule: isBoolean,
  isLost: isBooleanOrNull,
  isProgram: isBoolean,
  isLaw: isBoolean,
  hasDoubt: isBoolean,
  remark: isText,
  question: isText,
};
