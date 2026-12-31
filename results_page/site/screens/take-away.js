/* What a reader takes away from a view: its link, its rows, its chart, and the code that gives the same rows from the
 * public tables. It is under each view and changes nothing in it, so it makes each of them only after a click.
 */

import { linkConsole, writePython } from "../calc/queries.js";
import { writeCsv } from "../calc/rows.js";
import { ROUND } from "../calc/view.js";
import { drawCopyLink } from "../parts/copy-link.js";
import { el, makeScrollable } from "../parts/dom.js";
import { makePicture } from "../parts/picture.js";
import { say } from "../parts/words.js";
import { openChart } from "../state/chart.js";
import { takeView } from "../state/take-away.js";
import { findDay } from "./rounds.js";
import { nameChoices } from "./view-name.js";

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
    download("csv", "text/csv", writeCsv(takeView(opened, state).table)),
  );
  // The rows of a chart have only names and numbers. The others have words that a person or a model wrote.
  const warning = state.tab === "explore" ? [] : [" ", el("span", { class: "quiet" }, say(words, "take_away.formula"))];
  const hasChart = state.tab === "explore" && !state.numbers;
  return [
    el(
      "section",
      { class: "take-away", "aria-labelledby": "take-away" },
      el("h2", { id: "take-away" }, say(words, "take_away.title")),
      link,
      ...(hasChart ? [drawChartButton(opened, state)] : []),
      el("p", {}, rows, ...warning),
      drawCode(data, "sql", () => takeView(opened, state).query),
      drawCode(data, "python", () => writePython(takeView(opened, state).query)),
    ),
  ];
}

/**
 * The query of the view, closed. It is written when the reader opens it.
 * @param {Data} data
 * @param {"sql" | "python"} language
 * @param {() => string} write
 */
function drawCode(data, language, write) {
  const { words } = data;
  const name = say(words, `take_away.${language}`);
  const place = /** @type {HTMLDetailsElement} */ (el("details", {}, el("summary", {}, name)));
  const fill = () => {
    const code = write();
    const isPublished = data.dataset_commit !== null;
    place.append(
      makeScrollable(el("pre", { role: "region", "aria-label": name }, el("code", {}, code))),
      el("p", {}, say(words, isPublished ? "dataset.needs" : "dataset.folder")),
      ...(isPublished && language === "sql" ? [drawConsoleLink(words, linkConsole(data, code))] : []),
    );
  };
  place.addEventListener("toggle", fill, { once: true });
  return place;
}

/**
 * @param {Data["words"]} words
 * @param {string | null} address null: the query is too long for one
 */
function drawConsoleLink(words, address) {
  if (address === null) return el("p", {}, say(words, "take_away.too_long"));
  const link = el("a", { href: address, target: "_blank" }, say(words, "take_away.console"));
  return el("p", {}, link, " ", say(words, "take_away.latest"));
}

/**
 * The picture is made of what the page shows, so it has the width and the colours that the reader sees.
 * @param {Opened} opened
 * @param {State} state
 */
function drawChartButton(opened, state) {
  const { data } = opened;
  const { words } = data;
  const said = el("span", { role: "status" });
  const button = drawButton(say(words, "take_away.chart"), () => {
    const place = button.closest(".result")?.querySelector(".lines, .shops, .kinds");
    // The names of the shops have their marks before the chart is there, and also when it could not be drawn.
    const isWaiting = place?.querySelector(".loading, [role=alert]");
    const isDrawn = place instanceof HTMLElement && !isWaiting && place.querySelector("svg") !== null;
    said.replaceChildren(isDrawn ? "" : say(words, "take_away.chart_missing"));
    if (!isDrawn) return;
    const [title, source] = [nameChoices(data, state).join(", "), describeSource(opened, state)];
    download("svg", "image/svg+xml", makePicture(place, title, source));
  });
  return el("p", {}, button, " ", said);
}

/**
 * Where a picture comes from, for a person who has the file alone: the days of its rounds and the address of the page.
 * @param {Opened} opened
 * @param {State} state
 */
function describeSource(opened, state) {
  const { data } = opened;
  const { chart, places } = openChart(opened, state);
  const rounds = state.along === ROUND ? places : [String(chart.round)];
  const [first, last] = [rounds[0], rounds[rounds.length - 1]].map((round) => findDay(data, round));
  const days = first === last ? first : say(data.words, "explore.from_to", { first, last });
  return say(data.words, "take_away.source", { days, page: location.href.split("#")[0] });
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
 * Gives a file that the page makes itself: no server has it. Its name is the title of the window, which says the view,
 * without the signs that a system refuses in a name, and short enough for each of them.
 * @param {string} ending
 * @param {string} type
 * @param {string} text
 */
function download(ending, type, text) {
  const name = `${document.title.replace(/[\\/:*?"<>|]+/g, "-").slice(0, 150)}.${ending}`;
  const address = URL.createObjectURL(new Blob([text], { type }));
  el("a", { href: address, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(address), 60_000); // a browser can read it after the click
}
