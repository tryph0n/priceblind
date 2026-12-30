/* The list of the answers, the number beside each value of a filter, and the list that a figure opens. */

import { listFaultGroups, listOf, makeLines, pickLines } from "./lines.js";
import { findFilter, findMeasure, ROUND } from "./view.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./lines.js").Asked} Asked */
/** @typedef {import("./lines.js").QuestionLine} QuestionLine */
/** @typedef {import("./points.js").Chart} Chart */
/** @typedef {import("./view.js").View} View */

/**
 * The questions that all the filters keep, the worst first.
 * @param {Opened} opened
 * @param {View} view
 * @returns {Asked}
 */
export function listQuestions(opened, view) {
  const { lines, ...found } = makeLines(opened, view);
  return { ...found, lines: sortWorstFirst(opened.data, pickLines(opened.data, lines, view.filters)) };
}

/**
 * By the worst group of faults, then by the result (no answer, then from wrong to right), then in the order of the
 * tables. What nobody graded goes last. A result that is known counts as one without a fault as long as nobody can say
 * its fault, because a later try has no grade: a wrong answer stays before the right ones.
 * @template {Pick<QuestionLine, "fault_group" | "result" | "index">} T
 * @param {Data} data
 * @param {T[]} lines
 * @returns {T[]}
 */
export function sortWorstFirst(data, lines) {
  /** @type {(string | null)[]} */
  const groups = [...listFaultGroups(data), "none"];
  /** @type {(string | null)[]} */
  const results = ["failed", ...listOf(data, "result").filter((key) => key !== "failed")];
  const rank = (/** @type {(string | null)[]} */ order, /** @type {string | null} */ value) =>
    value === null ? order.length : order.indexOf(value);
  const findGroup = (/** @type {T} */ { fault_group, result }) => fault_group ?? (result === null ? null : "none");
  return [...lines].sort(
    (one, other) =>
      rank(groups, findGroup(one)) - rank(groups, findGroup(other)) ||
      rank(results, one.result) - rank(results, other.result) ||
      one.index - other.index,
  );
}

/**
 * The number beside each value of a filter: how many questions the view has after a click on it, in its last round. A
 * question counts once, whatever the number of models. In a view of one round and one model, it is the length of the
 * list.
 * @param {Opened} opened
 * @param {View} view
 * @param {string} key of the filter
 * @returns {Record<string, number>}
 */
export function countValues(opened, view, key) {
  const { values } = findFilter(opened.data, key);
  return Object.fromEntries(
    values.map((value) => [value.key, countQuestions(opened, chooseValue(view, key, value.key))]),
  );
}

/**
 * The view after a click on a value. The number of series of a figure goes with the first change of a filter.
 * @param {View} view
 * @param {string} key of the filter
 * @param {string} value
 * @returns {View}
 */
function chooseValue(view, key, value) {
  const chosen = view.filters[key] ?? [];
  if (chosen.length === 1 && chosen[0] === value) return view;
  return { ...view, series: null, filters: { ...view.filters, [key]: [value] } };
}

/**
 * How many questions a view has in its last round, each one once.
 * @param {Opened} opened
 * @param {View} view
 */
export function countQuestions(opened, view) {
  const { lines, last_round } = makeLines(opened, view);
  const ofLast = pickLines(opened.data, lines, view.filters).filter(({ round }) => round === last_round);
  return new Set(ofLast.map(({ question_index }) => question_index)).size;
}

/**
 * The view of the list behind a point: its questions, read with the same source and the same number of series.
 * @param {View} view of the chart
 * @param {Pick<Chart, "source" | "series" | "round">} chart
 * @param {string} line the key of the line of the chart
 * @param {string} at the place of the point
 * @returns {View}
 */
export function openPoint(view, { source, series, round }, line, at) {
  const place = view.along === ROUND ? {} : { [view.along]: [at] };
  const filters = { ...view.filters, ...place, [view.split_by]: [line], source: source === null ? [] : [source] };
  return { ...view, filters, series, round: view.along === ROUND ? at : round };
}

/**
 * The same list with only the questions that the share counts.
 * @param {Data} data
 * @param {View} view of the list behind a point
 * @returns {View}
 */
export function openCount(data, view) {
  const { column, values } = findMeasure(data, view.measure);
  const filter = data.filters.find((one) => one.reads === "answer" && one.column === column);
  if (!filter) throw new Error(`The measure "${view.measure}" counts no question`);
  return { ...view, filters: { ...view.filters, [filter.key]: values } };
}
