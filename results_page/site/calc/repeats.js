/* Which round a repeat asks again. The data do not name it: it is the last round before it that is the same test. */

import { openRuns } from "../data/opened.js";
import { joinEffort } from "./efforts.js";
import { isRepeat } from "./view.js";

/** @typedef {import("../data/opened.js").OpenedRun} Run */
/** @typedef {import("./conditions.js").Condition} Condition */

/** The settings that do not move when a round is asked again: only what is behind the name of the model can. */
export const SETTINGS = /** @type {Condition[]} */ ([
  "asked",
  "effort",
  "api",
  "options",
  "timeout",
  "provider",
  "serving",
  "program",
]);

/**
 * What each run says of a condition. An empty text: it says nothing.
 * @type {Partial<Record<Condition, (run: Run) => string[]>>}
 */
export const OF_RUN = {
  asked: (run) => [run.model_asked],
  served: (run) => run.served,
  effort: (run) => [joinEffort(run)],
  api: (run) => [run.api],
  options: (run) => [run.other_options],
  timeout: (run) => [run.timeout === null ? "" : String(run.timeout)],
  provider: (run) => [[run.provider, run.host].filter(Boolean).join(", ")],
  serving: (run) => [run.serving ?? ""],
  program: (run) => [run.program_sha256],
  catalogue: (run) => [`${run.shop_id} ${run.shop_sha256}`],
};

/**
 * The rounds that a repeat asks again, each with its models: two models can repeat different ones, when one of them got
 * other settings in between. Nothing for a round that is not a repeat.
 * @param {import("../data/load.js").Data} data
 * @param {string} round
 * @param {string[]} [models] to look at these alone, when the repeat asked one of them
 * @returns {[round: string | null, models: string[]][]} null: the data do not have this round
 */
export function listRepeated(data, round, models = []) {
  if (!isRepeat(data, round)) return [];
  const runs = openRuns(data).filter((run) => run.round === round);
  const asked = [...new Set(runs.map(({ model_id }) => model_id))];
  const kept = asked.filter((model) => models.includes(model));
  /** @type {Map<string | null, string[]>} */
  const found = new Map();
  for (const model of kept.length > 0 ? kept : asked) {
    const again = findRepeated(data, round, model);
    found.set(again, [...(found.get(again) ?? []), model]);
  }
  return [...data.rounds.map(({ key }) => key), null].flatMap((key) => {
    const its = found.get(key);
    return its ? [[key, its]] : [];
  });
}

/**
 * The round that a repeat asks again for a model. null: it is not a repeat, or the data do not have this round.
 * @param {import("../data/load.js").Data} data
 * @param {string} round
 * @param {string} model
 */
export function findRepeated(data, round, model) {
  if (!isRepeat(data, round)) return null;
  const runs = openRuns(data).filter(({ model_id }) => model_id === model);
  const runsOf = (/** @type {string} */ key) => runs.filter((run) => run.round === key);
  const again = runsOf(round);
  const keys = data.rounds.map(({ key }) => key);
  const before = keys.slice(0, keys.indexOf(round)).filter((key) => !isRepeat(data, key));
  return before.findLast((key) => isSameTest(again, runsOf(key))) ?? null;
}

/**
 * Whether the runs of a model are the same test: the same settings and the same files, in each shop that both sides
 * asked.
 * @param {Run[]} runs
 * @param {Run[]} others
 */
function isSameTest(runs, others) {
  const read = (/** @type {Run} */ run) =>
    [...SETTINGS, /** @type {const} */ ("catalogue")].flatMap((name) => OF_RUN[name]?.(run)).join("\n") +
    run.questions_sha256;
  const pairs = runs.flatMap((run) => others.filter((one) => one.shop_id === run.shop_id).map((one) => [run, one]));
  return pairs.length > 0 && pairs.every(([run, one]) => read(run) === read(one));
}
