/* The side that a comparison begins with. Only the list of answers asks for it, so Explore does not load it. */

import { compare } from "../calc/compare.js";
import { findRepeated } from "../calc/repeats.js";
import { leaveRepeats, ROUND } from "../calc/view.js";
import { listValues } from "./lines.js";
import { listSides } from "./sides.js";

/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../calc/sides.js").Side} Side */
/** @typedef {import("../calc/view.js").View["filters"]} Filters */

/**
 * The side to begin with: the first of the others that gives a count. For a repeat, the round that it asks again, also
 * when another program was tested between the two. Else the round before of the same model, else the one after, else
 * another model in this round, else the newest round of another one. A repeat only when there is nothing else. When no
 * side gives a count, the first of this order, and the comparison says why. null: there is no other side.
 * @param {Opened} opened
 * @param {Side} side
 * @param {Filters} filters those of the list, which the comparison keeps
 * @returns {Side | null}
 */
export function findOther(opened, side, filters) {
  const others = listOthers(opened.data, side);
  const isCounted = (/** @type {Side} */ against) => {
    const found = compare(opened, { first: side, against, filters });
    if (found.problem !== null || found.counts === null) return false;
    const { better, worse, moved, same } = found.counts;
    return better + worse + moved + same > 0; // else no question was asked on both sides in the same words
  };
  return others.find(isCounted) ?? others[0] ?? null;
}

/**
 * The other sides that can be compared, the best to begin with first.
 * @param {Data} data
 * @param {Side} side
 * @returns {Side[]}
 */
function listOthers(data, side) {
  const sides = listSides(data, side).filter(({ why }) => why === null);
  const known = leaveRepeats(data, sides, ({ round }) => round);
  const rounds = listValues(data, ROUND);
  const rankOf = (/** @type {Side} */ { round }) => rounds.indexOf(round) - rounds.indexOf(side.round);
  const own = known.filter(({ model }) => model === side.model);
  const repeated = findRepeated(data, side.round, side.model);
  const ordered = [
    ...own.filter(({ round }) => round === repeated),
    ...own.filter((one) => rankOf(one) < 0),
    ...own.filter((one) => rankOf(one) > 0).reverse(),
    ...known.filter(({ round }) => round === side.round),
    ...known,
  ];
  const keys = new Set();
  return ordered.flatMap(({ model, round }) => {
    const key = `${model}\n${round}`;
    if (keys.has(key)) return [];
    keys.add(key);
    return [{ model, round }];
  });
}
