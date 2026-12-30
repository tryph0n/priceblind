/* The ways in to a comparison: from the point of the chart, and from a list of answers. */

import { findLabel, ROUND } from "../calc/view.js";
import { el } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { write } from "../state/address.js";
import { compareWith, findOther, listSides } from "../state/sides.js";

/** @typedef {import("../calc/changes.js").Change} Change */
/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../state/state.js").State} State */

/**
 * The link of a list to the comparison, whose title then holds the lists of the sides. When there is no other side, a
 * sentence says what is needed.
 * @param {Data} data
 * @param {State} state that of Answers, with its model and its round
 */
export function drawOpening(data, state) {
  const other = findOther(data, { model: String(state.model), round: String(state.round) });
  if (other === null) return el("span", { class: "quiet" }, say(data.words, "comparison.none_to_open"));
  const href = write(data, compareWith(data, state, other));
  return el("a", { id: "compare", href }, say(data.words, "comparison.open"));
}

/**
 * "Compare with round 7", for a point of the chart: the round before that asked this model. Nothing for its first one.
 * @param {Data} data
 * @param {State} state that of the answers of the point
 * @param {Change[]} changes those of the models of the chart
 */
export function drawRoundOpening(data, state, changes) {
  const { model, round } = state;
  const since = changes.find((one) => one.model === model && one.at === round)?.since;
  if (model === null || round === null || since === undefined) return [];
  const canCompare = listSides(data, { model, round }).some((side) => {
    return side.model === model && side.round === since && side.why === null;
  });
  if (!canCompare) return [];
  const href = write(data, compareWith(data, state, { model, round: since }));
  const name = say(data.words, "comparison.open_round", { round: findLabel(data, ROUND, since) });
  return [el("a", { class: "action", id: "compare-rounds", href }, name)];
}
