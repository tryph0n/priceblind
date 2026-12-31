/* The open answer: a panel beside the list. It is not a dialog, so the list and the filters still answer.
 *
 * What it holds is in answer-content.js, which the page asks for only here: the way out of the panel and the way to the
 * next answer never wait for it.
 */

import { afterDrawing, el } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { drawSign } from "./answer-sign.js";
import { nameRow } from "./answer-table.js";
import { describeRow } from "./answer-words.js";

/** @typedef {import("../calc/lines.js").QuestionLine} QuestionLine */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/state.js").State} State */
/** @typedef {import("../state/store.js").Show} Show */

const PANEL = "open-answer";
const TITLE = "open-answer-question";
const PLACE = "open-answer-place";
const RESULT = "open-answer-result";

/** The `id` of the row of the answer that the page showed last, as long as it is open. */
let shown = "";

const loadContent = () => import("./answer-content.js");

/** Ask for what a panel holds, for an answer that opens later. A failure says nothing here: the panel says it. */
export function prepareAnswer() {
  afterDrawing(() => loadContent().catch(() => {}));
}

/**
 * The state that shows this answer, or none. In a comparison, the line says of which side it is.
 * @param {State} state
 * @param {QuestionLine | null} line
 * @returns {State}
 */
export function openAnswer(state, line) {
  if (line === null) return { ...state, answer: null };
  const { shop_id, question_id, model_id, round } = line;
  const is_against = model_id === state.against?.model && round === state.against?.round;
  return { ...state, answer: { shop_id, question_id, is_against } };
}

/**
 * The panel of a line of the list. "Next" keeps the focus on its button, which is drawn again, so a screen reader reads
 * the button and what describes it: the place, the question and the result of the new answer. The panel takes the focus
 * when it opens and has the question as its name, so its description is the rest.
 * @param {Opened} opened
 * @param {{ lines: QuestionLine[], source: string | null }} listed the list, in its order
 * @param {QuestionLine} line
 * @param {{ state: State, show: Show, sides?: Node[] }} page sides: in a comparison, of which side the answer is, and the
 *   way to the other one
 */
export function drawAnswer(opened, { lines, source }, line, { state, show, sides = [] }) {
  const { words } = opened.data;
  const row = describeRow(opened, line, source);
  const which = { question: line.question_id, shop: row.shop, kind: row.kind };
  const body = el("div", {}, el("p", { class: "loading" }, say(words, "answer.loading")));
  const panel = el(
    "section",
    {
      id: PANEL,
      class: "open-answer",
      tabindex: "-1",
      "aria-labelledby": TITLE,
      "aria-describedby": `${RESULT} ${PLACE}`,
    },
    drawSteps(words, lines, line, (next, isStep) => show(openAnswer(state, next), { isStep })),
    ...sides,
    el("p", { class: "quiet" }, say(words, "answer.which", which)),
    el(
      "h2",
      { id: TITLE },
      el("span", { lang: row.language }, row.question),
      ...(row.more === null ? [] : [" ", el("span", { class: "quiet" }, row.more)]),
    ),
    el("div", { id: RESULT }, drawSign(row)),
    body,
  );
  const id = nameRow(line);
  const height = shown === id ? (document.getElementById(PANEL)?.scrollTop ?? 0) : 0; // a filter changed beside it
  loadContent()
    .then(({ drawContent }) => {
      body.replaceChildren(...drawContent(opened, line, { source, state }));
      panel.scrollTop = height;
    })
    .catch((problem) => {
      console.error(problem);
      body.replaceChildren(el("p", { role: "alert" }, say(words, "answer.not_shown")));
    });
  queueMicrotask(() => enterPanel(panel, id)); // once the page has put it in its place
  return panel;
}

/**
 * "Previous", "3 of 37", "Next" and "Close". The two ways to another answer add no step to Back, so that one Back always
 * closes the panel.
 * @param {import("../data/load.js").Data["words"]} words
 * @param {QuestionLine[]} lines
 * @param {QuestionLine} line
 * @param {(line: QuestionLine | null, isStep: boolean) => void} go
 */
function drawSteps(words, lines, line, go) {
  const index = lines.indexOf(line);
  const step = (/** @type {string} */ name, /** @type {QuestionLine | undefined} */ next) => {
    const button = el(
      "button",
      {
        type: "button",
        id: `${PANEL}-${name}`,
        "aria-describedby": `${PLACE} ${TITLE} ${RESULT}`,
        ...(next ? {} : { disabled: "" }),
      },
      say(words, `answer.${name}`),
    );
    if (next) button.addEventListener("click", () => go(next, false));
    return button;
  };
  const close = el(
    "button",
    { type: "button", id: `${PANEL}-close` },
    el("span", { class: "on-desk" }, say(words, "answer.close")),
    el("span", { class: "on-phone" }, say(words, "answer.close_phone")),
  );
  close.addEventListener("click", () => go(null, true));
  const place = say(words, "answer.place", { number: index + 1, total: lines.length });
  return el(
    "div",
    { class: "steps" },
    step("previous", lines[index - 1]),
    el("span", { id: PLACE }, place),
    step("next", lines[index + 1]),
    close,
  );
}

/**
 * The focus goes to an answer that opens, and stays where it is when the same one is drawn again. A link of the panel to
 * another round goes with the old drawing, so the panel gets its focus.
 * @param {HTMLElement} panel
 * @param {string} id
 */
function enterPanel(panel, id) {
  if (shown === id) {
    if (document.activeElement === document.body) panel.focus({ preventScroll: true });
    return;
  }
  shown = id;
  document.getElementById(id)?.scrollIntoView({ block: "nearest" });
  if (!panel.contains(document.activeElement)) panel.focus({ preventScroll: true });
  if (panel.getBoundingClientRect().top < 0) panel.scrollIntoView(); // on a phone, the row can be far down the list
}

/**
 * Is it the answer that the page showed last?
 * @param {Pick<QuestionLine, "shop_id" | "question_id">} answer
 */
export function isShown(answer) {
  return shown === nameRow(answer);
}

/**
 * Give the focus back to the row of the answer shown last, when it closed with the panel. One that is in a filter stays.
 * @param {string} list the `id` of the list, for an answer that is no longer in it
 */
export function leavePanel(list) {
  if (shown === "") return;
  const row = shown;
  shown = "";
  queueMicrotask(() => {
    if (document.activeElement === document.body)
      (document.getElementById(row) ?? document.getElementById(list))?.focus();
  });
}
