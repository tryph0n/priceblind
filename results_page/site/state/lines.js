/* The lines of the chart, as far as the choices give them, and the mark that each one keeps. */

import { MODEL, ROUND } from "./state.js";

/** @typedef {import("./state.js").Data} Data */

/**
 * The values of a filter, in the order of the page.
 * @param {Data} data
 * @param {string} key
 */
export function listValues(data, key) {
  const filter = data.filters.find((one) => one.key === key);
  if (!filter) throw new Error(`The page has no filter ${key}`);
  return filter.values.map((value) => value.key);
}

/**
 * The values of a filter that the ticked models have in the runs that the visitor kept: one line for each, or one place
 * along the axis for each. A ticked model is always a line, because its mark is beside its name.
 * @param {Data} data
 * @param {{ models: string[], filters: Record<string, string[]> }} kept
 * @param {string} key
 */
export function listShown(data, { models, filters }, key) {
  if (key === MODEL) return models;
  const ofRuns = data.filters.filter((one) => one.reads === "run" && filters[one.key]);
  const isKept = data.runs.map(
    (run) =>
      models.includes(run.model_id) &&
      ofRuns.every((one) => filters[one.key].includes(readRun(data, run, one.key, one.column))),
  );
  const { column, reads } = data.filters.find((one) => one.key === key) ?? {};
  const held = new Set(
    reads === "run"
      ? data.runs.filter((_, index) => isKept[index]).map((run) => readRun(data, run, key, String(column)))
      : readColumn(data, String(column)).filter((_, index) => isKept[data.answers.run[index]]),
  );
  return listValues(data, key).filter((value) => held.has(value) && (filters[key] ?? [value]).includes(value));
}

/**
 * The value of a run for a filter. A run holds the index of its round, and a filter its key.
 * @param {Data} data
 * @param {Data["runs"][number]} run
 * @param {string} key
 * @param {string} column
 */
function readRun(data, run, key, column) {
  return key === ROUND ? data.rounds[run.round].key : /** @type {Record<string, any>} */ (run)[column];
}

/**
 * A column of the answers.
 * @param {Data} data
 * @param {string} column
 * @returns {string[]}
 */
function readColumn(data, column) {
  return /** @type {Record<string, any>} */ (data.answers)[column];
}

/**
 * The mark of each line: its own as long as the line stays, so that no line changes its colour when another one goes,
 * and the first free one when the line comes. With too many lines no chart is drawn, so a new line gets none.
 * @param {Record<string, number>} marks those of before
 * @param {string[]} lines
 * @param {number} most how many marks there are
 * @returns {Record<string, number>}
 */
export function giveMarks(marks, lines, most) {
  const free = new Set(Array(most).keys());
  /** @type {Map<string, number>} */
  const given = new Map();
  for (const line of lines) {
    if (Object.hasOwn(marks, line) && free.delete(marks[line])) given.set(line, marks[line]);
  }
  if (lines.length > most) return Object.fromEntries(given);
  for (const line of lines.filter((one) => !given.has(one))) {
    const [first] = free;
    free.delete(first);
    given.set(line, first);
  }
  return Object.fromEntries(given);
}
