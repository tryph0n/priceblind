/* Two sides, question by question: each one is a model in a round. The same questions were asked to both, so only those
 * that moved say something, and the exact test of McNemar counts them.
 */

import { listHarms, listUnread, pickLines } from "./lines.js";
import { sortWorstFirst } from "./list.js";
import { pairQuestions } from "./pairs.js";
import { findDifference, listShops, orderSides, readSides } from "./sides.js";
import { checkFilters, findChosenSource, listChosen, MODEL, ROUND } from "./view.js";

/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./lines.js").QuestionLine} QuestionLine */
/** @typedef {import("./view.js").View} View */
/** @typedef {import("./sides.js").NotCounted} NotCounted */
/** @typedef {import("./sides.js").Side} Side */
/** @typedef {{ model: string | null, round: string | null }} ChosenSide */

/**
 * `first` is what the visitor reads, and `against` the other side.
 * @typedef {"first" | "against"} Name
 */

/** @typedef {"before" | "after"} Place */

/**
 * Why there is no comparison, and the side that it is about:
 * - `one_model`: this side has no model yet.
 * - `another_round`: this side has no round yet, or there is no other side.
 * - `same_side`: the two sides are the same model in the same round.
 * - `not_asked`: this side was not asked the questions that the filters keep.
 * @typedef {{ problem: "one_model" | "another_round" | "same_side" | "not_asked", side: Name }} Refused
 */

/**
 * What became of a question. `worse` and `better`: right on one side only, and `better` is always right on the side
 * `after`. `moved`: right on neither, but the result or the group of faults is not the same. `not_compared`: one side
 * has no grade from the compared source, or both have the same result, not right, and nobody named the faults of a side.
 * `same`: right on both sides, or the same result with the same known group of faults. `changed`: other words, or another
 * expected answer. `only_after` and `only_before`: asked on one side only. It is new, or no longer asked, only when the
 * two sides are the same model in two rounds.
 * @typedef {typeof GROUPS[number]} Group
 */

/**
 * One question. `has_fault_in_another_try`: a side is right, and another of its tries has a fault. `has_new_fault`: the
 * side `after` has an exact fault that the side `before` does not have. It is false when nobody named the faults of a try
 * of the side `before`, or when the question is not compared.
 * @typedef {{ group: Group, before: QuestionLine | null, after: QuestionLine | null, has_fault_in_another_try: boolean, has_new_fault: boolean }} Row
 */

/**
 * `p` is how often chance alone gives a split at least this unequal. `cannot tell` does not say that nothing changed:
 * few questions that moved can never be clear.
 * @typedef {{ p: number, result: "better" | "worse" | "cannot tell" }} SignTest
 */

/**
 * @typedef {object} Comparison
 * @property {null} problem
 * @property {Side & { source: string | null }} before the older round. In one round neither side is newer: `against`
 * @property {Side & { source: string | null }} after
 * @property {Place} first where the side that the visitor reads is
 * @property {boolean} is_one_round then no word of the page says that a side is newer
 * @property {string[]} shops those that the filters keep: the others are on neither side
 * @property {number | null} series how many series of each cell count for the faults, on both sides
 * @property {NotCounted | null} not_counted null: the questions are counted and tested
 * @property {Record<Group, number> | null} counts
 * @property {number | null} new_faults how many questions have a new fault, in all the groups
 * @property {SignTest | null} sign_test
 * @property {number} asked how many questions there are, before any filter on the answers
 * @property {Row[]} both the questions that both sides were asked in the same words, before any filter on the answers
 * @property {Row[]} rows those that the filters keep, by group in the order of `GROUPS`. In a group, those with a new
 *   fault come first, then the worst of the side `after`
 */

export const GROUPS = /** @type {const} */ ([
  "worse",
  "better",
  "moved",
  "same",
  "not_compared",
  "changed",
  "only_after",
  "only_before",
]);
/** The groups of the questions that one side alone was asked in these words. @type {Group[]} */
const ALONE = ["changed", "only_after", "only_before"];

/**
 * Compares two sides, or says why it cannot.
 *
 * The filters read the first side. A shop that they hide there is left out of both sides, else its questions would seem
 * new or no longer asked. A program, an options or a provider that they keep says nothing of the other side. The filters
 * on the answers choose the rows and change no count. Those on the model and the round give way to the two sides.
 * @param {Opened} opened
 * @param {{ first: ChosenSide, against: ChosenSide | null, filters: View["filters"] }} chosen
 * @returns {Refused | Comparison}
 */
export function compare(opened, { first, against, filters }) {
  const missing = findMissing("first", first) ?? findMissing("against", against);
  if (missing) return missing;
  const sides = /** @type {Record<Name, Side>} */ ({ first, against });
  const [models, rounds] = [
    [sides.first.model, sides.against.model],
    [sides.first.round, sides.against.round],
  ];
  checkFilters(opened.data, { ...filters, [MODEL]: models, [ROUND]: rounds });
  const isOneRound = rounds[0] === rounds[1];
  if (isOneRound && models[0] === models[1]) return { problem: "same_side", side: "against" };
  const shops = listShops(opened, sides.first, filters);
  if (shops.length === 0) return { problem: "not_asked", side: "first" };

  const { order, isFirstAfter } = orderSides(opened, sides.first, sides.against);
  /** @type {[Place, Place]} */
  const [place, otherPlace] = isFirstAfter ? ["after", "before"] : ["before", "after"];
  const { sources, series, lines } = readSides(opened, order, shops, filters);
  const pairs = keepPairs(opened, pairQuestions(opened.data.questions, lines[0], lines[1]), place, filters);
  if (!pairs.some((pair) => pair[place])) return { problem: "not_asked", side: "first" };
  if (!pairs.some((pair) => pair[otherPlace])) return { problem: "not_asked", side: "against" };

  const notCounted = findDifference(opened, sources, findChosenSource(filters));
  const rows = pairs.map((pair) => makeRow(opened, pair, sources, notCounted === null));
  const counts = countGroups(rows);
  return {
    problem: null,
    before: { ...order[0], source: sources[0] },
    after: { ...order[1], source: sources[1] },
    first: place,
    is_one_round: isOneRound,
    shops,
    series,
    not_counted: notCounted,
    counts: notCounted === null ? counts : null,
    new_faults: notCounted === null ? rows.filter((row) => row.has_new_fault).length : null,
    sign_test: notCounted === null ? weigh(counts.better, counts.worse, opened.data.limits.luck) : null,
    asked: rows.length,
    both: rows.filter(({ group }) => !ALONE.includes(group)),
    rows: sortRows(opened, pickRows(opened, rows, place, filters)),
  };
}

/**
 * How many rows a comparison has. None when it is refused.
 * @param {Opened} opened
 * @param {Parameters<typeof compare>[1]} chosen
 */
export function countRows(opened, chosen) {
  const found = compare(opened, chosen);
  return found.problem === null ? found.rows.length : 0;
}

/**
 * @param {Name} side
 * @param {ChosenSide | null} chosen
 * @returns {Refused | null}
 */
function findMissing(side, chosen) {
  if (chosen && chosen.model === null) return { problem: "one_model", side };
  return chosen === null || chosen.round === null ? { problem: "another_round", side } : null;
}

/** @typedef {{ before: QuestionLine | null, after: QuestionLine | null }} Pair */

/**
 * The pairs that the filters on the questions keep. A question can change its kind between two rounds: the first side
 * says it, or the other one when the first side was not asked.
 * @param {Opened} opened
 * @param {Pair[]} pairs
 * @param {Place} first
 * @param {View["filters"]} filters
 */
function keepPairs({ data }, pairs, first, filters) {
  const read = (/** @type {Pair} */ pair) => /** @type {QuestionLine} */ (pair[first] ?? pair.before ?? pair.after);
  const kept = new Set(pickLines(data, pairs.map(read), filters, "question"));
  return pairs.filter((pair) => kept.has(read(pair)));
}

/**
 * The rows that the filters on the answers keep. They read the first side, so a row without it goes with any of them.
 * @param {Opened} opened
 * @param {Row[]} rows
 * @param {Place} first
 * @param {View["filters"]} filters
 */
function pickRows({ data }, rows, first, filters) {
  if (listChosen(data, filters, "answer").length === 0) return rows;
  const lines = rows.flatMap((row) => row[first] ?? []);
  const kept = new Set(pickLines(data, lines, filters));
  return rows.filter((row) => row[first] !== null && kept.has(row[first]));
}

/**
 * @param {Opened} opened
 * @param {Row[]} rows
 */
function sortRows({ data }, rows) {
  const read = (/** @type {Row} */ row) => /** @type {QuestionLine} */ (row.after ?? row.before);
  const ranks = new Map(sortWorstFirst(data, rows.map(read)).map((line, rank) => [line, rank]));
  const rankOf = (/** @type {Row} */ row) => ranks.get(read(row)) ?? 0;
  return [...rows].sort(
    (one, other) =>
      GROUPS.indexOf(one.group) - GROUPS.indexOf(other.group) ||
      Number(other.has_new_fault) - Number(one.has_new_fault) ||
      rankOf(one) - rankOf(other),
  );
}

/**
 * @param {Opened} opened
 * @param {Pair} pair
 * @param {(string | null)[]} sources that of each side
 * @param {boolean} isCounted
 * @returns {Row}
 */
function makeRow(opened, { before, after }, sources, isCounted) {
  const group = findGroup(before, after, isCounted);
  const has_fault_in_another_try = [before, after].some((line) => line?.result === "right" && line.with_fault > 0);
  const has_new_fault = isCompared(group) && hasNewFault(opened, { before, after }, sources);
  return { group, before, after, has_fault_in_another_try, has_new_fault };
}

/** @param {Group} group */
function isCompared(group) {
  return group !== "not_compared" && !ALONE.includes(group);
}

/**
 * @param {Opened} opened
 * @param {Pair} pair
 * @param {(string | null)[]} sources
 */
function hasNewFault(opened, { before, after }, [ofBefore, ofAfter]) {
  if (before === null || after === null || listUnread(opened, before, ofBefore).length > 0) return false;
  const known = listHarms(opened, before, ofBefore);
  return listHarms(opened, after, ofAfter).some((harm) => !known.includes(harm));
}

/**
 * @param {QuestionLine | null} before
 * @param {QuestionLine | null} after
 * @param {boolean} isCounted
 * @returns {Group}
 */
function findGroup(before, after, isCounted) {
  if (before === null) return "only_after";
  if (after === null) return "only_before";
  if (before.question_index !== after.question_index) return "changed";
  if (!isCounted || before.result === null || after.result === null) return "not_compared";
  const [wasRight, isRight] = [before.result === "right", after.result === "right"];
  if (wasRight !== isRight) return isRight ? "better" : "worse";
  if (isRight) return "same";
  if (before.result !== after.result) return "moved";
  if (before.fault_group === null || after.fault_group === null) return "not_compared";
  return before.fault_group === after.fault_group ? "same" : "moved";
}

/**
 * @param {Row[]} rows
 * @returns {Record<Group, number>}
 */
function countGroups(rows) {
  const count = (/** @type {Group} */ group) => rows.filter((row) => row.group === group).length;
  return /** @type {Record<Group, number>} */ (Object.fromEntries(GROUPS.map((group) => [group, count(group)])));
}

/**
 * The exact test of McNemar, on both sides: when chance alone decides, each question that moved goes one way or the
 * other, as a coin does. It is `sign_test` of benchmarks/advice.py, and a test compares the two. The tab Data says this
 * rule: "compare" in results_page/words/dataset.py.
 * @param {number} better
 * @param {number} worse
 * @param {number} luck above this, chance alone explains the split
 * @returns {SignTest}
 */
export function weigh(better, worse, luck) {
  const moved = better + worse;
  let ways = 1;
  let sum = 0;
  for (let some = 0; some <= Math.min(better, worse); some += 1) {
    sum += ways;
    ways = (ways * (moved - some)) / (some + 1);
  }
  const p = Math.min(1, (2 * sum) / 2 ** moved);
  return { p, result: p > luck ? "cannot tell" : better > worse ? "better" : "worse" };
}
