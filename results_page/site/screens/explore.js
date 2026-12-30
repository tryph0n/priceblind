/* The Explore tab. It is the only screen that asks for the chart library, once its first drawing is on the screen: the
 * library is long to load, and a visitor can choose before it is there.
 */

import { findMeasure } from "../calc/view.js";
import { prepareLibrary } from "../parts/chart.js";
import { afterDrawing, el } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { drawBasis } from "./basis.js";
import { buildTicks } from "./choices.js";
import { makeScreen } from "./layout.js";

/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/state.js").State} State */

const screen = makeScreen({
  name: "explore",
  title: "explore.title",
  describeOpening: ({ words, rounds }) => [
    say(words, "explore.lead"),
    ...(rounds.length === 1 ? [say(words, "explore.one_round")] : []),
  ],
  buildChoice: buildTicks,
  drawResult,
});

/** @type {import("./frame.js").Screen} */
export const explore = {
  ...screen,
  draw: (...all) => {
    afterDrawing(prepareLibrary);
    return screen.draw(...all);
  },
};

/**
 * The ticked models: what is measured, and what it stands on.
 * @param {Opened} opened
 * @param {State} state
 */
function drawResult(opened, state) {
  const { data } = opened;
  const way = data.along.find(({ filter }) => filter === state.along)?.label ?? state.along;
  return [
    el("h1", {}, `${findMeasure(data, state.measure).label} ${way}`),
    el("p", { class: "basis" }, ...drawBasis(opened, state)),
  ];
}
