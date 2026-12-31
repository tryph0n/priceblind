/* What the panel of an open answer holds. Its order is that of a person who judges: what was expected, what the customer
 * read, what was removed, then the facts and the ways further.
 */

import { writeFigure } from "../calc/figure.js";
import { findGrade } from "../calc/lines.js";
import { listQuestions } from "../calc/list.js";
import { findFilter, findLabel, findMeasure, MODEL, ROUND } from "../calc/view.js";
import { drawCopyLink } from "../parts/copy-link.js";
import { el, loadInHead } from "../parts/dom.js";
import { describeGrader } from "../parts/who-graded.js";
import { say } from "../parts/words.js";
import { write } from "../state/address.js";
import { keepAllAnswers, makeView } from "../state/view.js";
import { drawSign } from "./answer-sign.js";
import { describeRow, describeTry, listMessages } from "./answer-words.js";
import { drawConditions } from "./conditions.js";
import { drawTurns, findProducts, readTurns } from "./customer-screen.js";
import { describeDay } from "./rounds.js";
import { linkToRecord } from "./viewer-link.js";

/** @typedef {import("../calc/lines.js").QuestionLine} QuestionLine */
/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Answer} Answer */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/state.js").State} State */

// The styles come with this module: a panel never shows its texts without them.
const STYLES = new URL("../styles/answer-content.css", import.meta.url).href;
await loadInHead(el("link", { rel: "stylesheet", href: STYLES }));

/**
 * @param {Opened} opened
 * @param {QuestionLine} line
 * @param {{ source: string | null, state: State }} page whose grades the list reads, and what the page shows
 * @returns {Node[]}
 */
export function drawContent(opened, line, { source, state }) {
  const { data, answers, runs } = opened;
  const { words } = data;
  const { question_key } = data.questions[line.question_index];
  const tries = line.answers.map((index) => answers[index]);
  const shop = runs[tries[0].run].shop_language;
  const [only, ...others] = tries;
  const isOne = others.length === 0;
  return [
    ...(isOne ? drawGrader(opened, only, source) : []),
    drawPart(words, "expected", el("p", { class: "expected", lang: shop }, question_key)),
    ...(isOne ? drawTry(opened, only) : drawTries(opened, line, tries, source)),
    drawPart(
      words,
      "about",
      drawFacts(words, { ...describePlace(data, line), ...(isOne && describeAmounts(data, only)) }),
      drawConditions(opened, [{ model: line.model_id, round: line.round, source }]),
    ),
    drawPart(words, "other_rounds", drawOtherRounds(opened, line, state)),
    ...(isOne ? [drawRecord(opened, only)] : []),
    drawCopyLink({
      copy: say(words, "answer.copy"),
      copied: say(words, "answer.copied"),
      refused: say(words, "answer.copy_refused"),
    }),
  ];
}

/**
 * A title and what it names.
 * @param {Data["words"]} words
 * @param {string} name
 * @param {...Node} nodes
 */
function drawPart(words, name, ...nodes) {
  return el("section", { class: `part of-${name}` }, el("h3", {}, say(words, `answer.${name}`)), ...nodes);
}

/**
 * Who gave the grade of this answer. Nothing when nobody did.
 * @param {Opened} opened
 * @param {Answer} answer
 * @param {string | null} source
 */
function drawGrader({ data, sources }, answer, source) {
  const grade = findGrade(answer, source);
  if (!grade) return [];
  const grader = sources.get(grade.source)?.grader ?? null;
  const models = findFilter(data, MODEL).values.map(({ key }) => key);
  const given = { graded_by: grade.graded_by, grader };
  return [el("p", { class: "quiet" }, describeGrader(data.words, given, models))];
}

/**
 * Each try of a question asked several times, under its own title with its own grade. Only the first one is open: the
 * customer got it first.
 * @param {Opened} opened
 * @param {QuestionLine} line
 * @param {Answer[]} tries
 * @param {string | null} source
 */
function drawTries(opened, line, tries, source) {
  const { words } = opened.data;
  return tries.map((answer, index) => {
    const word = index < line.counted ? "answer.try" : "answer.try_not_counted";
    const name = say(words, word, { number: index + 1, total: tries.length });
    return el(
      "details",
      index === 0 ? { open: "" } : {},
      el("summary", {}, el("h3", {}, name), drawSign(describeTry(words, answer, source))),
      ...drawGrader(opened, answer, source),
      ...drawTry(opened, answer),
      drawFacts(words, describeAmounts(opened.data, answer)),
      drawRecord(opened, answer),
    );
  });
}

/**
 * What the customer read, and what was removed.
 * @param {Opened} opened
 * @param {Answer} answer
 */
function drawTry({ data, runs }, answer) {
  const { words } = data;
  const { shop_language } = runs[answer.run];
  const { question, language } = data.questions[answer.question_index];
  const languages = { question: language, shop: shop_language, program: answer.message_languages };
  const messages = listMessages(question, answer.screen);
  const turns = readTurns(messages, answer.screen);
  const cards = turns.flatMap(({ screen }) => screen?.cards ?? []);
  const rest = messages.slice(turns.length);
  return [
    drawPart(
      words,
      "read",
      drawTurns(words, turns, { rest, error: answer.error, languages }),
      el("p", { class: "quiet" }, say(words, "answers.warning")),
    ),
    ...(answer.removed_sentences.length > 0
      ? [drawPart(words, "removed", ...drawRemoved(words, answer.removed_sentences, cards, languages))]
      : []),
  ];
}

/**
 * Each removed sentence with its reason, then the name of the product before "[P1]".
 * @param {Data["words"]} words
 * @param {string[][]} removed
 * @param {import("./customer-screen.js").Card[]} cards
 * @param {{ question: string, shop: string }} languages
 */
function drawRemoved(words, removed, cards, languages) {
  const sentences = removed.map(([sentence, reason]) => {
    return el("li", {}, el("span", { lang: languages.question }, sentence), el("span", { class: "quiet" }, reason));
  });
  const products = findProducts(
    removed.map(([sentence]) => sentence),
    cards,
  );
  const notes = products.map(({ mark, title }) => {
    if (title === null) return el("p", { class: "quiet" }, say(words, "answer.stands_for_unknown", { mark }));
    const name = el("span", { lang: languages.shop }, title);
    return el("p", { class: "quiet" }, say(words, "answer.stands_for", { mark }), " ", name);
  });
  return [el("ul", { class: "removed" }, ...sentences), ...notes];
}

/**
 * The link to every call of this answer, in the viewer.
 * @param {Opened} opened
 * @param {Answer} answer
 */
function drawRecord({ data, runs }, { run, question_id, attempt }) {
  const href = linkToRecord(runs[run].log_file, question_id, attempt);
  return el("p", {}, el("a", { href, target: "_blank", rel: "noopener" }, say(data.words, "answer.record")));
}

/**
 * The wait and the cost of one try. null: it does not have them. The cost of a failure is not whole.
 * @param {Data} data
 * @param {Answer} answer
 */
function describeAmounts(data, { wait_seconds, cost_usd, error }) {
  const writeOne = (/** @type {string} */ measure, /** @type {number | null} */ value) =>
    value === null ? null : writeFigure(findMeasure(data, measure), data.limits, { value, seen: null, total: 1 });
  return {
    wait: writeOne("wait", wait_seconds),
    cost: writeOne("cost", cost_usd === null || error ? null : 1000 * cost_usd),
  };
}

/**
 * The round and the model.
 * @param {Data} data
 * @param {QuestionLine} line
 */
function describePlace(data, { round, model_id }) {
  const number = findLabel(data, ROUND, round);
  return {
    round: say(data.words, "answer.round_day", { number, day: describeDay(data, round, [model_id]) }),
    model: findLabel(data, MODEL, model_id),
  };
}

/**
 * @param {Data["words"]} words
 * @param {Record<string, string | null>} facts by the name of their word. null: this answer does not have it
 */
function drawFacts(words, facts) {
  const rows = Object.entries(facts).flatMap(([name, value]) => {
    return value === null ? [] : [el("div", {}, el("dt", {}, say(words, `answer.${name}`)), el("dd", {}, value))];
  });
  return el("dl", {}, ...rows);
}

/**
 * "Round 2, 3 Feb 2027".
 * @param {Data} data
 * @param {string} round
 * @param {string} model
 */
function describeRound(data, round, model) {
  const day = describeDay(data, round, [model]);
  return say(data.words, "choices.round_day", { number: findLabel(data, ROUND, round), day });
}

/**
 * The result of the same question in each other round that asked it of this model, with the link to its answer there.
 * The question is what the reader follows, so what picks some rounds, questions or answers leaves, and so does the other
 * side of a comparison.
 * @param {Opened} opened
 * @param {QuestionLine} line
 * @param {State} state
 */
function drawOtherRounds(opened, line, state) {
  const { data, rounds } = opened;
  const found = [...rounds.keys()].flatMap((round) => {
    if (round === line.round) return [];
    const there = { ...keepAllAnswers(state), model: line.model_id, round, against: null };
    const { lines, source } = listQuestions(opened, makeView(data, there));
    const same = lines.find((one) => one.question_index === line.question_index);
    if (!same) return [];
    const answer = { shop_id: same.shop_id, question_id: same.question_id, is_against: false };
    const link = el("a", { href: write(data, { ...there, answer }) }, describeRound(data, round, line.model_id));
    return [el("li", {}, link, drawSign(describeRow(opened, same, source)))];
  });
  if (found.length === 0) return el("p", { class: "quiet" }, say(data.words, "answer.no_other_round"));
  return el("ul", { class: "other-rounds" }, ...found);
}
