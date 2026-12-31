/* The side that a comparison begins with. Only the list of answers asks for it, so Explore does not load it. */

import { findRepeated } from "../calc/repeats.js";
import { leaveRepeats, ROUND } from "../calc/view.js";
import { listValues } from "./lines.js";
import { listSides } from "./sides.js";

/** @typedef {import("./state.js").Data} Data */
/** @typedef {import("../calc/sides.js").Side} Side */

/**
 * The side to begin with: for a repeat, the round that it asks again, also when another program was tested between the
 * two. Else the round before of the same model, else the one after, else another model in this round, else the newest
 * round of another one. A repeat only when there is nothing else. null: there is no other side.
 * @param {Data} data
 * @param {Side} side
 * @returns {Side | null}
 */
export function findOther(data, side) {
  const sides = listSides(data, side).filter(({ why }) => why === null);
  const known = leaveRepeats(data, sides, ({ round }) => round);
  const rounds = listValues(data, ROUND);
  const rankOf = (/** @type {Side} */ { round }) => rounds.indexOf(round) - rounds.indexOf(side.round);
  const own = known.filter(({ model }) => model === side.model);
  const repeated = findRepeated(data, side.round, [side.model]);
  const found =
    own.find(({ round }) => round === repeated) ??
    own.find((one) => rankOf(one) < 0) ??
    own.findLast((one) => rankOf(one) > 0) ??
    known.find(({ round }) => round === side.round) ??
    known[0];
  return found ? { model: found.model, round: found.round } : null;
}
