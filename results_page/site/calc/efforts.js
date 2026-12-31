/* The effort of a model: how much it was asked to work on each answer. Only this module says which run had which. */

import { openRuns } from "../data/opened.js";
import { EFFORT, findFilter } from "./view.js";

/** The value of `effort` for a run that set none: `NOT_SET` of results_page/efforts.py. */
export const NOT_SET = "not_set";

/**
 * The effort of a run. `effort` is a value of the filter `effort`. `effort_by_default`: the one that the provider uses
 * for a run that set none, or null.
 * @typedef {Pick<import("../data/load.js").Run, "effort" | "effort_by_default">} Effort
 */

/**
 * The effort of a model in a round. All its runs there have the same one: `make_rounds` of results_page/rounds.py gives
 * each effort a round of its own.
 * @param {import("../data/load.js").Data} data
 * @param {string} model
 * @param {string} round
 * @returns {Effort}
 */
export function readEffort(data, model, round) {
  const run = openRuns(data).find((one) => one.model_id === model && one.round === round);
  if (!run) throw new Error(`The round ${round} did not ask ${model}`);
  return { effort: run.effort, effort_by_default: run.effort_by_default };
}

/**
 * Do the runs of the data have more than one effort? Else the effort tells no round from another.
 * @param {import("../data/load.js").Data} data
 */
export function hasSeveralEfforts(data) {
  return findFilter(data, EFFORT).values.length > 1;
}

/**
 * The effort of a run as one text, for a condition.
 * @param {Effort} run
 */
export function joinEffort({ effort, effort_by_default }) {
  return [effort, effort_by_default].filter(Boolean).join(" ");
}

/**
 * The effort that `joinEffort` wrote.
 * @param {string} text
 * @returns {Effort}
 */
export function splitEffort(text) {
  const [effort, by_default = null] = text.split(" ");
  return { effort, effort_by_default: by_default };
}
