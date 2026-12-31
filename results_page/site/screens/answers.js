/* What Answers shows: what one model answered in one round. */

import { listQuestions } from "../calc/list.js";
import { findLabel, MODEL, ROUND } from "../calc/view.js";
import { el, wrapNames } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { write } from "../state/address.js";
import { goToTab } from "../state/change.js";
import { dropAnswerFilters, makeView } from "../state/view.js";
import { drawAnswer, isShown, leavePanel, openAnswer, prepareAnswer } from "./answer.js";
import { drawTable } from "./answer-table.js";
import { describeLanguages, describeResult } from "./answer-words.js";
import { describeBasis, drawBasis } from "./basis.js";
import { drawOpening } from "./compare-link.js";
import { describeRoundEffort } from "./effort.js";
import { describeFilters, drawLink, drawMissed, drawNothing, drawPhrase } from "./list-notes.js";
import { explainRepeat, findDay, sayFewerTries } from "./rounds.js";
import { drawTab } from "./tab-content.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/state.js").State} State */
/** @typedef {import("../state/store.js").Show} Show */
/** @typedef {import("../calc/lines.js").Asked} Asked */
/** @typedef {import("../calc/lines.js").QuestionLine} QuestionLine */

/** The `id` of the list, and of the link in its place when it is empty: the list that comes back takes the focus. */
const LIST = "answer-list";

export { sayQuestions } from "./basis.js";

/** The address of the list whose rows are all shown, so that Back and a new drawing keep them. */
let whole = "";

/**
 * The result of the model in the round, what it stands on, then the list, the worst first. An open answer takes the
 * place of all but the list.
 * @param {Opened} opened
 * @param {State} state
 * @param {Show} show
 */
export function draw(opened, state, show) {
  if (state.against !== null) return drawTab("comparison", opened, state, show);
  const { data } = opened;
  const { words } = data;
  const round = String(state.round);
  const names = { model: findLabel(data, MODEL, String(state.model)), round: findLabel(data, ROUND, round) };
  const view = makeView(data, state);
  const all = listQuestions(opened, { ...view, filters: dropAnswerFilters(data, view.filters) });
  const listed = listQuestions(opened, view);
  const day = findDay(data, round).replaceAll(" ", "\u00a0"); // on one line
  const title = el("h1", {}, ...wrapNames(say(words, "answers.view", { ...names, day })));
  const filters = describeFilters(data, state, { listed: listed.lines.length, total: all.lines.length });
  const open = findOpen(listed.lines, state);
  if (open) return [drawReading(opened, { listed, open, above: [title, ...filters] }, { state, show })];

  const { answer } = state;
  const isMissed = answer !== null && !answer.is_against && !isShown(answer);
  // The reader took the open answer out of the list, with a filter for example: "3 of 37" has no number for it.
  if (answer && !isMissed) queueMicrotask(() => show(openAnswer(state, null), { isStep: false }));
  leavePanel(LIST);
  if (listed.lines.length > 0) prepareAnswer();
  const { phrases, notes } = describeResult(opened, all);
  const model = [String(state.model)];
  const run = [
    ...describeRoundEffort(data, model[0], round),
    ...explainRepeat(data, round, model),
    ...sayFewerTries(data, round, model),
  ];
  const basis = describeBasis(opened, state);
  const isEmpty = basis.isNoneCompared && all.lines.length === 0; // the basis says why, with its link
  const language = describeLanguages(data, all.lines);
  return [
    title,
    ...(isMissed ? [drawMissed(data, state)] : []),
    ...(phrases.length > 0 ? [el("p", { class: "seen" }, ...phrases.flatMap(drawPhrase))] : []),
    ...(run.length > 0 ? [el("p", { class: "basis" }, run.join(" "))] : []),
    ...(notes.length > 0 ? [el("p", { class: "basis" }, notes.join(" "))] : []),
    el("p", { class: "basis" }, ...drawBasis(data, state, basis)),
    el(
      "p",
      { class: "ways" },
      drawLink(data, goToTab(data, state, "explore"), "answers.back"),
      drawOpening(opened, state),
    ),
    el("p", { class: "count" }, [...(language === null ? [] : [language]), say(words, "answers.warning")].join(" ")),
    ...filters,
    ...(isEmpty ? [] : [listed.lines.length > 0 ? drawList(opened, state, listed) : drawNothing(data, state, LIST)]),
    ...(listed.lines.length > 0 ? drawTab("take_away", opened, state, show) : []),
  ];
}

/**
 * The line of the open answer. undefined: none is open, or the list does not have it.
 * @param {QuestionLine[]} lines
 * @param {State} state
 */
function findOpen(lines, { answer }) {
  if (!answer || answer.is_against) return undefined;
  return lines.find(({ shop_id, question_id }) => shop_id === answer.shop_id && question_id === answer.question_id);
}

/**
 * The list, and the open answer beside it. Escape closes it from both.
 * @param {Opened} opened
 * @param {{ listed: Asked, open: QuestionLine, above: Node[] }} asked above: what the list has at its top
 * @param {{ state: State, show: Show }} page
 */
function drawReading(opened, { listed, open, above }, { state, show }) {
  const list = el("div", { class: "beside" }, ...above, drawList(opened, state, listed, open));
  const node = el("div", { class: "reading" }, list, drawAnswer(opened, listed, open, { state, show }));
  node.addEventListener("keydown", ({ key }) => {
    if (key === "Escape") show(openAnswer(state, null));
  });
  return node;
}

/**
 * @param {Opened} opened
 * @param {State} state
 * @param {Asked} listed
 * @param {QuestionLine | null} [present] the open answer
 */
function drawList(opened, state, listed, present = null) {
  const address = write(opened.data, openAnswer(state, null));
  const link = (/** @type {QuestionLine} */ line) => write(opened.data, openAnswer(state, line));
  const onWhole = () => {
    whole = address;
  };
  return el(
    "section",
    { id: LIST, tabindex: "-1", "aria-label": say(opened.data.words, "answers.list") },
    ...drawTable(opened, listed, { isWhole: whole === address, onWhole }, { present, link }),
  );
}
