/* Starts the page: loads the data, then draws the tab that the address names. */

import { loadData } from "./data/load.js";
import { answers } from "./screens/answers.js";
import { dataset } from "./screens/data.js";
import { explore } from "./screens/explore.js";
import { drawBand, drawLoading, drawProblem, drawTabs } from "./screens/frame.js";
import { start } from "./state/store.js";

const SCREENS = [explore, answers, dataset];
const [nav, band, main] = ["tabs", "band", "main"].map((id) => document.getElementById(id));

async function run() {
  main.replaceChildren(...drawLoading());
  const loaded = await loadData();
  if (loaded.problem) {
    main.replaceChildren(...drawProblem(loaded.problem));
    return;
  }
  const { data } = loaded;
  const mark = drawTabs(nav, SCREENS);
  band.replaceChildren(...drawBand(data));
  start(SCREENS.map(({ name }) => name), ({ tab }) => {
    const screen = SCREENS.find(({ name }) => name === tab);
    mark(tab);
    document.title = `${screen.label} - priceblind tests`;
    main.replaceChildren(...screen.draw(data));
  });
}

run().catch((error) => {
  console.error(error);
  main.replaceChildren(...drawProblem("unreadable"));
});
