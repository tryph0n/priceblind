/* The three tabs, each with what it shows before a choice. What comes after it is in tab-content.js. */

import { findLabel, MODEL, ROUND } from "../calc/view.js";
import { say } from "../parts/words.js";
import { buildReading, buildTicks } from "./choices.js";
import { makeScreen } from "./layout.js";
import { drawTab } from "./tab-content.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../state/state.js").State} State */

/** @type {import("./frame.js").Screen[]} */
export const SCREENS = [
  makeScreen({
    name: "explore",
    title: "explore.title",
    describeOpening: ({ words, rounds }) => [
      say(words, "explore.lead"),
      ...(rounds.length === 1 ? [say(words, "explore.one_round")] : []),
    ],
    buildChoice: buildTicks,
  }),
  makeScreen({
    name: "answers",
    title: "answers.title",
    describeOpening: askReading,
    buildChoice: buildReading,
  }),
  { name: "data", title: "dataset.title", draw: (opened, state, show) => drawTab("data", opened, state, show) },
];

/**
 * What is still to choose in Answers: a model, a round or both.
 * @param {Data} data
 * @param {State} state
 */
function askReading(data, { model, round }) {
  const { words } = data;
  if (model !== null) return [say(words, "answers.lead_round", { model: findLabel(data, MODEL, model) })];
  if (round !== null) return [say(words, "answers.lead_model", { round: findLabel(data, ROUND, round) })];
  return [say(words, "answers.lead")];
}
