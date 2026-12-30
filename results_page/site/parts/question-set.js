/* The sentences on the questions that a figure counts, and the words of the link to the other set. */

import { say } from "./words.js";

/** @typedef {Parameters<typeof say>[0]} Words */

/**
 * The questions of each line: a model, a shop or a kind. `total` of them have a figure, among those `asked`. `round`:
 * the number of the round that they are of, when the line has others.
 * @typedef {{ name: string, total: number, asked: number, round?: string }} Total
 */
/**
 * Which questions they are: all of them or some, those of one round, those of each round, or those that can be compared.
 * @typedef {"all" | "some" | "one_round" | "each_round" | "compared" | "compared_list"} Kind
 */

/**
 * "1 question", or "24 questions".
 * @param {Words} words
 * @param {number} number
 */
export function nameQuestions(words, number) {
  return number === 1 ? say(words, "choices.one_question") : say(words, "choices.questions", { number });
}

/**
 * "On the 21 questions that can be compared between these rounds", or "On all 33 questions". For several lines, the
 * number of each: they can have other questions, also when the numbers are the same.
 * @param {Words} words
 * @param {Total[]} totals
 * @param {Kind} kind
 */
export function describeQuestions(words, totals, kind) {
  const [{ total, asked, round = "" }] = totals;
  if (totals.length > 1) return say(words, `basis.${kind}_each`, { round, each: countEach(words, totals) });
  const isPart = kind === "one_round" && total < asked;
  const word = kind === "all" && total === 1 ? "some" : kind; // no "all 1"
  return say(words, `basis.${isPart ? "part_of_round" : word}`, {
    round,
    total,
    questions: nameQuestions(words, total),
  });
}

/**
 * "use all 33", or "use only the 21 that can be compared". Without the number for several lines, and when it is the one
 * that the sentence has already.
 * @param {Words} words
 * @param {Total[]} totals the questions of each line in the other set, which has one line or more
 * @param {{ isAll: boolean, present: Total[] }} set is the other set the one of all the questions?
 */
export function nameOtherSet(words, totals, { isAll, present }) {
  const word = isAll ? "basis.use_all" : "basis.use_compared";
  const [{ total, asked }] = totals;
  const number = isAll ? asked : total;
  const isSaid = present.some((one) => one.total === number);
  const isTelling = totals.length === 1 && !isSaid && !(isAll && number === 1); // no "all 1"
  return isTelling ? say(words, word, { number }) : say(words, `${word}_any`);
}

/**
 * What the questions without a figure lack: "3 others have no grade for this yet." null: there is none.
 * @param {Words} words
 * @param {(Total & { isElsewhere: boolean })[]} lines
 * @param {{ isGraded: boolean }} measure does it need grades?
 */
export function describeRest(words, lines, { isGraded }) {
  const left = lines.reduce((sum, { asked, total }) => sum + asked - total, 0);
  if (left === 0) return null;
  const isElsewhere = lines.some((one) => one.isElsewhere);
  const what = say(words, `basis.${isGraded ? (isElsewhere ? "no_grade_there" : "no_grade") : "no_figure"}`);
  if (lines.length > 1) return say(words, "basis.others", { what });
  return left === 1 ? say(words, "basis.one_other", { what }) : say(words, "basis.some_others", { left, what });
}

/**
 * "33 for each line", or "25 for D and 20 for each other line": the number that most lines have comes once, at the end.
 * @param {Words} words
 * @param {Total[]} totals
 */
function countEach(words, totals) {
  const groups = totals.map(({ total }) => totals.filter((other) => other.total === total));
  const most = groups.reduce((best, group) => (group.length > best.length ? group : best));
  if (most.length === totals.length) return say(words, "basis.each_line", most[0]);
  const others = most.length > 1 ? most : [];
  const alone = totals.filter((one) => !others.includes(one));
  return join([
    ...alone.map((one) => say(words, "basis.each", one)),
    ...others.slice(0, 1).map((one) => say(words, "basis.each_other", one)),
  ]);
}

/** @param {string[]} names */
function join(names) {
  return new Intl.ListFormat("en-GB").format(names);
}
