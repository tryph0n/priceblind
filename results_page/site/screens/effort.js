/* The words of an effort. */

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
