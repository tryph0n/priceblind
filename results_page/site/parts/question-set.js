/* The sentences on the questions that a figure counts, and the words of the link to the other set. */

import { say } from "./words.js";

/** @typedef {Parameters<typeof say>[0]} Words */

/**
 * The questions of each line: a model, a shop or a kind. `total` of them have a figure, among those `asked`.
 * @typedef {{ name: string, total: number, asked: number }[]} Totals
 */
/**
 * Which questions they are: all of them, those that the rounds asked in the same words, or some of each sort, when the
 * source did not grade every shop. `rounds`: the numbers of the chosen ones. None: every round.
 * @typedef {{ kind: "all" | "same_words" | "some", rounds: string[] }} QuestionSet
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
 * "On the 92 questions that every round asked in the same words", or "On all 97 questions". "On 90 of the 92 ..." when
 * some have no figure. When the lines do not have the same numbers, those of each.
 * @param {Words} words
 * @param {Totals} totals
 * @param {QuestionSet} set
 */
export function describeQuestions(words, totals, { kind, rounds }) {
  const values = { rounds: nameRounds(words, rounds) };
  const word = `basis.${kind}`;
  if (!areEqual(totals)) return say(words, `${word}_each`, { ...values, each: countEach(words, totals) });
  const [{ total, asked }] = totals;
  const questions = nameQuestions(words, asked);
  if (total < asked) return say(words, `${word}_of`, { ...values, total, questions });
  return say(words, kind === "all" && asked === 1 ? "basis.some" : word, { ...values, questions }); // no "all 1 question"
}

/**
 * "use all 97", or "use the 92 asked in every round".
 * @param {Words} words
 * @param {Totals} totals the questions of each line in the other set
 * @param {{ isAll: boolean, rounds: string[] }} other is the other set the one of all the questions?
 */
export function nameOtherSet(words, totals, { isAll, rounds }) {
  const values = { rounds: nameRounds(words, rounds) };
  const word = isAll ? "basis.use_all" : "basis.use_same_words";
  const [{ asked }] = totals;
  const isSame = totals.every((one) => one.asked === asked);
  return isSame ? say(words, word, { ...values, asked }) : say(words, `${word}_each`, values);
}

/**
 * What the questions without a figure lack: "The other 3 have no grade for this yet." null: there is none.
 * @param {Words} words
 * @param {(Totals[number] & { left: number, isElsewhere: boolean })[]} lines
 * @param {{ isList: boolean, isGraded: boolean }} view a list counts these questions too, and a chart does not
 */
export function describeRest(words, lines, { isList, isGraded }) {
  const left = lines.reduce((sum, one) => sum + one.left, 0);
  if (left === 0) return null;
  const isElsewhere = lines.some((one) => one.isElsewhere);
  const lack = isList ? "no_grade_in_list" : isGraded ? "no_grade" : "no_figure";
  const what = isGraded && isElsewhere ? `${lack}_there` : lack;
  return say(words, "basis.rest", { who: nameRest(words, lines, left, isList), what: say(words, `basis.${what}`) });
}

/**
 * @param {Words} words
 * @param {(Totals[number] & { left: number })[]} lines
 * @param {number} sum of what is left of the lines
 * @param {boolean} isList
 */
function nameRest(words, lines, sum, isList) {
  if (isList) return sum === 1 ? say(words, "basis.one_of_them") : say(words, "basis.some_of_them", { left: sum });
  const [{ left }] = lines;
  if (sum === 1 || (left === 1 && areEqual(lines))) return say(words, "basis.other_one");
  return areEqual(lines) ? say(words, "basis.other_some", { left }) : say(words, "basis.others");
}

/**
 * The words of the chosen rounds, the same in the sentence and in the link.
 * @param {Words} words
 * @param {string[]} rounds
 */
function nameRounds(words, rounds) {
  return rounds.length > 0
    ? say(words, "basis.some_rounds", { rounds: join(rounds) })
    : say(words, "basis.every_round");
}

/**
 * "25 for D and 20 for each of the others": the numbers that most lines have come once, at the end.
 * @param {Words} words
 * @param {Totals} totals
 */
function countEach(words, totals) {
  const groups = totals.map((one) => totals.filter((other) => areEqual([one, other])));
  const most = groups.reduce((best, group) => (group.length > best.length ? group : best));
  const others = most.length > 1 ? most : [];
  const alone = totals.filter((one) => !others.includes(one));
  const name = (/** @type {string} */ word, /** @type {Totals[number]} */ one) =>
    say(words, isWhole(one) ? `basis.${word}` : `basis.${word}_of`, one);
  return join([...alone.map((one) => name("each", one)), ...others.slice(0, 1).map((one) => name("each_other", one))]);
}

/** @param {Totals} totals */
function areEqual([first, ...others]) {
  return others.every(({ total, asked }) => total === first.total && asked === first.asked);
}

/** @param {Totals[number]} one */
function isWhole({ total, asked }) {
  return total === asked;
}

/** @param {string[]} names */
function join(names) {
  return new Intl.ListFormat("en-GB").format(names);
}
