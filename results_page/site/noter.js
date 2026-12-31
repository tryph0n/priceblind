/* Starts the page to grade: loads the answers, then draws the one that the address names. This page never asks for the
 * data of the results, which say what each model got: a person who grades must not know them.
 */

import { loadToGrade } from "./data/to-grade.js";
import { byId, focusTitle } from "./parts/dom.js";
import { openPage } from "./screens/grade-page.js";
import { drawBand, drawProblem } from "./screens/grade-problem.js";

const [band, main, heard] = ["band", "main", "heard"].map(byId);

// The link goes to the content with the focus, not with the address: the address holds the number of the answer.
byId("skip").addEventListener("click", (event) => {
  event.preventDefault();
  focusTitle(main, true);
});

async function run() {
  const { data, problem } = await loadToGrade();
  if (!data || data.answers.length === 0) {
    main.replaceChildren(...drawProblem(problem ?? "absent"));
    return;
  }
  band.replaceChildren(...drawBand(data));
  openPage(data, main, heard);
}

run().catch((error) => {
  console.error(error);
  main.replaceChildren(...drawProblem("unreadable"));
});
