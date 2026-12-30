/* The sentence on the questions that a figure counts, and the words of the link to the other set. */

import { say } from "./words.js";

/** @typedef {Parameters<typeof say>[0]} Words */

/**
 * How many questions each line has: a model, a shop or a kind.
 * @typedef {{ name: string, total: number }[]} Totals
 */

/**
 * "On the 92 questions that every round asked in the same words", or "On all 97 questions". When the lines do not have
 * the same number, the number of each.
 * @param {Words} words
 * @param {Totals} totals
 * @param {{ isAll: boolean, rounds: string[] }} set `rounds`: the numbers of the chosen ones. None: every round
 */
export function describeQuestions(words, totals, { isAll, rounds }) {
  const asked =
    rounds.length > 0 ? say(words, "basis.some_rounds", { rounds: join(rounds) }) : say(words, "basis.every_round");
  const word = isAll ? "basis.all" : "basis.same_words";
  const total = findTotal(totals);
  if (total !== null) return say(words, word, { total, rounds: asked });
  const each = join(totals.map((one) => say(words, "basis.each", one)));
  return say(words, `${word}_each`, { each, rounds: asked });
}

/**
 * "use all 97", or "use the 92 asked in every round".
 * @param {Words} words
 * @param {Totals} totals the questions of each line in the other set
 * @param {boolean} isAll is the other set the one of all the questions?
 */
export function nameOtherSet(words, totals, isAll) {
  const word = isAll ? "basis.use_all" : "basis.use_same_words";
  const total = findTotal(totals);
  return total === null ? say(words, `${word}_each`) : say(words, word, { total });
}

/**
 * The number of questions that all the lines have, or null.
 * @param {Totals} totals
 */
function findTotal(totals) {
  return new Set(totals.map(({ total }) => total)).size === 1 ? totals[0].total : null;
}

/** @param {string[]} names */
function join(names) {
  return new Intl.ListFormat("en-GB").format(names);
}
