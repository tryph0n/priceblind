/* The Answers tab: what one model answered in one round. */

import { findLabel, MODEL, ROUND } from "../calc/view.js";
import { el } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { drawBasis } from "./basis.js";
import { buildReading } from "./choices.js";
import { makeScreen } from "./layout.js";
import { findDay } from "./rounds.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/state.js").State} State */

/** @type {import("./frame.js").Screen} */
export const answers = makeScreen({
  name: "answers",
  title: "answers.title",
  describeOpening,
  buildChoice: buildReading,
  drawResult,
});

/**
 * What is still to choose: a model, a round or both.
 * @param {Data} data
 * @param {State} state
 */
function describeOpening(data, { model, round }) {
  const { words } = data;
  if (model !== null) return [say(words, "answers.lead_round", { model: findLabel(data, MODEL, model) })];
  if (round !== null) return [say(words, "answers.lead_model", { round: findLabel(data, ROUND, round) })];
  return [say(words, "answers.lead")];
}

/**
 * The answers of the model in the round: whose they are, and what they stand on.
 * @param {Opened} opened
 * @param {State} state
 */
function drawResult(opened, state) {
  const { data } = opened;
  const round = String(state.round);
  const names = { model: findLabel(data, MODEL, String(state.model)), round: findLabel(data, ROUND, round) };
  return [
    el("h1", {}, say(data.words, "answers.view", { ...names, day: findDay(data, round) })),
    el("p", { class: "basis" }, ...drawBasis(opened, state)),
    el("p", { class: "count" }, say(data.words, "answers.warning")),
  ];
}
