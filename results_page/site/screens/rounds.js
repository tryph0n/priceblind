/* The rounds: their strip, where Answers chooses one and Explore filters, and their words. */

import { listRepeated } from "../calc/repeats.js";
import { formatDay } from "../calc/summary.js";
import { findFilter, findLabel, isRepeat, MODEL, ROUND } from "../calc/view.js";
import { el } from "../parts/dom.js";
import { makeCell } from "../parts/options.js";
import { joinWords, say } from "../parts/words.js";
import { countSeries } from "../state/settle.js";
import { nameEfforts } from "./effort.js";

/** @typedef {import("../data/load.js").Data} Data */

/**
 * One cell for each round of the data, with its key. A cell is too small for more than a number, so a sentence under the
 * strip says which ones are repeats. `nameRepeats` writes both for the models that the page shows: a repeat can ask
 * another round again for another model.
 * @param {Data} data
 * @param {import("../parts/options.js").Type} type
 * @param {string} list the name of the list
 */
export function makeStrip(data, type, list) {
  const cells = findFilter(data, ROUND).values.map(({ key, label: number }) => {
    return { key, label: say(data.words, "choices.round_number", { number }), ...makeCell(type, list, number) };
  });
  const repeats = el("p", { class: "only" });
  const nameRepeats = (/** @type {string[]} */ models) => {
    for (const { key, name } of cells) {
      const day = describeDay(data, key, models);
      name.textContent = say(data.words, "choices.round_day", { number: findLabel(data, ROUND, key), day });
    }
    repeats.textContent = cells.flatMap(({ key }) => sayRepeat(data, key, models)).join(" ");
  };
  const hasRepeat = cells.some(({ key }) => isRepeat(data, key));
  const strip = el("div", { class: "strip" }, ...cells.map(({ node }) => node));
  return { nodes: [strip, ...(hasRepeat ? [repeats] : [])], cells, nameRepeats };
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
 * "Round 3 is a repeat of round 1.", or of "round 1 and round 2" when its models repeat different ones. Nothing for a
 * round that is not a repeat.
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
  const repeated = listRepeated(data, key, models);
  const isKnown = repeated.length > 0 && repeated.every(([again]) => again !== null);
  return [...sayRepeat(data, key, models), ...(isKnown ? [say(data.words, "choices.why_repeat")] : [])];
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
  return listRepeated(data, key, models).flatMap(([again, its]) => {
    if (again === null) return [];
    const fewer = its.filter((model) => {
      const [asked, before] = [key, again].map((round) => countSeries(data, { model, round }));
      return models.includes(model) && asked < Math.min(before, series ?? before);
    });
    if (fewer.length === 0) return [];
    const names = joinWords(fewer.map((model) => findLabel(data, MODEL, model)));
    return [say(data.words, "choices.fewer_tries", { models: names, round: findLabel(data, ROUND, again) })];
  });
}

/**
 * The round of a view that shows one alone, with the effort of its models: "Round 8. Effort: high.". For a repeat, what
 * it is.
 * @param {Data} data
 * @param {string} key
 * @param {string[]} models
 */
export function introduceRound(data, key, models) {
  const efforts = nameEfforts(data, key, models);
  return [
    ...(isRepeat(data, key)
      ? explainRepeat(data, key, models)
      : [say(data.words, "explore.one_round_of", { round: findLabel(data, ROUND, key) })]),
    ...(efforts === null ? [] : [say(data.words, "effort.of_round", { efforts })]),
  ].join(" ");
}

/**
 * @param {Data} data
 * @param {string} key
 * @param {string[]} [models]
 */
function nameRepeat(data, key, models) {
  const rounds = listRepeated(data, key, models).map(([again]) =>
    again === null ? say(data.words, "choices.older_round") : namePlace(data, ROUND, again),
  );
  return rounds.length === 0 ? [] : [say(data.words, "choices.repeat_of", { rounds: joinWords(rounds) })];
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
