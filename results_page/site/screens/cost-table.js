/* The table of what each effort costs, under the box of the point. A round, its repeat and a round of another program
 * are compared in the same way.
 */

import { ROUND } from "../calc/view.js";
import { el } from "../parts/dom.js";
import { describeCosts } from "./costs.js";
import { drawLineName } from "./figure-table.js";

/** @typedef {import("./costs.js").Told} Told */
/** @typedef {import("./costs.js").ToldRow} ToldRow */

/**
 * Nothing along the shops or the kinds, which show one round, and nothing for a single row.
 * @param {import("../data/opened.js").Opened} opened
 * @param {import("../state/state.js").State} state
 * @param {import("../state/chart.js").ChartView} chartView
 * @param {import("../state/chart.js").LineChange[]} changes
 */
export function drawCosts(opened, state, chartView, changes) {
  const told = state.along === ROUND ? describeCosts(opened, chartView, changes) : null;
  if (told === null) return [];
  const { title, notes, heads, rows } = told;
  const hasModels = new Set(rows.map(({ side }) => side.model)).size > 1;
  const drawModel = (/** @type {ToldRow} */ { side }) =>
    hasModels ? [el("span", { class: "of-model" }, ...drawLineName(opened.data, state, side.model))] : [];
  return [
    el(
      "section",
      { class: "costs", "aria-labelledby": "costs" },
      el("h2", { id: "costs" }, title),
      el("p", { class: "aside" }, notes.join(" ")),
      ...(rows.length > 0 ? [drawTable(heads, rows, drawModel)] : []),
    ),
  ];
}

/**
 * The roles stay when the style of a narrow page draws a row as a block. There, each figure has its own head.
 * @param {string[]} heads
 * @param {ToldRow[]} rows
 * @param {(row: ToldRow) => Node[]} drawModel
 */
function drawTable(heads, rows, drawModel) {
  const drawHead = (/** @type {string} */ head) => el("th", { role: "columnheader", scope: "col" }, head);
  const drawRow = (/** @type {ToldRow} */ row) => {
    const name = [...drawModel(row), el("b", {}, row.name), ...drawNotes(row.notes)];
    const cells = row.cells.map((cell, index) => drawCell(heads[index + 1], cell));
    return el("tr", { role: "row" }, el("th", { role: "rowheader", scope: "row" }, ...name), ...cells);
  };
  return el(
    "table",
    { role: "table", "aria-labelledby": "costs" },
    el("thead", { role: "rowgroup" }, el("tr", { role: "row" }, ...heads.map(drawHead))),
    el("tbody", { role: "rowgroup" }, ...rows.map(drawRow)),
  );
}

/**
 * @param {string} head
 * @param {Told} told
 */
function drawCell(head, { figure, notes, isNone = false }) {
  const value = isNone ? el("span", { class: "is-none" }, figure) : el("b", {}, figure);
  return el("td", { role: "cell" }, el("span", { class: "of-head" }, head), value, ...drawNotes(notes));
}

/** @param {string[]} notes */
function drawNotes(notes) {
  return notes.flatMap((note) => [" ", el("span", { class: "note" }, note)]);
}
