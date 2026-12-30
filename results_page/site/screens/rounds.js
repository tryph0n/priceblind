/* The strip of the rounds: Answers chooses one in it, and Explore filters with it. */

import { formatDay } from "../calc/summary.js";
import { findFilter, ROUND } from "../calc/view.js";
import { el } from "../parts/dom.js";
import { makeCell } from "../parts/options.js";
import { say } from "../parts/words.js";

/** @typedef {import("../data/load.js").Data} Data */

/**
 * One cell for each round of the data, with its key.
 * @param {Data} data
 * @param {import("../parts/options.js").Type} type
 * @param {string} list the name of the list
 */
export function makeStrip(data, type, list) {
  const cells = findFilter(data, ROUND).values.map(({ key, label: number }) => {
    const name = say(data.words, "choices.round_day", { number, day: findDay(data, key) });
    return { key, label: say(data.words, "choices.round_number", { number }), ...makeCell(type, list, number, name) };
  });
  return { node: el("div", { class: "strip" }, ...cells.map(({ node }) => node)), cells };
}

/**
 * The day of a round: "5 Jan 2027", or "5 Jan" without its year.
 * @param {Data} data
 * @param {string} key
 * @param {boolean} [hasYear]
 */
export function findDay(data, key, hasYear) {
  const round = data.rounds.find((one) => one.key === key);
  if (!round) throw new Error(`The data have no round ${key}`);
  return formatDay(round.started_at, hasYear);
}
