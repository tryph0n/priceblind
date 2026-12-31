/* The parts that the queries of queries.js share: names as SQL, conditions, figures, and the steps that make one row for
 * each question.
 */

import { DATASET } from "../data/load.js";
import { PROVISIONAL } from "./cells.js";
import { rankWorstFirst } from "./list.js";
import { Z } from "./share.js";
import { listChosen, NOTHING } from "./view.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/load.js").Measure} Measure */
/** @typedef {import("../data/opened.js").Opened} Opened */

/** The grades of a source, and the condition on the runs that they are read for. @typedef {{ source: string, when?: string }} Read */

/**
 * What the two first steps of a query need.
 * @typedef {object} Wanted
 * @property {string} by the column that tells the parts of the view apart: "round" or "side"
 * @property {{ name: string, part: string, graded: boolean }[]} runs each with its part as SQL, and if its grades are read
 * @property {Read[]} grades none: nobody graded the view
 * @property {string[]} [own] more columns of a question, as SQL
 * @property {string[]} [where] the conditions on a question, as SQL
 * @property {string | null} [common] the condition of a question that each round asked, as SQL
 */

/** What makes a question the same one in two runs. */
export const QUESTION = "shop_id, question, question_key, twin";
/** Stands for a try whose faults nobody named: it hides the word "none", but not a fault of another try. */
const UNKNOWN = "unknown";
/** The column that holds a list. */
const REMOVED = "removed_reasons";

/**
 * A text as SQL. A quote in it is doubled, so no name can end the text and add a command.
 * @param {string} text
 */
export function quote(text) {
  return `'${text.replaceAll("'", "''")}'`;
}

/** @param {readonly string[]} texts */
export function quoteAll(texts) {
  return texts.map(quote).join(", ");
}

/**
 * The place of a column in a list, to put the rows in its order.
 * @param {readonly string[]} values
 * @param {string} column
 */
export function rank(values, column) {
  return `list_position([${quoteAll(values)}], ${column})`;
}

/**
 * The conditions of the filters that read the same thing. As in `isKept` of view.js, one value of a list is enough.
 * @param {Data} data
 * @param {import("./view.js").View["filters"]} filters
 * @param {"question" | "answer"} reads
 * @param {(column: string) => string} [name] where the column is
 */
export function keep(data, filters, reads, name = (column) => column) {
  return listChosen(data, filters, reads).map(({ key, column }) => {
    const [values, own] = [filters[key], name(column)];
    const isAmong = writeAmong(column, own, values);
    return column === REMOVED && values.includes(NOTHING) ? `(len(${own}) = 0 OR ${isAmong})` : isAmong;
  });
}

/**
 * @param {string} column
 * @param {string} own the column with its place
 * @param {readonly string[]} values
 */
function writeAmong(column, own, values) {
  return column === REMOVED ? `list_has_any(${own}, [${quoteAll(values)}])` : `${own} IN (${quoteAll(values)})`;
}

/**
 * The order of `sortWorstFirst` of list.js.
 * @param {Data} data
 * @param {string} [place] of the columns
 */
export function orderWorstFirst(data, place = "") {
  const { groups, results } = rankWorstFirst(data);
  const group = `coalesce(${place}fault_group, CASE WHEN ${place}result IS NOT NULL THEN ${quote("none")} END)`;
  return `${rank(groups, group)} NULLS LAST,
         ${rank(results, `${place}result`)} NULLS LAST, ${place}position`;
}

/**
 * A share of the questions, with its range as in share.js.
 * @param {Measure} measure
 */
export function writeShare({ column, values }) {
  const limit = (/** @type {string} */ sign) =>
    `(seen + z * z / 2 ${sign} z * sqrt(seen * (questions - seen) / questions + z * z / 4)) / (questions + z * z)`;
  return {
    columns: `seen / questions AS value,
       CASE WHEN seen = 0 THEN 0 ELSE ${limit("-")} END AS low,
       CASE WHEN seen = questions THEN 1 ELSE ${limit("+")} END AS high,
       seen, questions`,
    counts: `${Z}::DOUBLE AS z,
         count(*) FILTER (WHERE ${writeAmong(column, column, values)}) AS seen, count(${column}) AS questions`,
  };
}

/** How `calculate` of figure.js makes one amount of all of them. @type {Record<string, string>} */
const AMOUNTS = {
  mean_of_1000: "1000 * list_avg(flatten(list(amounts)))",
  middle: "list_aggregate(flatten(list(amounts)), 'quantile_cont', 0.5)",
  slowest_tenth: "list_aggregate(flatten(list(amounts)), 'quantile_cont', 0.9)",
};

/** @param {Measure} measure a cost or a wait */
export function writeAmount({ calculation }) {
  return {
    columns: "value, NULL AS low, NULL AS high, NULL AS seen, questions",
    counts: `${AMOUNTS[calculation]} AS value, count(amounts) AS questions`,
  };
}

/**
 * The amounts of one question: those of the first try of each series. An answer that never came has no whole cost.
 * @param {Measure} measure
 */
export function listAmounts({ calculation, column }) {
  const isWhole = calculation === "mean_of_1000" ? " AND error IS NULL" : "";
  return `list(${column}) FILTER (WHERE attempt = 1 AND ${column} IS NOT NULL${isWhole}) OVER tries AS amounts`;
}

/**
 * The first steps of each query: the runs, their answers with what the source says of them, and one row for each
 * question, that of its first answer. `twin` tells apart two questions of a shop that have the same words.
 * @param {Opened} opened
 * @param {Wanted} wanted
 */
export function writeQuestions({ data, sources }, { by, runs, grades, own = [], where = [], common = null }) {
  const hasGrades = grades.length > 0;
  const tries = `PARTITION BY ${by}, model_id, ${QUESTION}`;
  const read = [...(hasGrades ? [writeWorst(data)] : []), ...own].map((column) => `,\n         ${column}`);
  return `WITH chosen AS (
  SELECT ${by}, graded, unnest(run_ids) AS run_id
  FROM (VALUES
    ${listParts(runs).join(",\n    ")}
  ) AS parts(${by}, graded, run_ids)
),
answers AS (
  SELECT chosen.*, r.model_id, r.shop_id, a.question_id, a.question_kind, a.question, a.question_key,
         a.attempt, a.error, a.cost_usd, a.wait_seconds, a.removed_reasons,
         row_number() OVER (ORDER BY r.started_at, a.run_id, a.attempt, a.row_index) AS position,
         dense_rank() OVER (PARTITION BY a.run_id, a.question, a.question_key ORDER BY a.place) AS twin,
         ${readGrades(sources, grades)}
  FROM chosen
  JOIN ${nameTable(data, "runs")} r USING (run_id)
  JOIN (
    SELECT *, min(row_index) OVER (PARTITION BY run_id, question_id) AS place
    FROM (SELECT *, row_number() OVER () AS row_index FROM ${nameTable(data, "answers")})
  ) a USING (run_id)
),
questions AS (
  SELECT *${hasGrades ? " EXCLUDE (fault_group)" : ""}${read.join("")}
  FROM answers${where.length > 0 ? `\n  WHERE ${where.join(" AND ")}` : ""}
  WINDOW tries AS (${tries})
  QUALIFY position = min(position) OVER tries${common ? `\n    AND ${common}` : ""}
)`;
}

/**
 * The runs of each part together: a run is then little more than its name, and the link to the console has a limit.
 * @param {Wanted["runs"]} runs
 */
function listParts(runs) {
  /** @type {Map<string, string[]>} */
  const names = new Map();
  for (const { name, part, graded } of runs) {
    const key = `${part}, ${graded}`;
    names.set(key, [...(names.get(key) ?? []), name]);
  }
  return [...names].map(([key, some]) => `(${key}, [${quoteAll(some)}])`);
}

/**
 * A table as SQL: the file of the version that the page shows, or of the folder of the machine that made the page.
 * @param {Data} data
 * @param {"runs" | "answers"} name
 */
export function nameTable({ dataset_commit: commit }, name) {
  const folder = commit === null ? "" : `${DATASET.replace("https://huggingface.co/", "hf://")}@${commit}/`;
  return quote(`${folder}tables/${name}.parquet`);
}

/**
 * What the sources say of an answer. One that never came needs no grade.
 * @param {Opened["sources"]} sources
 * @param {Read[]} grades
 */
function readGrades(sources, grades) {
  if (grades.length === 0) return "NULL::VARCHAR AS result, NULL::VARCHAR AS fault_group";
  const cases = grades.map(({ source, when = "" }) => {
    const { graded_by, rule_sha256, grader } = /** @type {import("../data/opened.js").OpenedSource} */ (
      sources.get(source)
    );
    return graded_by === PROVISIONAL
      ? { kind: "provisional", when: `${when}a.provisional_reader = ${quote(String(grader))}` }
      : { kind: "final", when: `${when}a.final_rule_sha256 = ${quote(String(rule_sha256))}` };
  });
  const read = (/** @type {string} */ column, /** @type {string} */ last) =>
    `CASE WHEN NOT graded THEN NULL ${cases.map(({ kind, when }) => `WHEN ${when} THEN a.${kind}_${column}`).join(" ")}${last} END AS ${column}`;
  return [
    read("result", " WHEN a.error IS NOT NULL THEN 'failed'"),
    read("fault_group", " WHEN a.error IS NOT NULL THEN 'none'"),
    read("harm", ""),
  ].join(",\n         ");
}

/**
 * The worst known group of faults of the tries that count, as in `findWorst` of lines.js.
 * @param {Data} data
 */
function writeWorst(data) {
  const groups = rankWorstFirst(data).groups.flatMap((group) => (group === "none" ? [UNKNOWN, group] : [group]));
  const place = rank(groups, `coalesce(fault_group, ${quote(UNKNOWN)})`);
  const worst = `min(${place}) FILTER (WHERE graded) OVER tries`;
  return `nullif([${quoteAll(groups)}][${worst}], ${quote(UNKNOWN)}) AS fault_group`;
}
