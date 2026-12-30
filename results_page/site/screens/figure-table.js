/* What the tables of figures of Explore share: the name of a line with its mark, and the look of the shown point. */

import { findLabel } from "../calc/view.js";
import { breakAfterSlashes, el } from "../parts/dom.js";
import { drawMark } from "../parts/marks.js";

/** @typedef {import("../state/chart.js").Place} Place */
/** @typedef {import("../state/state.js").State} State */

/**
 * @param {import("../data/load.js").Data} data
 * @param {State} state
 * @param {string} line
 */
export function drawLineName(data, { split_by, marks }, line) {
  const name = el("span", { class: "of-line" }, ...breakAfterSlashes(findLabel(data, split_by, line)));
  return [drawMark(marks[line]), name];
}

/**
 * The class of a place of the table: whether the box under it describes it, and whether the visitor chose it.
 * @param {State} state
 * @param {Place} shown
 * @param {Place} place
 * @returns {Record<string, string>}
 */
export function markShown(state, shown, { line, at }) {
  if (line !== shown.line || at !== shown.at) return {};
  return { class: state.point ? "is-shown is-chosen" : "is-shown" };
}
