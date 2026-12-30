/* Starts the page: loads the data, then draws the tab that the address names. */

import { loadData } from "./data/load.js";
import { openData } from "./data/opened.js";
import { byId, keepFocus, setChildren } from "./parts/dom.js";
import { say } from "./parts/words.js";
import { answers } from "./screens/answers.js";
import { dataset } from "./screens/dataset.js";
import { explore } from "./screens/explore.js";
import { drawBand, drawLinkProblems, drawLoading, drawProblem, drawTabs } from "./screens/frame.js";
import { describeView } from "./screens/view-name.js";
import { start } from "./state/store.js";

const SCREENS = [explore, answers, dataset];
const [nav, band, main] = ["tabs", "band", "main"].map(byId);

async function run() {
  main.replaceChildren(...drawLoading());
  const loaded = await loadData();
  if (loaded.problem) {
    main.replaceChildren(...drawProblem(loaded.problem));
    return;
  }
  const { data } = loaded;
  const opened = openData(data);
  const updateTabs = drawTabs(nav, SCREENS, data);
  band.replaceChildren(...drawBand(data));
  start(data, (state, problems, show) => {
    const screen = SCREENS.find(({ name }) => name === state.tab) ?? SCREENS[0];
    updateTabs(state);
    document.title = say(data.words, "frame.page_title", { view: describeView(data, state, screen.title) });
    keepFocus(main, () => {
      setChildren(main, [...drawLinkProblems(data, problems), ...screen.draw(data, state, show, opened)]);
    });
  });
}

run().catch((error) => {
  console.error(error);
  main.replaceChildren(...drawProblem("unreadable"));
});
