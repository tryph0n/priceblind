/* The rows of a view, for a file that a reader takes away: exact values, made from what the page shows. Nothing is counted
 * again here. The columns have the names of the tables, but for what the page alone has: `round`, and `result` and
 * `fault_group`, which are those of the source of grades that the view reads.
 */

import { findPoint } from "./points.js";
import { findFilter, findLabel, MODEL, ROUND } from "./view.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("./compare.js").Comparison} Comparison */
/** @typedef {import("./lines.js").QuestionLine} QuestionLine */

/** @typedef {string | number | boolean | null} Value */
/** @typedef {{ columns: string[], rows: Value[][] }} Table */

/** What a chart shows. @typedef {{ view: import("./view.js").View, chart: import("./points.js").Chart, lines: string[], places: string[] }} Shown */

/**
 * One row for each figure of a chart: place by place, and the lines in the order in which they came. A line without a
 * figure at a place has no row there. When the lines are not the models, there is one model, and each row names it.
 * @param {Data} data
 * @param {Shown} shown
 * @returns {Table}
 */
export function listFigures(data, { view, chart, lines, places }) {
  const { measure, along, split_by, filters } = view;
  const isOverRounds = along === ROUND;
  const place = isOverRounds ? [] : [findFilter(data, along).column];
  const model = split_by === MODEL ? [] : filters[MODEL];
  const rows = places.flatMap((at) =>
    lines.flatMap((line) => {
      const point = findPoint(chart, { line, at });
      if (!point || point.value === null) return [];
      const round = findLabel(data, ROUND, isOverRounds ? at : String(chart.round));
      const { value, low, high, seen, total } = point;
      return [[round, ...(isOverRounds ? [] : [at]), ...model, line, measure, value, low, high, seen, total]];
    }),
  );
  const names = ["round", ...place, ...model.map(() => "model_id"), findFilter(data, split_by).column];
  return { columns: [...names, "measure", "value", "low", "high", "seen", "questions"], rows };
}

/**
 * One row for each question of a list, in its order.
 * @param {import("../data/opened.js").Opened} opened
 * @param {QuestionLine[]} lines
 * @returns {Table}
 */
export function listAnswers({ data, answers }, lines) {
  const rows = lines.map((line) => [
    findLabel(data, ROUND, line.round),
    line.model_id,
    ...nameQuestion(data, line),
    line.result,
    line.fault_group,
    line.removed_reasons.join(", "),
    answers[line.index].wait_seconds,
  ]);
  const own = ["result", "fault_group", "removed_reasons", "wait_seconds"];
  return { columns: ["round", "model_id", ...OF_QUESTION, ...own], rows };
}

/**
 * One row for each question of a comparison, in its order. Each row names the two sides, because the file has nothing else
 * that says them. The question is that of the side after, when it was asked it.
 * @param {Data} data
 * @param {Comparison} found
 * @returns {Table}
 */
export function listCompared(data, found) {
  const sides = [found.before, found.after].flatMap(({ model, round }) => [model, findLabel(data, ROUND, round)]);
  const rows = found.rows.map(({ group, before, after, has_new_fault }) => [
    group,
    ...sides,
    ...nameQuestion(data, /** @type {QuestionLine} */ (after ?? before)),
    before?.result ?? null,
    before?.fault_group ?? null,
    after?.result ?? null,
    after?.fault_group ?? null,
    has_new_fault,
  ]);
  const own = ["result_before", "fault_group_before", "result_after", "fault_group_after", "has_new_fault"];
  return { columns: ["group", ...OF_SIDES, ...OF_QUESTION, ...own], rows };
}

const OF_SIDES = ["model_before", "round_before", "model_after", "round_after"];
const OF_QUESTION = ["shop_id", "question_id", "question_kind", "question"];

/**
 * @param {Data} data
 * @param {QuestionLine} line
 */
function nameQuestion({ questions }, { shop_id, question_id, question_kind, question_index }) {
  return [shop_id, question_id, question_kind, questions[question_index].question];
}

/**
 * The text of a CSV file (RFC 4180, with a line of heads). A spreadsheet needs the mark U+FEFF at the start to read the
 * accents. No value is changed, not even one that starts with "=": a program must find the values of the tables.
 * @param {Table} table
 */
export function writeCsv({ columns, rows }) {
  return `\uFEFF${[columns, ...rows].map((row) => `${row.map(writeField).join(",")}\r\n`).join("")}`;
}

/** @param {Value} value null is an empty field */
function writeField(value) {
  const text = value === null ? "" : String(value);
  return /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}
