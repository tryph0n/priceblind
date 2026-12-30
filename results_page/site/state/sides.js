/* The sides that a comparison can have: each one is a model in a round. */

import { MODEL, ROUND } from "../calc/view.js";
import { openRuns } from "../data/opened.js";
import { change } from "./change.js";
import { listValues } from "./lines.js";

/** @typedef {import("./state.js").Data} Data */
/** @typedef {import("./state.js").State} State */
/** @typedef {import("../calc/sides.js").Side} Side */

/**
 * A side, and why it cannot be compared with the other one. null: it can.
 * @typedef {Side & { why: "same" | "not_asked" | "other_shops" | null }} Choice
 */

/**
 * Every model in every round, the newest round first, for the list of a side.
 * @param {Data} data
 * @param {Side} other the side that stays
 * @returns {Choice[]}
 */
export function listSides(data, other) {
  const shopsOf = readShops(data);
  const shops = shopsOf(other);
  const findWhy = (/** @type {Side} */ side) => {
    if (side.model === other.model && side.round === other.round) return "same";
    const own = shopsOf(side);
    if (own.length === 0) return "not_asked";
    return own.some((shop) => shops.includes(shop)) ? null : "other_shops";
  };
  const rounds = listValues(data, ROUND).reverse();
  return listValues(data, MODEL).flatMap((model) =>
    rounds.map((round) => ({ model, round, why: findWhy({ model, round }) })),
  );
}

/**
 * The shops of a side: the page asks for them once for each model and each round.
 * @param {Data} data
 */
function readShops(data) {
  const runs = openRuns(data);
  return (/** @type {Side} */ { model, round }) =>
    runs.filter((run) => run.model_id === model && run.round === round).map(({ shop_id }) => shop_id);
}

/**
 * The side to begin with: the round before of the same model, else the one after, else another model in this round,
 * else the newest round of another one. null: there is no other side.
 * @param {Data} data
 * @param {Side} side
 * @returns {Side | null}
 */
export function findOther(data, side) {
  const known = listSides(data, side).filter(({ why }) => why === null);
  const rounds = listValues(data, ROUND);
  const rankOf = (/** @type {Side} */ { round }) => rounds.indexOf(round) - rounds.indexOf(side.round);
  const own = known.filter(({ model }) => model === side.model);
  const found =
    own.find((one) => rankOf(one) < 0) ??
    own.findLast((one) => rankOf(one) > 0) ??
    known.find(({ round }) => round === side.round) ??
    known[0];
  return found ? { model: found.model, round: found.round } : null;
}

/**
 * The comparison of the list that a state shows, with the same filters.
 * @param {Data} data
 * @param {State} state that of Answers
 * @param {Side | null} against null: the list alone again
 */
export function compareWith(data, state, against) {
  return change(data, state, { against, answer: null });
}
