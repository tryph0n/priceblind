/* The conditions of a side: all that can change its results, but for the questions one by one. */

import { keepCells } from "./cells.js";
import { findLabel, MODEL, ROUND, SHOP } from "./view.js";

/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../data/opened.js").OpenedRun} Run */

/**
 * A model in a round, and whose grades are read. null: nobody graded it. shops: the only ones to read, else all.
 * @typedef {{ model: string, round: string, source: string | null, shops?: string[] }} ReadSide
 */

/** The conditions, in the order of the page: the model and its settings, the test, then the grades. */
export const CONDITIONS = /** @type {const} */ ([
  "asked",
  "served",
  "options",
  "timeout",
  "provider",
  "serving",
  "program",
  "catalogue",
  "questions",
  "graders",
  "rule",
]);

/** @typedef {typeof CONDITIONS[number]} Condition */

/** The settings that do not move when a round is asked again: only what is behind the name of the model can. */
export const SETTINGS = /** @type {Condition[]} */ (["asked", "options", "timeout", "provider", "serving", "program"]);

/**
 * What each run says of a condition. An empty text: it says nothing.
 * @type {Partial<Record<Condition, (run: Run) => string[]>>}
 */
const OF_RUN = {
  asked: (run) => [run.model_asked],
  served: (run) => run.served,
  options: (run) => [run.model_options],
  timeout: (run) => [run.timeout === null ? "" : String(run.timeout)],
  provider: (run) => [[run.provider, run.host].filter(Boolean).join(", ")],
  serving: (run) => [run.serving ?? ""],
  program: (run) => [run.program_sha256],
  catalogue: (run) => [`${run.shop_id} ${run.shop_sha256}`],
};

/**
 * Whether two sides are the same test: the same settings and the same files of the shops, in each shop that both asked.
 * @param {Run[]} runs those of one side
 * @param {Run[]} others those of the other one
 */
export function isSameTest(runs, others) {
  const read = (/** @type {Run} */ run) =>
    [...SETTINGS, /** @type {const} */ ("catalogue")].flatMap((name) => OF_RUN[name]?.(run)).join("\n") +
    run.questions_sha256;
  const pairs = runs.flatMap((run) => others.filter((one) => one.shop_id === run.shop_id).map((one) => [run, one]));
  return pairs.length > 0 && pairs.every(([run, one]) => read(run) === read(one));
}

/**
 * The values of each condition of a side, each once and in order. A question has its index as its value.
 * @param {Opened} opened
 * @param {ReadSide} side
 * @returns {Record<Condition, string[]>}
 */
export function readConditions(opened, { model, round, source, shops = [] }) {
  const cells = keepCells(opened, { [MODEL]: [model], [ROUND]: [round], [SHOP]: shops });
  const runs = cells.flatMap((cell) => cell.runs.map((index) => opened.runs[index]));
  const { graded_by = "", rule_sha256 = null, grader = null } = opened.sources.get(source ?? "") ?? {};
  const read = (/** @type {Condition} */ name) => {
    if (name === "questions") return cells.flatMap(({ asked }) => [...asked.keys()].map(String));
    if (name === "graders") return [[graded_by, grader].filter(Boolean).join(" ")];
    if (name === "rule") return [rule_sha256 ?? ""];
    return runs.flatMap((run) => OF_RUN[name]?.(run) ?? []);
  };
  const values = CONDITIONS.map((name) => [name, [...new Set(read(name))].filter(Boolean).sort()]);
  return /** @type {Record<Condition, string[]>} */ (Object.fromEntries(values));
}

/**
 * The conditions of two sides, in three parts. `unknown`: a side does not know its value, so nobody can compare it. Only
 * the model that a provider names is ever so: `is_served_by_another` of results_page/rounds.py has the same rule.
 * @param {Record<Condition, string[]>} one
 * @param {Record<Condition, string[]>} other
 * @returns {{ differ: Condition[], unknown: Condition[], alike: Condition[] }}
 */
export function sortConditions(one, other) {
  const isUnknown = (/** @type {Condition} */ name) =>
    name === "served" && (one.served.length === 0 || other.served.length === 0);
  const isAlike = (/** @type {Condition} */ name) => one[name].join("\n") === other[name].join("\n");
  const known = CONDITIONS.filter((name) => !isUnknown(name));
  return {
    differ: known.filter((name) => !isAlike(name)),
    unknown: CONDITIONS.filter(isUnknown),
    alike: known.filter(isAlike),
  };
}

/**
 * Who graded, as `readConditions` gives it: the kind of grader, then the name of an AI that graded alone.
 * @param {string} value
 */
export function readGrader(value) {
  const [graded_by, ...name] = value.split(" ");
  return { graded_by, grader: name.length > 0 ? name.join(" ") : null };
}

/**
 * A catalogue as `readConditions` gives it: the name of its shop, and its hash.
 * @param {Opened["data"]} data
 * @param {string} value
 */
export function readCatalogue(data, value) {
  const at = value.lastIndexOf(" ");
  return { shop: findLabel(data, SHOP, value.slice(0, at)), hash: value.slice(at + 1) };
}
