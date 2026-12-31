/* The words of a comparison that change with its sides. A question is new, or no longer asked, and a statement is new, only
 * for one model in two rounds: between two models, neither side is after the other.
 */

import { findLabel, ROUND } from "../calc/view.js";
import { say } from "../parts/words.js";

/** @typedef {import("../calc/compare.js").Comparison} Comparison */
/** @typedef {import("../calc/compare.js").Group} Group */
/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("./comparison.js").Sides} Sides */

/**
 * "4 with a new false or dangerous statement", or the side that does not have it when the two are not one model.
 * @param {Data["words"]} words
 * @param {number} number
 * @param {Sides} sides
 */
export function nameNewFaults(words, number, { first, against }) {
  const isOneModel = first.model === against.model;
  const before = first.place === "before" ? first.name : against.name;
  return say(words, isOneModel ? "comparison.faults" : "comparison.faults_other", { number, before });
}

/**
 * The head of a group, with the number of its rows.
 * @param {Data} data
 * @param {Group} group
 * @param {{ number: number, sides: Sides, found: Comparison }} asked
 */
export function nameGroup(data, group, { number, sides: { first, against }, found }) {
  const { words } = data;
  if (group === "not_compared" && found.counts === null) return say(words, "comparison.head_not_counted", { number });
  if (group !== "only_after" && group !== "only_before") return say(words, `comparison.head_${group}`, { number });
  const asked = (group === "only_after") === (first.place === "after") ? first : against;
  if (first.model !== against.model) return say(words, "comparison.head_only", { number, side: asked.name });
  const word = group === "only_after" ? "comparison.head_new" : "comparison.head_gone";
  return say(words, word, { number, round: findLabel(data, ROUND, found.after.round) });
}
