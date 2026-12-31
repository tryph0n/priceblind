/* What is under the chart of Explore and the box of its point: what each round cost, every measure, then what a reader
 * takes away. The page loads it after the chart. It is in one part and nothing comes below it, so that when it comes late
 * it moves nothing that the visitor reads already.
 */

import { listLineChanges, openChart } from "../state/chart.js";
import { drawCosts } from "./cost-table.js";
import { drawMeasureTable } from "./measure-table.js";
import { drawTab } from "./tab-content.js";

/**
 * @param {import("../data/opened.js").Opened} opened
 * @param {import("../state/state.js").State} state one whose chart can be drawn
 * @param {import("../state/store.js").Show} show
 */
export function draw(opened, state, show) {
  const chartView = openChart(opened, state);
  return [
    ...drawCosts(opened, state, chartView, listLineChanges(opened, chartView)),
    drawMeasureTable(opened, state, chartView),
    ...drawTab("take_away", opened, state, show),
  ];
}
