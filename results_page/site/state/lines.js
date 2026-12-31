/* The lines of the chart, as far as the choices give them, and the mark that each one keeps. */

import { chooseRuns, readRun } from "../calc/cells.js";
import { findFilter, isKept, MODEL } from "../calc/view.js";
import { openRuns } from "../data/opened.js";

/** @typedef {import("./state.js").Data} Data */

/**
 * The values of a filter, in the order of the page.
 * @param {Data} data
 * @param {string} key
 */
export function listValues(data, key) {
  return findFilter(data, key).values.map((value) => value.key);
}

/**
 * The values of a filter that the ticked models have in the runs that the visitor kept: one line for each, or one place
 * along the axis for each. A ticked model is always a line, because its mark is beside its name.
 * @param {Data} data
 * @param {{ models: string[], filters: Record<string, string[]> }} kept
 * @param {string} key
 */
export function listShown(data, { models, filters }, key) {
  if (key === MODEL || models.length === 0) return models; // a filter with no value would keep all
  const isRunKept = chooseRuns(data, { ...filters, [MODEL]: models });
  const runs = openRuns(data);
  const { reads, column } = findFilter(data, key);
  const held = new Set(
    reads === "run"
      ? runs.filter(isRunKept).map((run) => readRun(run, column))
      : readColumn(data, column).filter((_, index) => isRunKept(runs[data.answers.run[index]])),
  );
  return listValues(data, key).filter((value) => held.has(value) && isKept(filters[key], value));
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
