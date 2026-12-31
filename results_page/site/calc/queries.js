/* The rows of a view as a query on the public tables, for a reader who checks a figure without the page. Each query gives
 * the rows of rows.js, in the same order. It names the runs and the source of grades that the view found, and it reads
 * what each answer became from the columns of the tables: the rule of a right answer is in benchmarks/meaning.py only.
 */

import { DATASET } from "../data/load.js";
import { keepCells, leaveRepeated } from "./cells.js";
import { GROUPS } from "./compare.js";
import { isShare } from "./figure.js";
import {
  keep,
  listAmounts,
  nameTable,
  orderWorstFirst,
  QUESTION,
  quote,
  quoteAll,
  rank,
  writeAmount,
  writeQuestions,
  writeShare,
} from "./sql.js";
import { findFilter, findLabel, findMeasure, MODEL, ROUND, SHOP } from "./view.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Cell} Cell */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./compare.js").Comparison} Comparison */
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
  const names = ["round", ...(isOverRounds ? [] : [place]), ...(view.split_by === MODEL ? [] : ["model_id"]), line];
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
 * The query of `listCompared`. The pairs of questions are made as in pairs.js, in the same three steps.
 * @param {Opened} opened
 * @param {Comparison} found
 * @param {View["filters"]} filters
 */
export function queryCompared(opened, found, filters) {
  const { data } = opened;
  const isCounted = found.not_counted === null;
  const sides = Object.entries({ before: found.before, after: found.after }).map(
    ([side, { model, round }]) => `${quote(model)} AS model_${side}, ${nameRound(data, round)} AS round_${side}`,
  );
  const other = found.first === "after" ? "before" : "after";
  const kinds = keep(data, filters, "question", (column) => `coalesce(${found.first}.${column}, ${other}.${column})`);
  const kept = [...kinds, ...keep(data, filters, "answer", (column) => `${found.first}.${column}`)];
  const hasNewFault = `"group" IN (${quoteAll(GROUPS.slice(0, GROUPS.indexOf("not_compared")))})
           AND NOT before.is_unread AND NOT list_has_all(before.harms, after.harms)`;
  return `${writeQuestions(opened, findSides(opened, found))},
before AS (FROM questions WHERE side = 'before'),
after AS (FROM questions WHERE side = 'after'),
same AS (
  SELECT b.position AS before_at, a.position AS after_at, true AS is_same
  FROM before b JOIN after a USING (${QUESTION})
),
renamed AS (${pairLeft("question_id", ["same"])}),
reworded AS (${pairLeft("question", ["same", "renamed"])}),
pairs AS (FROM same UNION ALL FROM renamed UNION ALL FROM reworded),
compared AS (
  SELECT ${writeGroup(isCounted)} AS "group",
         CASE WHEN after.position IS NULL THEN before ELSE after END AS asked,
         before.result AS result_before, before.fault_group AS fault_group_before,
         after.result AS result_after, after.fault_group AS fault_group_after,
         ${isCounted ? hasNewFault : "false"} AS has_new_fault
  FROM before LEFT JOIN pairs ON before_at = before.position FULL JOIN after ON after_at = after.position${
    kept.length > 0 ? `\n  WHERE ${kept.join("\n    AND ")}` : ""
  }
)
SELECT "group", ${sides.join(", ")},
       asked.shop_id, asked.question_id, asked.question_kind, asked.question,
       result_before, fault_group_before, result_after, fault_group_after, has_new_fault
FROM compared
ORDER BY ${rank(GROUPS, '"group"')}, has_new_fault DESC,
         ${orderWorstFirst(data, "asked.")};`;
}

/**
 * The query in Python. Its text holds any query as it is, whatever the names in it. `print` would keep twenty rows and
 * the width of the window: `show` with these limits hides nothing.
 * @param {string} query
 */
export function writePython(query) {
  const text = query.replaceAll("\\", "\\\\").replaceAll('"""', '\\"\\"\\"');
  return `import duckdb\n\nquery = """\n${text}\n"""\nduckdb.sql(query).show(max_rows=1_000_000, max_width=1_000_000)`;
}

/**
 * The page of the dataset that runs a query in the browser of the reader:
 * https://huggingface.co/docs/hub/datasets-viewer-sql-console
 *
 * The console opens no file. It has a view of each table, under the names of its subset and of its split in
 * benchmarks/card.py, and only of the last version of the dataset.
 * @param {Data} data
 * @param {string} query one of the queries of this file
 * @returns {string | null} null: the tables are on this machine only, or the site would refuse such a long address
 */
export function linkConsole(data, query) {
  if (data.dataset_commit === null) return null;
  const sql = query
    .replace(nameTable(data, "runs"), () => "runs_test")
    .replace(nameTable(data, "answers"), () => "answers_test");
  const link = `${DATASET}?${new URLSearchParams({ sql_console: "true", sql })}`;
  return link.length > LONGEST_LINK ? null : link;
}

/** The site answers "414 URI Too Long" a little above, and it adds the name of a tab to the address. */
const LONGEST_LINK = 8000;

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
  // Nor does a repeat.
  const counted = cells.filter(isCounted);
  const own = new Set(leaveRepeated(opened, counted));
  const repeats = new Set(counted.filter((cell) => !own.has(cell)).map(({ run }) => nameRound(data, run.round)));
  const giving = [
    ...(needs_grade ? ["graded"] : []),
    ...(repeats.size > 0 ? [`round NOT IN (${[...repeats].join(", ")})`] : []),
  ];
  const rounds = `count(DISTINCT round)${giving.length > 0 ? ` FILTER (WHERE ${giving.join(" AND ")})` : ""} OVER`;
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
 * The runs of the two sides of a comparison. Each side can have its own source of grades.
 * @param {Opened} opened
 * @param {Comparison} found
 * @returns {Wanted}
 */
function findSides(opened, { before, after, shops, series }) {
  const sides = Object.entries({ before, after });
  const isOneSource = before.source === after.source;
  return {
    by: "side",
    runs: sides.flatMap(([side, { model, round, source }]) => {
      const cells = keepCells(opened, { [MODEL]: [model], [ROUND]: [round], [SHOP]: shops });
      return nameRuns(opened, cells, { source, series }, () => quote(side));
    }),
    grades: (isOneSource ? sides.slice(0, 1) : sides).flatMap(([side, { source }]) =>
      source === null ? [] : [{ source, when: isOneSource ? "" : `side = ${quote(side)} AND ` }],
    ),
    own: isOneSource && before.source !== null ? HARMS : [],
  };
}

/** The faults of the counted tries of a question, and if nobody named those of one of them. */
const HARMS = [
  "flatten(list(harm) FILTER (WHERE graded) OVER tries) AS harms",
  "bool_or(fault_group IS NULL) FILTER (WHERE graded) OVER tries AS is_unread",
];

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

/**
 * What became of a question, as in `findGroup` of compare.js. It reads the results, and does not make them.
 * @param {boolean} isCounted
 */
function writeGroup(isCounted) {
  const alone = `CASE WHEN before.position IS NULL THEN 'only_after' WHEN after.position IS NULL THEN 'only_before'
              WHEN NOT is_same THEN 'changed'`;
  if (!isCounted) return `${alone} ELSE 'not_compared' END`;
  return `${alone}
              WHEN before.result IS NULL OR after.result IS NULL THEN 'not_compared'
              WHEN before.result = 'right' AND after.result = 'right' THEN 'same'
              WHEN after.result = 'right' THEN 'better' WHEN before.result = 'right' THEN 'worse'
              WHEN before.result <> after.result THEN 'moved'
              WHEN before.fault_group IS NULL OR after.fault_group IS NULL THEN 'not_compared'
              WHEN before.fault_group = after.fault_group THEN 'same' ELSE 'moved' END`;
}

/**
 * The first question of each side with the same value of a column in the same shop, among those that have no pair yet.
 * @param {string} column
 * @param {string[]} earlier the steps that already made pairs
 */
function pairLeft(column, earlier) {
  const isLeft = earlier.flatMap((step) => [
    `b.position NOT IN (SELECT before_at FROM ${step})`,
    `a.position NOT IN (SELECT after_at FROM ${step})`,
  ]);
  return `
  SELECT b.position AS before_at, a.position AS after_at, false AS is_same
  FROM before b JOIN after a USING (shop_id, ${column})
  WHERE ${isLeft.join("\n    AND ")}
  QUALIFY row_number() OVER (PARTITION BY shop_id, ${column} ORDER BY b.position, a.position) = 1
`;
}
