/* What the sides of a comparison have in common: the shops, the number of series, and the source of the grades. */

import { chooseRuns, findSource, keepCells } from "./cells.js";
import { makeLines } from "./lines.js";
import { findChosenSource, isKept, MODEL, ROUND, SHOP, SOURCE } from "./view.js";

/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./view.js").View} View */

/** @typedef {{ model: string, round: string }} Side */

/**
 * Why nothing is counted:
 * - `no_grade`: a side has no grade.
 * - `source`: not the same persons or AI graders gave the grades.
 * - `rule`: the grading rule is not the same.
 * - `not_chosen`: neither side has the source that the visitor chose. Both have the same other one.
 * @typedef {"no_grade" | "source" | "rule" | "not_chosen"} NotCounted
 */

/**
 * The shops to compare: all those that the filters keep, but for the ones that they hide on the first side. None when
 * they keep nothing there.
 * @param {Opened} opened
 * @param {Side} first
 * @param {View["filters"]} filters
 */
export function listShops(opened, first, filters) {
  const ofFirst = { [MODEL]: [first.model], [ROUND]: [first.round] };
  const isShown = chooseRuns(opened.data, { ...filters, ...ofFirst });
  const asked = keepCells(opened, ofFirst);
  if (!asked.some(({ run }) => isShown(run))) return [];
  const hidden = new Set(asked.filter(({ run }) => !isShown(run)).map(({ run }) => run.shop_id));
  const shops = new Set(opened.cells.map(({ run }) => run.shop_id));
  return [...shops].filter((shop) => !hidden.has(shop) && isKept(filters[SHOP], shop));
}

/**
 * The two sides in the order of their rounds. In one round neither is newer, and the first side comes last.
 * @param {Opened} opened
 * @param {Side} first what the visitor reads
 * @param {Side} against
 * @returns {{ order: [Side, Side], isFirstAfter: boolean }}
 */
export function orderSides({ data }, first, against) {
  const last = data.rounds.findLast(({ key }) => key === first.round || key === against.round);
  const isFirstAfter = last?.key === first.round;
  return { order: isFirstAfter ? [against, first] : [first, against], isFirstAfter };
}

/**
 * The question lines of each side, with the same number of series, so that a model that was asked more often does not
 * have more faults.
 * @param {Opened} opened
 * @param {Side[]} sides
 * @param {View["filters"]} filters what else each side keeps. The one on the source is a wish: see `findSources`
 */
export function readSides(opened, sides, filters) {
  const kept = sides.map(({ model, round }) => ({ ...filters, [MODEL]: [model], [ROUND]: [round] }));
  const sources = findSources(opened, kept, findChosenSource(filters));
  const ask = (/** @type {number | null} */ series) =>
    kept.map((side, index) => {
      const source = sources[index] === null ? [] : [sources[index]];
      // A view needs these three, and no question line changes with them.
      const drawn = { measure: opened.data.measures[0].key, along: ROUND, split_by: MODEL };
      return makeLines(opened, { ...drawn, filters: { ...side, source }, all_questions: true, series });
    });
  const known = ask(null).flatMap(({ series }) => series ?? []);
  const series = known.length > 0 ? Math.min(...known) : null;
  return { sources, series, lines: ask(series).map(({ lines }) => lines) };
}

/**
 * The source of each side: the one that the visitor chose, or that of the newest round, which all its models give
 * together. A side that does not have it keeps its own.
 * @param {Opened} opened
 * @param {View["filters"][]} sides
 * @param {string | null} chosen
 */
function findSources(opened, sides, chosen) {
  /** @type {View["filters"][]} */
  const own = sides.map((side) => ({ ...side, [SOURCE]: [] }));
  const newest = opened.data.rounds.findLast(({ key }) => own.some((side) => side[ROUND][0] === key));
  const after = own.filter((side) => side[ROUND][0] === newest?.key);
  const wanted = chosen ?? findSource(opened, { ...after[0], [MODEL]: after.flatMap((side) => side[MODEL]) });
  return own.map((side) => {
    const hasWanted = wanted !== null && keepCells(opened, side).some(({ sources }) => sources.has(wanted));
    return hasWanted ? wanted : findSource(opened, side);
  });
}

/**
 * Why the grades of the two sides cannot be counted together, or null.
 * @param {Opened} opened
 * @param {(string | null)[]} sources
 * @param {string | null} chosen
 * @returns {NotCounted | null}
 */
export function findDifference(opened, [before, after], chosen) {
  if (before === null || after === null) return "no_grade";
  if (before === after) return chosen === null || chosen === after ? null : "not_chosen";
  const [one, other] = [opened.sources.get(before), opened.sources.get(after)];
  return one?.graded_by === other?.graded_by && one?.rule_sha256 !== other?.rule_sha256 ? "rule" : "source";
}
