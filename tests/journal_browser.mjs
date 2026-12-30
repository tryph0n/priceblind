/* Runs the code of the page without a page, for test_journal_browser.py.
 *
 * It reads {data, charts, lists, comparisons} on its input, where each question is the arguments after the data, and
 * writes the answers of the same form.
 */

import { readFileSync } from "node:fs";

import { compare } from "../journal/site/compare.js";
import { listAnswers, makeChart, openData } from "../journal/site/figures.js";

const asked = JSON.parse(readFileSync(0, "utf8"));
const book = openData(asked.data);
const answers = {
  charts: asked.charts.map((given) => makeChart(book, ...given)),
  lists: asked.lists.map((given) => listAnswers(book, ...given)),
  comparisons: asked.comparisons.map((given) => compare(book, ...given)),
};
process.stdout.write(JSON.stringify(answers));
