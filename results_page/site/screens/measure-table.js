/* Every measure in one table, under the chart of one of them: a row for each, a column for each line. A place has the
 * first figure and the last one, and a click on a measure draws it.
 */

import { isShare, writeCount, writeFigure } from "../calc/figure.js";
import { measureAll } from "../calc/measures.js";
import { findLabel, ROUND } from "../calc/view.js";
import { el } from "../parts/dom.js";
import { drawMark } from "../parts/marks.js";
import { joinWords, say } from "../parts/words.js";
import { write } from "../state/address.js";
import { change } from "../state/change.js";
import { openCount } from "../state/chart.js";
import { nameReason } from "./chart-notes.js";
import { drawLineName } from "./figure-table.js";
import { namePlace } from "./rounds.js";

/** @typedef {import("../calc/measures.js").Measured} Measured */
/** @typedef {import("../calc/measures.js").Told} Told */
/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/load.js").Measure} Measure */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/chart.js").ChartView} ChartView */
/** @typedef {import("../state/state.js").State} State */

/** What the measures of the faults read. A reader wants to see the few answers behind these, so their count is a link. */
const FAULTS = "fault_group";

/**
 * @param {Opened} opened
 * @param {State} state
 * @param {ChartView} chartView
 */
export function drawMeasureTable(opened, state, chartView) {
  const { data } = opened;
  const { words } = data;
  const lines = measureAll(opened, chartView.view, chartView.chart, chartView.lines);
  const title = say(words, "explore.every_measure");
  const first = el("th", { role: "columnheader", scope: "col" }, say(words, "explore.measure"));
  const heads = lines.map((line) => drawHead(data, state, chartView, line));
  const rows = data.measures.map((measure) => {
    const isDrawn = measure.key === state.measure;
    const href = write(data, change(data, state, { measure: measure.key }));
    const name = el(
      "a",
      { id: `draw-${measure.key}`, href, ...(isDrawn ? { "aria-current": "true" } : {}) },
      measure.label,
    );
    const cells = lines.map((line) => drawCell(opened, state, chartView, measure, line));
    return el("tr", { role: "row" }, el("th", { role: "rowheader", scope: "row" }, name), ...cells);
  });
  return el(
    "section",
    { class: "measures", "aria-labelledby": "measures" },
    el("h2", { id: "measures" }, title),
    el(
      "table",
      { role: "table", "aria-labelledby": "measures" },
      el("thead", { role: "rowgroup" }, el("tr", { role: "row" }, first, ...heads)),
      el("tbody", { role: "rowgroup" }, ...rows),
    ),
  );
}

/**
 * The head of a column: the mark and the name of its line, and its rounds. Without a figure, it says why.
 * @param {Data} data
 * @param {State} state
 * @param {ChartView} chartView
 * @param {Measured} measured
 */
function drawHead(data, state, { chart, gaps }, { line, rounds }) {
  const [first, last] = rounds.map((round) => findLabel(data, ROUND, round));
  const ofLine = gaps.filter((gap) => gap.line === line);
  const why = [...new Set(ofLine.map((gap) => nameReason(data, state, gap.why, chart.round)))];
  const said = () => {
    if (first === undefined) return joinWords(why);
    const words =
      last === undefined ? namePlace(data, ROUND, rounds[0]) : say(data.words, "explore.round_to", { first, last });
    return words.replaceAll(" ", "\u00a0"); // on one line
  };
  return el(
    "th",
    { role: "columnheader", scope: "col" },
    ...drawLineName(data, state, line),
    " ",
    el("span", { class: "of-rounds" }, said()),
  );
}

/**
 * The figures of a measure for a line. The mark is there for a narrow page, where the head of the column is far.
 * @param {Opened} opened
 * @param {State} state
 * @param {ChartView} chartView
 * @param {Measure} measure
 * @param {Measured} measured
 */
function drawCell(opened, state, chartView, measure, { line, rounds, figures }) {
  const { data } = opened;
  if (rounds.length === 0) return el("td", { role: "cell" });
  const told = figures[measure.key];
  const last = told[told.length - 1];
  const isFault = measure.column === FAULTS && last.why === null;
  const text = describe(data, measure, last);
  const first = introduceLast(data, measure, told);
  const isCounted = isShare(measure) && last.total < data.limits.few; // the figure is the count itself
  const place = { measure, line, round: rounds[rounds.length - 1] };
  const end = isFault && isCounted ? drawCount(opened, state, chartView, last, place) : text;
  return el(
    "td",
    { role: "cell" },
    drawMark(state.marks[line]),
    el(
      "span",
      { class: "from-to" },
      ...(first ? [el("span", {}, `${first} `)] : []),
      el(last.why === null ? "b" : "span", {}, end),
    ),
    ...(isFault && !isCounted
      ? [" ", el("span", { class: "of-count" }, drawCount(opened, state, chartView, last, place))]
      : []),
  );
}

/**
 * What comes before the last figure: "5 of 6 to", or "not graded, then" when one of the two is a reason. Nothing for one
 * round, or when the two have the same reason.
 * @param {Data} data
 * @param {Measure} measure
 * @param {Told[]} told
 */
export function introduceLast(data, measure, told) {
  const [first, last] = told;
  if (last === undefined || (first.why !== null && first.why === last.why)) return "";
  const joined = first.why === null && last.why === null ? "explore.first_to" : "explore.first_then";
  return say(data.words, joined, { first: describe(data, measure, first) });
}

/**
 * @param {Data} data
 * @param {Measure} measure
 * @param {Told} figure
 */
function describe(data, measure, figure) {
  return figure.why === null
    ? (writeFigure(measure, data.limits, figure) ?? "")
    : nameReason(data, { measure: measure.key, along: ROUND }, figure.why);
}

/**
 * The count of a fault: a link to these answers, or plain text when there is none.
 * @param {Opened} opened
 * @param {State} state
 * @param {ChartView} chartView
 * @param {Told} figure
 * @param {{ measure: Measure, line: string, round: string }} place
 */
function drawCount(opened, state, chartView, figure, { measure: { key: measure, label }, line, round }) {
  const { data } = opened;
  const count = writeCount(figure);
  if (figure.seen === 0) return count;
  const href = write(data, openCount(opened, state, chartView, { measure, line, round }));
  const name = findLabel(data, state.split_by, line);
  const values = { count, measure: label, name, place: namePlace(data, ROUND, round) };
  return el(
    "a",
    { id: `count-${measure}-${line}`, href, "aria-label": say(data.words, "explore.count_of", values) },
    count,
  );
}
