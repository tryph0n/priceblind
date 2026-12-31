/* The words of an effort. */

import { NOT_SET, readEffort } from "../calc/efforts.js";
import { EFFORT, findLabel, MODEL } from "../calc/view.js";
import { openRuns } from "../data/opened.js";
import { joinWords, say } from "../parts/words.js";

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
 * The efforts of some models in one round: "medium", or "high for A and medium for B" when they are not the same. A model
 * that the round did not ask has none, nor has one whose effort nobody knows. null: there is none to say.
 * @param {import("../data/load.js").Data} data
 * @param {string} round
 * @param {string[]} models
 */
export function nameEfforts(data, round, models) {
  const runs = openRuns(data).filter((run) => run.round === round);
  const asked = models.filter((model) => runs.some(({ model_id }) => model_id === model));
  /** @type {Map<string, string[]>} */
  const found = new Map();
  for (const model of asked) {
    const held = readEffort(data, model, round);
    if (held.effort === NOT_SET && held.effort_by_default === null) continue;
    const name = nameEffort(data, held).toLowerCase();
    found.set(name, [...(found.get(name) ?? []), findLabel(data, MODEL, model)]);
  }
  if (found.size === 0) return null;
  const [[first, its]] = found;
  if (its.length === asked.length) return first;
  return joinWords(
    [...found].map(([effort, names]) => say(data.words, "effort.for_models", { effort, models: joinWords(names) })),
  );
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

/**
 * What Answers says of the effort in the round that it shows. Nothing for a model whose runs never set one: there, no
 * other effort can be mistaken for it.
 * @param {import("../data/load.js").Data} data
 * @param {string} model
 * @param {string} round
 */
export function describeRoundEffort(data, model, round) {
  const runs = openRuns(data).filter((run) => run.model_id === model);
  const held = runs.find((run) => run.round === round);
  if (!held || runs.every((run) => run.effort === NOT_SET)) return [];
  const said = describeEffort(data, held);
  return said.length > 0 ? said : [say(data.words, "effort.not_set")];
}
