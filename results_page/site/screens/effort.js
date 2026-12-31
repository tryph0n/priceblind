/* The words of an effort. */

import { NOT_SET } from "../calc/efforts.js";
import { EFFORT, findLabel } from "../calc/view.js";
import { say } from "../parts/words.js";

/**
 * "High", or "Not set by the run (medium by default)".
 * @param {import("../data/load.js").Data} data
 * @param {import("../calc/efforts.js").Effort} held
 */
export function nameEffort(data, { effort, effort_by_default }) {
  const name = findLabel(data, EFFORT, effort);
  if (effort_by_default === null) return name;
  const by_default = say(data.words, `effort.name_${effort_by_default}`);
  return say(data.words, "effort.with_default", { effort: name, by_default });
}

/**
 * "medium, then high": the effort of a model before a round, and in this round.
 * @param {import("../data/load.js").Data} data
 * @param {NonNullable<import("../calc/changes.js").Change["effort"]>} change
 */
export function nameEffortChange(data, { before, now }) {
  const [first, last] = [before, now].map((held) => nameEffort(data, held).toLowerCase());
  return say(data.words, "effort.change", { before: first, now: last });
}

/**
 * What the box of a point says of the effort of its model. Nothing when neither the run nor the documentation of the
 * provider gives one.
 * @param {import("../data/load.js").Data} data
 * @param {import("../calc/efforts.js").Effort} held
 */
export function describeEffort(data, held) {
  const { effort, effort_by_default } = held;
  if (effort_by_default !== null) {
    const by_default = say(data.words, `effort.name_${effort_by_default}`);
    return [say(data.words, "effort.provider_uses", { by_default })];
  }
  if (effort === NOT_SET) return [];
  return [say(data.words, "effort.of_model", { effort: nameEffort(data, held).toLowerCase() })];
}
