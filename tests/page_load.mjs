/* Runs the reading of data.json without a page, for test_results_page_load.py.
 *
 * It reads a list of answers of a server on its input, {status, body} or "refused" when the request fails, and writes
 * what `loadData` gives for each one, and the sentence of `describeSize` for each one that has rounds, after the number of
 * the format that the page reads.
 */

import { readFileSync } from "node:fs";

import { describeSize } from "../results_page/site/calc/summary.js";
import { FORMAT, loadData } from "../results_page/site/data/load.js";

const served = JSON.parse(readFileSync(0, "utf8"));
const results = [];
const sizes = [];
for (const answer of served) {
  const fetchFile = async () => {
    if (answer === "refused") throw new TypeError("fetch failed");
    return new Response(answer.body, { status: answer.status });
  };
  const { data, problem } = await loadData(fetchFile);
  results.push(problem ?? data);
  if (data?.rounds) sizes.push(describeSize(data));
}
process.stdout.write(JSON.stringify({ format: FORMAT, results, sizes }));
