/* The rows of the present view and the query that gives the same ones, from the calculations of the view itself. */

import { compare } from "../calc/compare.js";
import { listQuestions } from "../calc/list.js";
import { queryAnswers, queryCompared, queryFigures } from "../calc/queries.js";
import { listAnswers, listCompared, listFigures } from "../calc/rows.js";
import { openChart } from "./chart.js";
import { makeView } from "./view.js";

/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./state.js").State} State */

/**
 * @param {Opened} opened
 * @param {State} state one whose view has a figure or a row
 * @returns {{ table: import("../calc/rows.js").Table, query: string }}
 */
export function takeView(opened, state) {
  const { data } = opened;
  if (state.tab === "explore") {
    const shown = openChart(opened, state);
    return { table: listFigures(data, shown), query: queryFigures(opened, shown) };
  }
  const { model, round, against, filters } = state;
  if (against === null) {
    const view = makeView(data, state);
    const asked = listQuestions(opened, view);
    return { table: listAnswers(opened, asked.lines), query: queryAnswers(opened, view, asked) };
  }
  const found = compare(opened, { first: { model, round }, against, filters });
  if (found.problem !== null) throw new Error(`A comparison that the page refuses has no row: ${found.problem}`);
  return { table: listCompared(data, found.rows), query: queryCompared(opened, found, filters) };
}
