/* The view "Numbers": what the chart draws, as a table. It has each figure, and why a line has none somewhere. */

import { writeFigure, writeRange } from "../calc/figure.js";
import { findPoint } from "../calc/points.js";
import { findFilter, findMeasure, isRepeat, KIND, ROUND } from "../calc/view.js";
import { el } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { listLineChanges, openChart } from "../state/chart.js";
import { nameChanges } from "./chart-figures.js";
import { describeRepeats, nameReason } from "./chart-notes.js";
import { nameEffortChange } from "./effort.js";
import { drawLineName, markShown } from "./figure-table.js";
import { describeDay, introduceRound, namePlace } from "./rounds.js";
import { titleChart } from "./view-name.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/chart.js").ChartView} ChartView */
/** @typedef {import("../state/chart.js").LineChange} LineChange */
/** @typedef {import("../state/state.js").State} State */

/**
 * One line at one place, in words. `why`: why the chart draws no point there. `changed`: since the round before. For a
 * repeat, it names the round that it is compared with, which is often not the one before.
 * @typedef {object} NumbersRow
 * @property {string} at
 * @property {string} line
 * @property {string | null} value
 * @property {string | null} why
 * @property {string | null} range
 * @property {number | null} questions
 * @property {string | null} changed
 */

/**
 * The rows, in the order of the chart: place by place, and the lines in the order in which they came.
 * @param {Data} data
 * @param {State} state
 * @param {ChartView} chartView
 * @param {LineChange[]} changes
 * @returns {NumbersRow[]}
 */
export function listNumbers(data, state, chartView, changes) {
  const measure = findMeasure(data, state.measure);
  const { gaps, lines, places } = chartView;
  return places.flatMap((at) =>
    lines.map((line) => {
      const point = findPoint(chartView.chart, { line, at });
      const gap = gaps.find((one) => one.line === line && one.at === at);
      const isFigure = point !== undefined && point.value !== null;
      const range = isFigure ? writeRange(measure, point) : null;
      const ofLine = changes.filter((one) => one.line === line);
      // A kind is a row of counts, not a point: a few questions leave none out.
      const isMissing = gap && !(state.along === KIND && gap.why === "few");
      return {
        at,
        line,
        value: isFigure ? writeFigure(measure, data.limits, point) : null,
        why: isMissing ? nameReason(data, state, gap.why, chartView.chart.round) : null,
        range: range && say(data.words, "explore.from_to", { first: range.low, last: range.high }),
        questions: isFigure ? point.total : null,
        changed: describeChanges(data, ofLine, at),
      };
    }),
  );
}

/**
 * "program, 15 questions", "effort: medium, then high; nothing else", or "since round 2: program" for a repeat.
 * @param {Data} data
 * @param {LineChange[]} changes of one line
 * @param {string} at
 */
function describeChanges(data, changes, at) {
  const { words } = data;
  const found = changes.find((one) => one.at === at);
  if (!found) return null;
  const others = nameChanges(data, changes, at).join(", ");
  const named = found.effort
    ? say(words, "explore.changed_effort", {
        effort: nameEffortChange(data, found.effort),
        changes: others || say(words, "explore.changed_nothing_else"),
      })
    : others;
  if (named === "") return null;
  if (!isRepeat(data, at)) return named;
  return say(words, "explore.changed_of_repeat", { place: namePlace(data, ROUND, found.since), changes: named });
}

/**
 * The table of the chart that a state asks for.
 * @param {Opened} opened
 * @param {State} state
 */
export function draw(opened, state) {
  const { data } = opened;
  const { words } = data;
  const chartView = openChart(opened, state);
  const rows = listNumbers(data, state, chartView, listLineChanges(opened, chartView));
  const isOverRounds = state.along === ROUND;
  const names = {
    place: isOverRounds ? say(words, "choices.round") : findFilter(data, state.along).label,
    line: findFilter(data, state.split_by).label,
    value: findMeasure(data, state.measure).label,
    ...(rows.some(({ range }) => range !== null) ? { range: say(words, "explore.likely") } : {}),
    questions: say(words, "explore.counted"),
    ...(isOverRounds ? { changed: say(words, "explore.changed") } : {}),
  };
  const heads = Object.entries(names).map(([key, name]) =>
    el("th", { role: "columnheader", scope: "col", class: `of-${key}` }, name),
  );
  const groups = chartView.places.map((at) => {
    const ofPlace = rows.filter((row) => row.at === at);
    const drawn = ofPlace.map((row) => drawRow(data, state, chartView, names, row));
    drawn[0]?.prepend(drawPlace(data, state, at, ofPlace.length));
    return el("tbody", { role: "rowgroup" }, ...drawn);
  });
  const table = el(
    "table",
    { role: "table", "aria-label": titleChart(data, state) },
    el("thead", { role: "rowgroup" }, el("tr", { role: "row" }, ...heads)),
    ...groups,
  );
  const { round } = chartView.chart;
  const notes = round === null ? describeRepeats(data, state, chartView) : [introduceRound(data, round, state.models)];
  return [el("div", { class: "numbers" }, table), ...notes.map((note) => el("p", { class: "aside" }, note))];
}

/**
 * The round with its day, or the kind: one cell for all its lines.
 * @param {Data} data
 * @param {State} state
 * @param {string} at
 * @param {number} count of its lines
 */
function drawPlace(data, { along, models }, at, count) {
  const day = along === ROUND ? [" ", el("span", { class: "quiet" }, describeDay(data, at, models))] : [];
  const spans = { scope: "rowgroup", rowspan: String(count) };
  return el("th", { role: "rowheader", class: "of-place", ...spans }, namePlace(data, along, at), ...day);
}

/**
 * The cells of a line at a place. `data-name` is the head of the column again, for a narrow page where the cells are one
 * under another.
 * @param {Data} data
 * @param {State} state
 * @param {ChartView} chartView
 * @param {Record<string, string>} names of the columns
 * @param {NumbersRow} row
 */
function drawRow(data, state, { shown }, names, { at, line, value, why, range, questions, changed }) {
  const reason = value === null ? why : why && `${say(data.words, "explore.no_point")}: ${why}`;
  /** @type {Record<string, (string | Node)[]>} */
  const cells = {
    value: [
      ...(value === null ? [] : [el("b", {}, value), " "]),
      ...(reason ? [el("span", { class: "quiet" }, reason)] : []),
    ],
    range: range === null ? [] : [range],
    questions: questions === null ? [] : [String(questions)],
    changed: changed === null ? [] : [changed],
  };
  const drawn = Object.entries(cells).filter(([key]) => key in names);
  return el(
    "tr",
    { role: "row", ...markShown(state, shown, { line, at }) },
    el("th", { role: "rowheader", scope: "row" }, ...drawLineName(data, state, line)),
    ...drawn.map(([key, content]) =>
      el("td", { role: "cell", class: `of-${key}`, "data-name": names[key] }, ...content),
    ),
  );
}
