/* Runs the code of the page without a page, for test_results_page_browser.py.
 *
 * It reads {data, charts, lists, comparisons, shares} on its input, where each question is a view, or [seen, total] for
 * a share, and writes the answers in the same form.
 */

import { readFileSync } from "node:fs";

import { compare } from "../results_page/site/compare.js";
import { listAnswers, makeChart, makeShare, openData } from "../results_page/site/figures.js";

const asked = JSON.parse(readFileSync(0, "utf8"));
const opened = openData(asked.data);
const answers = {
  charts: asked.charts.map((view) => makeChart(opened, view)),
  lists: asked.lists.map((view) => listAnswers(opened, view)),
  comparisons: asked.comparisons.map((view) => compare(opened, view)),
  shares: asked.shares.map(([seen, total]) => makeShare(seen, total)),
};
process.stdout.write(JSON.stringify(answers));
