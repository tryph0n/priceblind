/* The Answers tab: what one model answered in one round. */

import { listQuestions } from "../calc/list.js";
import { findLabel, MODEL, ROUND } from "../calc/view.js";
import { el, wrapNames } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { write } from "../state/address.js";
import { change, goToTab } from "../state/change.js";
import { dropAnswerFilters, keepAllAnswers, makeView } from "../state/view.js";
import { drawAnswer, isShown, leavePanel, openAnswer, prepareAnswer } from "./answer.js";
import { drawTable } from "./answer-table.js";
import { describeLanguages, describeResult } from "./answer-words.js";
import { drawBasis } from "./basis.js";
import { buildReading } from "./choices.js";
import { makeScreen } from "./layout.js";
import { findDay } from "./rounds.js";
import { nameFilters } from "./view-name.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/state.js").State} State */
/** @typedef {import("../state/store.js").Show} Show */
/** @typedef {import("../calc/lines.js").Asked} Asked */
/** @typedef {import("../calc/lines.js").QuestionLine} QuestionLine */

/** The `id` of the list, and of the link in its place when it is empty: the list that comes back takes the focus. */
const LIST = "answer-list";

/** The address of the list whose rows are all shown, so that Back and a new drawing keep them. */
let whole = "";

/** @type {import("./frame.js").Screen} */
export const answers = makeScreen({
  name: "answers",
  title: "answers.title",
  describeOpening,
  buildChoice: buildReading,
  drawResult,
});

/**
 * What is still to choose: a model, a round or both.
 * @param {Data} data
 * @param {State} state
 */
function describeOpening(data, { model, round }) {
  const { words } = data;
  if (model !== null) return [say(words, "answers.lead_round", { model: findLabel(data, MODEL, model) })];
  if (round !== null) return [say(words, "answers.lead_model", { round: findLabel(data, ROUND, round) })];
  return [say(words, "answers.lead")];
}

/**
 * The result of the model in the round, what it stands on, then the list, the worst first. An open answer takes the
 * place of all but the list.
 * @param {Opened} opened
 * @param {State} state
 * @param {Show} show
 */
function drawResult(opened, state, show) {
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
  const language = describeLanguages(data, all.lines);
  return [
    title,
    ...(isMissed ? [drawMissed(data, state)] : []),
    el("p", { class: "seen" }, ...phrases.flatMap(drawPhrase)),
    ...(notes.length > 0 ? [el("p", { class: "basis" }, notes.join(" "))] : []),
    el("p", { class: "basis" }, ...drawBasis(opened, state)),
    el("p", { class: "ways" }, drawLink(data, goToTab(data, state, "explore"), "answers.back")),
    el("p", { class: "count" }, [...(language === null ? [] : [language]), say(words, "answers.warning")].join(" ")),
    ...filters,
    listed.lines.length > 0 ? drawList(opened, state, listed) : drawNothing(data, state),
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
 * A link can ask for an answer that its own list leaves out, for example after a later round that asked fewer questions.
 * @param {Data} data
 * @param {State} state
 */
function drawMissed(data, state) {
  const link = drawLink(data, keepAllAnswers(state), "answers.show_missed");
  return el("p", { role: "alert" }, say(data.words, "answers.missed"), " ", link);
}

/**
 * A phrase of the result, with the number that begins it in large figures.
 * @param {string} phrase
 */
function drawPhrase(phrase) {
  const [number, ...rest] = phrase.split(" ");
  return [el("b", {}, number), ` ${rest.join(" ")} `];
}

/**
 * The chosen filters, and the length of the list when they pick some of the answers: the result above counts them all.
 * The rounds are not there, because the sentence on the questions names them.
 * @param {Data} data
 * @param {State} state
 * @param {{ listed: number, total: number }} numbers
 */
function describeFilters(data, state, { listed, total }) {
  const { [ROUND]: _, ...filters } = state.filters;
  const named = nameFilters(data, { filters, all_questions: false });
  if (named.length === 0 || listed === 0) return [];
  const sentences = [say(data.words, "answers.filters", { filters: named.join("; ") })];
  if (listed < total) sentences.push(say(data.words, "answers.listed", { number: listed, total }));
  return [el("p", { class: "basis" }, sentences.join(" "))];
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

/**
 * Why the list is empty, and the way out. The model and the round stay: the visitor chose them to read this list.
 * @param {Data} data
 * @param {State} state
 */
function drawNothing(data, state) {
  const { words } = data;
  const named = nameFilters(data, { filters: state.filters, all_questions: false });
  const [sentence, link] =
    named.length > 0
      ? [
          say(words, "answers.nothing", { filters: named.join("; ") }),
          drawLink(data, change(data, state, { filters: {} }), "answers.clear", { id: LIST }),
        ]
      : [
          say(words, "answers.nothing_common"),
          drawLink(data, change(data, state, { all_questions: true }), "answers.use_all", { id: LIST }),
        ];
  return el("p", { class: "nothing" }, sentence, " ", link);
}

/**
 * @param {Data} data
 * @param {State} state
 * @param {string} word
 * @param {{ id?: string }} [id]
 */
function drawLink(data, state, word, id = {}) {
  return el("a", { ...id, href: write(data, state) }, say(data.words, word));
}
