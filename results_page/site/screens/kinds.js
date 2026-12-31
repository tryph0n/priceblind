/* The chart by kind of question: a row for each kind, a column for each line, and a mark for each question. The
 * result marks are the ones of the list of Answers, and the box under the table opens this list.
 */

import { isShare, writeCount, writeFigure, writeRange } from "../calc/figure.js";
import { listKinds } from "../calc/kinds.js";
import { findFilter, findLabel, findMeasure, MODEL } from "../calc/view.js";
import { el } from "../parts/dom.js";
import { drawMark, drawResultMark } from "../parts/marks.js";
import { say } from "../parts/words.js";
import { change } from "../state/change.js";
import { nameReason } from "./chart-notes.js";
import { drawLineName, markShown } from "./figure-table.js";
import { drawLegend } from "./legend.js";
import { introduceRound } from "./rounds.js";

/** @typedef {import("../calc/kinds.js").KindCell} KindCell */
/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../state/chart.js").ChartView} ChartView */
/** @typedef {import("../state/state.js").State} State */

/** The column that the result marks show, also when the measure reads another one. */
const RESULT = "result";

/**
 * @param {Data} data
 * @param {State} state
 * @param {ChartView} chartView
 * @param {string} title what the table shows
 * @param {import("../state/store.js").Show} show
 */
export function drawKinds(data, state, chartView, title, show) {
  const { words } = data;
  const { view, chart, lines } = chartView;
  const rows = listKinds(data, view, chart, chartView);
  const resultMarks = rows.flatMap(({ cells }) => cells.flatMap((cell) => cell.resultMarks));
  const isUngraded = resultMarks.some(({ result, with_fault }) => result === null && with_fault === 0);
  const column = { role: "columnheader", scope: "col" };
  const heads = [
    el("th", column, findFilter(data, view.along).label),
    ...lines.map((line) => el("th", column, ...drawLineName(data, state, line))),
  ];
  const drawn = rows.map(({ at, cells }) => {
    const name = el("th", { role: "rowheader", scope: "row" }, findLabel(data, view.along, at));
    return el("tr", { role: "row" }, name, ...cells.map((cell) => drawCell(data, state, chartView, cell, show)));
  });
  const table = el(
    "table",
    { role: "table", "aria-label": title },
    el("thead", { role: "rowgroup" }, el("tr", { role: "row" }, ...heads)),
    el("tbody", { role: "rowgroup" }, ...drawn),
  );
  table.style.setProperty("--lines", String(lines.length));
  return el(
    "div",
    { class: "kinds" },
    el("p", { class: "aside" }, introduceKinds(data, chartView, resultMarks.length > 0)),
    ...(resultMarks.length > 0 ? [drawLegend(words, isUngraded)] : []),
    table,
  );
}

/**
 * What the table shows, before its rows. The result marks show the results, so with another measure they do not add up
 * to the figure above them, and a sentence says it.
 * @param {Data} data
 * @param {ChartView} chartView
 * @param {boolean} hasResultMarks
 */
export function introduceKinds(data, { view, chart }, hasResultMarks) {
  const { words } = data;
  const measure = findMeasure(data, view.measure);
  const resultMarks = measure.column === RESULT ? "explore.result_marks" : "explore.result_marks_of_result";
  return [
    introduceRound(data, chart.round ?? "", view.filters[MODEL] ?? []),
    ...(hasResultMarks ? [say(words, resultMarks)] : []),
    ...(isShare(measure) ? [say(words, "explore.weakest_first")] : []),
  ].join(" ");
}

/**
 * The figure of a kind and its result marks. A click shows it in the box, whose list and arrows do the same by keyboard.
 * @param {Data} data
 * @param {State} state
 * @param {ChartView} chartView
 * @param {KindCell} kind
 * @param {import("../state/store.js").Show} show
 */
function drawCell(data, state, { chart, shown, gaps }, { line, at, point, isLong, resultMarks }, show) {
  const gap = gaps.find((one) => one.line === line && one.at === at);
  const said =
    point && point.value !== null
      ? describeKind(data, state, point, isLong)
      : [el("span", { class: "quiet" }, gap ? nameReason(data, state, gap.why, chart.round) : "")];
  const drawn = resultMarks.map(({ result, with_fault }) => drawResultMark(result, with_fault > 0));
  const cell = el(
    "td",
    { role: "cell", ...markShown(state, shown, { line, at }) },
    drawMark(state.marks[line]),
    el("span", { class: "of-kind" }, ...said),
    ...(drawn.length > 0 ? [el("span", { class: "result-marks" }, ...drawn)] : []),
  );
  cell.addEventListener("click", () => show(change(data, state, { point: { line, at } })));
  return cell;
}

/**
 * The count of a share, also when it is of a few questions: its result marks show them all. Without result marks,
 * because there are too many questions, its percentage and its range come after it.
 * @param {Data} data
 * @param {State} state
 * @param {import("../calc/points.js").Point} point
 * @param {boolean} isLong
 */
function describeKind(data, state, point, isLong) {
  const measure = findMeasure(data, state.measure);
  const figure = writeFigure(measure, data.limits, point) ?? "";
  if (!isShare(measure)) return [el("b", {}, figure)];
  const range = isLong ? writeRange(measure, point) : null;
  const share = range ? [" ", el("span", {}, say(data.words, "explore.share_of", { share: figure, ...range }))] : [];
  return [el("b", {}, writeCount(point)), ...share];
}
