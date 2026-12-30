/* What a reader takes away from a view: its link, its rows and its chart. It is under each view and changes nothing in
 * it, so it makes a file only after a click.
 */

import { compare } from "../calc/compare.js";
import { listQuestions } from "../calc/list.js";
import { listAnswers, listCompared, listFigures, writeCsv } from "../calc/rows.js";
import { drawCopyLink } from "../parts/copy-link.js";
import { el } from "../parts/dom.js";
import { makePicture } from "../parts/picture.js";
import { say } from "../parts/words.js";
import { openChart } from "../state/chart.js";
import { makeView } from "../state/view.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/state.js").State} State */

/**
 * @param {Opened} opened
 * @param {State} state one whose view has a figure or a row
 */
export function draw(opened, state) {
  const { data } = opened;
  const { words } = data;
  const link = drawCopyLink({
    copy: say(words, "take_away.copy"),
    copied: say(words, "answer.copied"),
    refused: say(words, "answer.copy_refused"),
  });
  const rows = drawButton(say(words, "take_away.rows"), () =>
    download("priceblind.csv", "text/csv", writeCsv(makeTable(opened, state))),
  );
  const hasChart = state.tab === "explore" && !state.numbers;
  return [
    el(
      "section",
      { class: "take-away", "aria-labelledby": "take-away" },
      el("h2", { id: "take-away" }, say(words, "take_away.title")),
      link,
      ...(hasChart ? [drawChartButton(data)] : []),
      el("p", {}, rows, " ", el("span", { class: "quiet" }, say(words, "take_away.formula"))),
    ),
  ];
}

/**
 * The rows of the view, from the same calculations as the view itself.
 * @param {Opened} opened
 * @param {State} state
 */
export function makeTable(opened, state) {
  const { data } = opened;
  if (state.tab === "explore") return listFigures(data, openChart(opened, state));
  const { model, round, against, filters } = state;
  if (against === null) return listAnswers(opened, listQuestions(opened, makeView(data, state)).lines);
  const found = compare(opened, { first: { model, round }, against, filters });
  return listCompared(data, found.problem === null ? found.rows : []);
}

/**
 * The picture is made of what the page shows, so it has the width and the colours that the reader sees.
 * @param {Data} data
 */
function drawChartButton({ words }) {
  const said = el("span", { role: "status" });
  const button = drawButton(say(words, "take_away.chart"), () => {
    const place = button.closest(".result")?.querySelector(".lines, .shops, .kinds");
    const isDrawn = place instanceof HTMLElement && place.querySelector("svg") !== null;
    said.replaceChildren(isDrawn ? "" : say(words, "take_away.chart_missing"));
    if (isDrawn) download("priceblind.svg", "image/svg+xml", makePicture(place, document.title));
  });
  return el("p", {}, button, " ", said);
}

/**
 * @param {string} name
 * @param {() => void} act
 */
function drawButton(name, act) {
  const button = el("button", { type: "button", class: "as-link" }, name);
  button.addEventListener("click", act);
  return button;
}

/**
 * Gives a file that the page makes itself: no server has it.
 * @param {string} name
 * @param {string} type
 * @param {string} text
 */
function download(name, type, text) {
  const address = URL.createObjectURL(new Blob([text], { type }));
  el("a", { href: address, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(address), 60_000); // a browser can read it after the click
}
