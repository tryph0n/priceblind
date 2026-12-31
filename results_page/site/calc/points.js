/* The lines of a chart and their points, for one measure. A chart without lines says why. */

import { isShare, measureLines } from "./figure.js";
import { groupBy, isCountable, listOf, makeLines } from "./lines.js";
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
 * - "fewer lines": the page has marks for `most_lines` of the limits. `openChart` of state/chart.js says it.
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
  const reason = findReason(view, groups.size);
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
 * Why the chart has no line, or null. The ticked models count, also one without an answer in these rounds: the figures of
 * the other would have no name.
 * @param {View} view
 * @param {number} count of the lines of the chart
 * @returns {Chart["reason"]}
 */
function findReason({ split_by, filters }, count) {
  if (split_by !== MODEL && filters[MODEL]?.length !== 1) return "one model";
  return count === 0 ? "no question" : null;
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
  const fewest = findFewest(data.limits, along);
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
 * How many questions a point needs. A shop has a place of its own, with the range of each point, so it needs a percentage.
 * @param {import("../data/load.js").Limits} limits
 * @param {string} along
 */
export function findFewest({ few, fewest }, along) {
  return along === SHOP ? few : fewest;
}

/**
 * The questions of the cells that a measure can count.
 * @param {Measure} measure
 * @param {QuestionLine[]} lines
 */
function listCounted(measure, lines) {
  const counted = lines.filter((line) => isCountable(measure, line));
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
 * How good a point is, to put points in order: the least is the weakest. One without a value goes last.
 * @param {Measure} measure
 * @param {Pick<Point, "value">} point
 */
export function weighPoint({ better }, { value }) {
  if (value === null) return Number.MAX_VALUE;
  return better === "higher" ? value : -value;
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
  const findWeakest = (/** @type {string} */ at) =>
    Math.min(...points.filter((point) => point.at === at).map((point) => weighPoint(entry, point)));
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
