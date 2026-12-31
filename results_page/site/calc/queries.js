/* The rows of a view as a query on the public tables, for a reader who checks a figure without the page. Each query gives
 * the rows of rows.js, in the same order. It names the runs and the source of grades that the view found, and it reads
 * what each answer became from the columns of the tables: the rule of a right answer is in benchmarks/meaning.py only.
 */

import { keepCells } from "./cells.js";
import { isShare } from "./figure.js";
import {
  keep,
  listAmounts,
  orderWorstFirst,
  QUESTION,
  quote,
  rank,
  writeAmount,
  writeQuestions,
  writeShare,
} from "./sql.js";
import { findFilter, findLabel, findMeasure, ROUND } from "./view.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Cell} Cell */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./lines.js").Asked} Asked */
/** @typedef {import("./sql.js").Wanted} Wanted */
/** @typedef {import("./view.js").View} View */

/**
 * The query of `listFigures`.
 * @param {Opened} opened
 * @param {import("./rows.js").Shown} shown
 */
export function queryFigures(opened, { view, chart, lines, places }) {
  const { data } = opened;
  const measure = findMeasure(data, view.measure);
  const [line, place] = [view.split_by, view.along].map((key) => findFilter(data, key).column);
  const isOverRounds = view.along === ROUND;
  const names = ["round", ...(isOverRounds ? [] : [place]), line];
  const [figure, own] = isShare(measure) ? [writeShare(measure), []] : [writeAmount(measure), [listAmounts(measure)]];
  const source = measure.needs_grade ? chart.source : null;
  const inOrder = [isOverRounds ? "round" : rank(places, place), rank(lines, line)];
  return `${writeQuestions(opened, { ...findRuns(opened, view, { ...chart, source }), own })}
SELECT ${names.join(", ")}, ${quote(measure.key)} AS measure, ${figure.columns}
FROM (
  SELECT ${names.join(", ")}, ${figure.counts}
  FROM questions
  GROUP BY ${names.join(", ")}
)
WHERE questions > 0
ORDER BY ${inOrder.join(", ")};`;
}

/**
 * The query of `listAnswers`.
 * @param {Opened} opened
 * @param {View} view
 * @param {Asked} asked what the view found
 */
export function queryAnswers(opened, view, asked) {
  const { data } = opened;
  const kept = [`round = ${nameRound(data, String(asked.round))}`, ...keep(data, view.filters, "answer")];
  return `${writeQuestions(opened, findRuns(opened, view, asked))}
SELECT round, model_id, shop_id, question_id, question_kind, question, result, fault_group,
       array_to_string(removed_reasons, ', ') AS removed_reasons, wait_seconds
FROM questions
WHERE ${kept.join("\n  AND ")}
ORDER BY ${orderWorstFirst(data)};`;
}

/**
 * The query in Python. Its text holds any query as it is, whatever the names in it.
 * @param {string} query
 */
export function writePython(query) {
  const text = query.replaceAll("\\", "\\\\").replaceAll('"""', '\\"\\"\\"');
  return `import duckdb\n\nquery = """\n${text}\n"""\nprint(duckdb.sql(query))`;
}

/**
 * The number of a round: the page writes it, and the tables do not have it.
 * @param {Data} data
 * @param {string} round
 */
function nameRound(data, round) {
  return Number(findLabel(data, ROUND, round));
}

/**
 * The runs of a view of the rounds: those that it shows, and those that say which questions its rounds have in common.
 * @param {Opened} opened
 * @param {View} view
 * @param {Pick<Asked, "source" | "series" | "round">} asked
 * @returns {Wanted}
 */
function findRuns(opened, view, { source, series, round }) {
  const { data } = opened;
  const { needs_grade } = findMeasure(data, view.measure);
  const isCounted = (/** @type {Cell} */ { sources }) => !needs_grade || (source !== null && sources.has(source));
  // A round that nobody graded gives no figure, so it takes no question away.
  const hasCommon = view.along === ROUND && !view.all_questions && !(needs_grade && source === null);
  const isShown = (/** @type {Cell} */ { run }) => round === null || run.round === round;
  const cells = keepCells(opened, view.filters).filter((cell) => isShown(cell) || (hasCommon && isCounted(cell)));
  const line = findFilter(data, view.split_by).column;
  const rounds = `count(DISTINCT round)${needs_grade ? " FILTER (WHERE graded)" : ""} OVER`;
  const isCommon = `${rounds} (PARTITION BY ${line}, ${QUESTION}) = ${rounds} (PARTITION BY ${line})`;
  return {
    by: "round",
    runs: nameRuns(opened, cells, { source, series }, ({ run }) => String(nameRound(data, run.round))),
    grades: source === null ? [] : [{ source }],
    where: keep(data, view.filters, "question"),
    common: hasCommon ? (needs_grade ? `(NOT graded OR ${isCommon})` : isCommon) : null,
  };
}

/**
 * The faults of a question are those of as many series in each cell.
 * @param {Opened} opened
 * @param {Cell[]} cells
 * @param {Pick<Asked, "source" | "series">} asked
 * @param {(cell: Cell) => string} namePart
 * @returns {Wanted["runs"]}
 */
function nameRuns(opened, cells, { source, series }, namePart) {
  return cells.flatMap((cell) => {
    const isGraded = source !== null && cell.sources.has(source);
    return cell.runs.map((run, index) => ({
      name: opened.runs[run].run_id,
      part: namePart(cell),
      graded: isGraded && index < (series ?? cell.runs.length),
    }));
  });
}
