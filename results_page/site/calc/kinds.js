/* The questions of each kind, in the order in which the page shows them: a square for each one. */

import { isShare } from "./figure.js";
import { groupBy } from "./lines.js";
import { sortWorstFirst } from "./list.js";
import { findFilter, findMeasure } from "./view.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("./lines.js").QuestionLine} QuestionLine */
/** @typedef {import("./points.js").Chart} Chart */
/** @typedef {import("./points.js").Point} Point */

/** Nobody counts more squares than this: the share and its range then say more. */
const MOST_SQUARES = 60;

/**
 * One kind for one line. `point`: its figure, or null. `squares`: its questions, the right ones first and those
 * that nobody graded last. There is none for an amount, or when they are too many.
 * @typedef {{ at: string, line: string, point: Point | null, isLong: boolean, squares: QuestionLine[] }} KindCell
 */

/**
 * @param {Data} data
 * @param {import("./view.js").View} view one along the kinds
 * @param {Chart} chart
 * @param {{ lines: string[], places: string[] }} shown
 * @returns {{ at: string, cells: KindCell[] }[]}
 */
export function listKinds(data, view, chart, { lines, places }) {
  const hasSquares = isShare(findMeasure(data, view.measure));
  const ofLines = groupBy(chart.asked, findFilter(data, view.split_by).column);
  const { column } = findFilter(data, view.along);
  const cells = lines.map((line) => {
    const points = chart.lines.find(({ key }) => key === line)?.points ?? [];
    const ofKinds = groupBy(ofLines.get(line) ?? [], column);
    return (/** @type {string} */ at) => {
      const asked = ofKinds.get(at) ?? [];
      const isLong = asked.length > MOST_SQUARES;
      const squares = hasSquares && !isLong ? sortBestFirst(data, asked) : [];
      return { at, line, point: points.find((point) => point.at === at) ?? null, isLong, squares };
    };
  });
  return places.map((at) => ({ at, cells: cells.map((findCell) => findCell(at)) }));
}

/**
 * @param {Data} data
 * @param {QuestionLine[]} lines
 */
function sortBestFirst(data, lines) {
  const sorted = sortWorstFirst(data, lines);
  const isKnown = (/** @type {QuestionLine} */ { result, with_fault }) => result !== null || with_fault > 0;
  return [...sorted.filter(isKnown).reverse(), ...sorted.filter((line) => !isKnown(line))];
}
