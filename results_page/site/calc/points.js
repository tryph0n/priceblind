/* The lines of a chart and their points, for one measure. A chart without lines says why. */

import { isShare, measureLines } from "./figure.js";
import { listOf, makeLines, readLine } from "./lines.js";
import { findFilter, findMeasure, listChosen, MODEL, ROUND, SHOP } from "./view.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/load.js").Measure} Measure */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./figure.js").Figure} Figure */
/** @typedef {import("./lines.js").Asked} Asked */
/** @typedef {import("./lines.js").QuestionLine} QuestionLine */
/** @typedef {import("./view.js").View} View */

/**
 * The figure of one line at one place. `questions` is the length of the list that it opens. A point that is not drawn
 * has too few questions. `breaks`: the drawn point before it is about other questions.
 * @typedef {Figure & { at: string, questions: number, drawn: boolean, breaks: boolean }} Point
 */

/** @typedef {{ key: string, points: Point[] }} ChartLine */

/**
 * `reason` says why the chart has no line, and what the visitor must choose:
 * - "one model": two models cannot be added in one line.
 * - "fewer lines": the chart has colours for `most_lines` of the limits.
 * - "no question": the filters keep none, or the rounds have none in common. Another filter or all the questions give some.
 *
 * `places` are the values along the bottom, in their order, and each line has a point only for those that it was asked at.
 * `asked` are all the questions of the view, also when the chart has no line.
 * @typedef {Omit<Asked, "lines"> & {
 *   reason: "one model" | "fewer lines" | "no question" | null, places: string[], lines: ChartLine[],
 *   asked: QuestionLine[],
 * }} Chart
 */

/**
 * The chart of a view: one line for each value of `split_by`, with a point at each place of `along`.
 * @param {Opened} opened
 * @param {View} view
 * @returns {Chart}
 */
export function makeChart(opened, view) {
  const { data } = opened;
  refuseAnswerFilters(data, view.filters);
  const { lines: asked, ...found } = makeLines(opened, view);
  const { column } = findFilter(data, view.split_by);
  const groups = groupBy(asked, column);
  const reason = findReason(data, view, asked, groups.size);
  if (reason) return { ...found, asked, reason, places: [], lines: [] };
  const lines = listOf(data, column)
    .filter((key) => groups.has(key))
    .map((key) => ({ key, points: makePoints(opened, view, groups.get(key) ?? []) }));
  return { ...found, asked, reason, ...putInOrder(data, view, lines) };
}

/**
 * A figure of a chart opens the list of its questions, so no choice may take some of their answers away.
 * @param {Data} data
 * @param {View["filters"]} filters
 */
function refuseAnswerFilters(data, filters) {
  const [wrong] = listChosen(data, filters, "answer");
  if (wrong) throw new Error(`A chart takes no filter on the answers: ${wrong.key}`);
}

/**
 * Why the chart has no line, or null.
 * @param {Data} data
 * @param {View} view
 * @param {QuestionLine[]} asked
 * @param {number} count of the lines of the chart
 * @returns {Chart["reason"]}
 */
function findReason(data, view, asked, count) {
  const models = new Set(asked.map(({ model_id }) => model_id));
  if (view.split_by !== MODEL && models.size > 1) return "one model";
  if (count === 0) return "no question";
  return count > data.limits.most_lines ? "fewer lines" : null;
}

/**
 * The points of one line, in the order of the filter that gives the places.
 * The tab Data says this rule: "few" in results_page/words/dataset.py.
 * @param {Opened} opened
 * @param {View} view
 * @param {QuestionLine[]} asked
 * @returns {Point[]}
 */
function makePoints({ data, answers }, { along, measure: key }, asked) {
  const measure = findMeasure(data, key);
  const { column } = findFilter(data, along);
  const fewest = along === SHOP ? data.limits.few : data.limits.fewest;
  const atPlaces = groupBy(asked, column);
  /** @type {Set<number> | null} */
  let before = null;
  return listOf(data, column)
    .filter((at) => atPlaces.has(at))
    .map((at) => {
      const some = atPlaces.get(at) ?? [];
      const figure = measureLines(measure, some, answers);
      const drawn = figure.total >= fewest;
      const questions = listCounted(measure, some);
      const breaks = along === ROUND && drawn && before !== null && !areSame(questions, before);
      if (drawn) before = questions;
      return { at, ...figure, questions: some.length, drawn, breaks };
    });
}

/**
 * The questions of the cells that a measure can count.
 * @param {Measure} measure
 * @param {QuestionLine[]} lines
 */
function listCounted({ needs_grade }, lines) {
  const counted = lines.filter(({ is_graded }) => is_graded || !needs_grade);
  return new Set(counted.map(({ question_index }) => question_index));
}

/**
 * @param {Set<number>} one
 * @param {Set<number>} other
 */
function areSame(one, other) {
  return one.size === other.size && [...one].every((question) => other.has(question));
}

/**
 * The lines by their value in a column.
 * @param {QuestionLine[]} lines
 * @param {string} column one that holds one value
 */
function groupBy(lines, column) {
  /** @type {Map<string, QuestionLine[]>} */
  const groups = new Map();
  for (const line of lines) {
    const value = /** @type {string} */ (readLine(line, column));
    const group = groups.get(value);
    if (group) group.push(line);
    else groups.set(value, [line]);
  }
  return groups;
}

/**
 * The places that have a point, and the points in the same order: that of their filter. Along the kinds, a share has
 * the weakest first: the least good value among the lines.
 * @param {Data} data
 * @param {View} view
 * @param {ChartLine[]} lines
 */
function putInOrder(data, { along, measure }, lines) {
  const points = lines.flatMap((line) => line.points);
  const places = listOf(data, findFilter(data, along).column).filter((at) => points.some((point) => point.at === at));
  const entry = findMeasure(data, measure);
  if (!isShare(entry) || !data.along.some((way) => way.filter === along && way.is_weakest_first))
    return { places, lines };
  const sign = entry.better === "higher" ? 1 : -1;
  const findWeakest = (/** @type {string} */ at) => {
    const values = points.flatMap((point) => (point.at === at && point.value !== null ? [sign * point.value] : []));
    return Math.min(...values, Number.MAX_VALUE); // a place without a value goes last
  };
  const weakest = new Map(places.map((at) => [at, findWeakest(at)]));
  places.sort((one, other) => Number(weakest.get(one)) - Number(weakest.get(other)));
  const order = (/** @type {Point} */ { at }) => places.indexOf(at);
  const inOrder = lines.map((line) => ({
    ...line,
    points: line.points.sort((one, other) => order(one) - order(other)),
  }));
  return { places, lines: inOrder };
}

/**
 * The figure of a line at a place, or undefined.
 * @param {Pick<Chart, "lines">} chart
 * @param {{ line: string, at: string }} place
 */
export function findPoint({ lines }, { line, at }) {
  return lines.find(({ key }) => key === line)?.points.find((point) => point.at === at);
}
