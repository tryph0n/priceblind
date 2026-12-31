/* The rounds: their strip, where Answers chooses one and Explore filters, and their words. */

import { findRepeated } from "../calc/repeats.js";
import { formatDay } from "../calc/summary.js";
import { findFilter, findLabel, isRepeat, MODEL, ROUND } from "../calc/view.js";
import { el } from "../parts/dom.js";
import { makeCell } from "../parts/options.js";
import { joinWords, say } from "../parts/words.js";
import { countSeries } from "../state/settle.js";

/** @typedef {import("../data/load.js").Data} Data */

/**
 * One cell for each round of the data, with its key. A cell is too small for more than a number, so a sentence under the
 * strip says which ones are repeats.
 * @param {Data} data
 * @param {import("../parts/options.js").Type} type
 * @param {string} list the name of the list
 */
export function makeStrip(data, type, list) {
  const cells = findFilter(data, ROUND).values.map(({ key, label: number }) => {
    const name = say(data.words, "choices.round_day", { number, day: describeDay(data, key) });
    return { key, label: say(data.words, "choices.round_number", { number }), ...makeCell(type, list, number, name) };
  });
  const repeats = cells.flatMap(({ key }) => sayRepeat(data, key));
  return {
    nodes: [
      el("div", { class: "strip" }, ...cells.map(({ node }) => node)),
      ...(repeats.length === 0 ? [] : [el("p", { class: "only" }, repeats.join(" "))]),
    ],
    cells,
  };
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

/**
 * The day of a round, where the page tells a round from the others: "6 Mar 2027, a repeat of round 1". Without this, a
 * reader takes a repeat for a round of a new version.
 * @param {Data} data
 * @param {string} key
 * @param {string[]} [models] those that the page shows there
 */
export function describeDay(data, key, models) {
  return [findDay(data, key), ...nameRepeat(data, key, models)].join(", ");
}

/**
 * "Round 3 is a repeat of round 1.", or nothing for a round that is not a repeat.
 * @param {Data} data
 * @param {string} key
 * @param {string[]} [models]
 */
export function sayRepeat(data, key, models) {
  const number = findLabel(data, ROUND, key);
  return nameRepeat(data, key, models).map((repeat) => say(data.words, "choices.is_repeat", { number, repeat }));
}

/**
 * The same, with what a repeat is, for a visitor who sees its figures.
 * @param {Data} data
 * @param {string} key
 * @param {string[]} [models]
 */
export function explainRepeat(data, key, models) {
  const why = findRepeated(data, key, models) === null ? [] : [say(data.words, "choices.why_repeat")];
  return [...sayRepeat(data, key, models), ...why];
}

/**
 * "8 rounds", or "2 rounds and 1 repeat": a repeat is no new round of the program.
 * @param {Data["words"]} words
 * @param {Pick<Data["rounds"][number], "repeat">[]} rounds
 */
export function countRounds(words, rounds) {
  const repeats = rounds.filter(({ repeat }) => repeat > 0).length;
  const own = rounds.length - repeats;
  const write = (/** @type {number} */ number, /** @type {"round" | "repeat"} */ name) =>
    number === 1 ? say(words, `choices.one_${name}`) : say(words, `choices.${name}s`, { number });
  return joinWords([
    ...(own > 0 || repeats === 0 ? [write(own, "round")] : []),
    ...(repeats > 0 ? [write(repeats, "repeat")] : []),
  ]);
}

/**
 * That a repeat asked some of these models fewer times than its round did: a fault of one try in three is then missed
 * more often, and the lower share looks like an improvement.
 * @param {Data} data
 * @param {string} key
 * @param {string[]} models
 * @param {number | null} [series] how many series count in the round. null: all of them
 */
export function sayFewerTries(data, key, models, series = null) {
  const again = findRepeated(data, key, models);
  if (again === null) return [];
  const fewer = models.filter((model) => {
    const [asked, before] = [key, again].map((round) => countSeries(data, { model, round }));
    return asked > 0 && asked < Math.min(before, series ?? before);
  });
  if (fewer.length === 0) return [];
  const names = joinWords(fewer.map((model) => findLabel(data, MODEL, model)));
  return [say(data.words, "choices.fewer_tries", { models: names, round: findLabel(data, ROUND, again) })];
}

/**
 * The round of a view that shows one alone: "Round 8.", or what a repeat is.
 * @param {Data} data
 * @param {string} key
 * @param {string[]} models
 */
export function introduceRound(data, key, models) {
  if (isRepeat(data, key)) return explainRepeat(data, key, models).join(" ");
  return say(data.words, "explore.one_round_of", { round: findLabel(data, ROUND, key) });
}

/**
 * @param {Data} data
 * @param {string} key
 * @param {string[]} [models]
 */
function nameRepeat(data, key, models) {
  if (!isRepeat(data, key)) return [];
  const again = findRepeated(data, key, models);
  if (again === null) return [say(data.words, "choices.repeat")];
  return [say(data.words, "choices.repeat_of", { round: findLabel(data, ROUND, again) })];
}

/**
 * The words of a place along the bottom: "round 8", or the name of a shop.
 * @param {Data} data
 * @param {string} along
 * @param {string} at
 */
export function namePlace(data, along, at) {
  const label = findLabel(data, along, at);
  return along === ROUND ? say(data.words, "choices.round_number", { number: label }) : label;
}
