/* Which round a repeat asks again. The data do not name it: it is the last round before it that is the same test. */

import { openRuns } from "../data/opened.js";
import { isRepeat } from "./view.js";

/** @typedef {import("../data/opened.js").OpenedRun} Run */
/** @typedef {import("./conditions.js").Condition} Condition */

/** The settings that do not move when a round is asked again: only what is behind the name of the model can. */
export const SETTINGS = /** @type {Condition[]} */ (["asked", "options", "timeout", "provider", "serving", "program"]);

/**
 * What each run says of a condition. An empty text: it says nothing.
 * @type {Partial<Record<Condition, (run: Run) => string[]>>}
 */
export const OF_RUN = {
  asked: (run) => [run.model_asked],
  served: (run) => run.served,
  options: (run) => [run.model_options],
  timeout: (run) => [run.timeout === null ? "" : String(run.timeout)],
  provider: (run) => [[run.provider, run.host].filter(Boolean).join(", ")],
  serving: (run) => [run.serving ?? ""],
  program: (run) => [run.program_sha256],
  catalogue: (run) => [`${run.shop_id} ${run.shop_sha256}`],
};

/**
 * The round that a repeat asks again. null: it is not a repeat, or the data do not have this round.
 * @param {import("../data/load.js").Data} data
 * @param {string} round
 * @param {string[]} [models] to look at these alone
 */
export function findRepeated(data, round, models = []) {
  if (!isRepeat(data, round)) return null;
  const runs = openRuns(data).filter(({ model_id }) => models.length === 0 || models.includes(model_id));
  const runsOf = (/** @type {string} */ key) => runs.filter((run) => run.round === key);
  const again = runsOf(round);
  const keys = data.rounds.map(({ key }) => key);
  const before = keys.slice(0, keys.indexOf(round)).filter((key) => !isRepeat(data, key));
  return before.findLast((key) => isSameTest(again, runsOf(key))) ?? null;
}

/**
 * Whether the runs are the same test: the same settings and the same files of the shop, for each model in each shop that
 * both sides asked.
 * @param {Run[]} runs
 * @param {Run[]} others
 */
function isSameTest(runs, others) {
  const read = (/** @type {Run} */ run) =>
    [...SETTINGS, /** @type {const} */ ("catalogue")].flatMap((name) => OF_RUN[name]?.(run)).join("\n") +
    run.questions_sha256;
  const pairs = runs.flatMap((run) =>
    others.filter((one) => one.model_id === run.model_id && one.shop_id === run.shop_id).map((one) => [run, one]),
  );
  return pairs.length > 0 && pairs.every(([run, one]) => read(run) === read(one));
}
