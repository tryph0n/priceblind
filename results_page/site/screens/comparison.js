/* What Answers shows in a comparison: two sides, each one a model in a round, question by question. */

import { compare } from "../calc/compare.js";
import { el } from "../parts/dom.js";
import { drawPickList } from "../parts/pick-list.js";
import { say } from "../parts/words.js";
import { write } from "../state/address.js";
import { change, goToTab } from "../state/change.js";
import { compareWith, listSides } from "../state/sides.js";
import { drawAnswer, isShown, leavePanel, openAnswer, prepareAnswer } from "./answer.js";
import { drawSign } from "./answer-sign.js";
import { describeRow } from "./answer-words.js";
import { drawSummary } from "./comparison-summary.js";
import { drawGroups, LIST } from "./comparison-table.js";
import { describeFilters, drawLink, drawMissed, drawNothing } from "./list-notes.js";
import { tellEffort } from "./rounds.js";
import { drawTab } from "./tab-content.js";
import { nameSide } from "./view-name.js";

/** @typedef {import("../calc/compare.js").Comparison} Comparison */
/** @typedef {import("../calc/compare.js").Name} Name */
/** @typedef {import("../calc/compare.js").Refused} Refused */
/** @typedef {import("../calc/compare.js").Row} Row */
/** @typedef {import("../calc/lines.js").QuestionLine} QuestionLine */
/** @typedef {import("../calc/sides.js").Side} Side */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/state.js").State} State */
/** @typedef {import("../state/store.js").Show} Show */

/**
 * Each side of a comparison by its role: its place in the rows, whose grades it is read with, and its name.
 * @typedef {{ place: import("../calc/compare.js").Place, source: string | null, name: string } & Side} NamedSide
 */
/** @typedef {Record<Name, NamedSide>} Sides */

/**
 * @param {Opened} opened
 * @param {State} state one with the other side of a comparison
 * @param {Show} show
 */
export function draw(opened, state, show) {
  const { data } = opened;
  const first = { model: String(state.model), round: String(state.round) };
  const against = /** @type {Side} */ (state.against);
  const found = compare(opened, { first, against, filters: state.filters });
  const title = drawTitle(data, state, { first, against }, show);
  if (found.problem !== null) {
    leavePanel(LIST);
    return [title, drawRefusal(data, state, found, { first, against }), drawWays(data, state, first)];
  }
  const sides = nameSides(data, found);
  const notes = describeFilters(data, state, { listed: found.rows.length, total: found.asked });
  const open = findOpen(found.rows, state, sides);
  if (open) return [drawReading(opened, { found, sides, open, above: [title, ...notes] }, { state, show })];

  const { answer } = state;
  const isMissed = answer !== null && !isShown(answer);
  // The reader took the open answer out of the list, with a filter for example.
  if (answer && !isMissed) queueMicrotask(() => show(openAnswer(state, null), { isStep: false }));
  leavePanel(LIST);
  if (found.rows.length > 0) prepareAnswer();
  return [
    title,
    ...(isMissed ? [drawMissed(data, state)] : []),
    ...drawSummary(opened, state, found, sides),
    drawWays(data, state, first),
    el("p", { class: "count" }, say(data.words, "answers.warning")),
    ...notes,
    found.rows.length > 0 ? drawGroups(opened, found, sides, { state, open: null }) : drawNothing(data, state, LIST),
    ...(found.rows.length > 0 ? drawTab("take_away", opened, state, show) : []),
  ];
}

/**
 * @param {Opened["data"]} data
 * @param {Comparison} found
 * @returns {Sides}
 */
function nameSides(data, found) {
  const other = found.first === "after" ? "before" : "after";
  const name = (/** @type {"before" | "after"} */ place) => ({
    ...found[place],
    place,
    name: nameSide(data, found[place]),
  });
  return { first: name(found.first), against: name(other) };
}

/**
 * "Answers of model A, round 8 against model A, round 7": each side is a list of all the sides that there are.
 * @param {Opened["data"]} data
 * @param {State} state
 * @param {Record<Name, Side>} sides
 * @param {Show} show
 */
function drawTitle(data, state, { first, against }, show) {
  const { words } = data;
  const pick = (/** @type {Name} */ role, /** @type {Side} */ own, /** @type {Side} */ other) => {
    const choices = listSides(data, other);
    const options = choices.map(({ why, ...side }, index) => ({
      value: String(index),
      name: [nameSide(data, side), ...tellEffort(data, side.round, [side.model])].join(", "),
      why: why === null ? null : say(words, `comparison.why_${why}`),
    }));
    const chosen = choices.findIndex(({ model, round }) => model === own.model && round === own.round);
    const label = say(words, role === "first" ? "comparison.first" : "comparison.other");
    return drawPickList(`side-${role}`, label, options, String(chosen), (value) => {
      const { model, round } = choices[Number(value)];
      const choice = role === "first" ? { model, round } : { against: { model, round } };
      show(change(data, state, { ...choice, answer: null }));
    }).node;
  };
  const [one, other] = [pick("first", first, against), pick("against", against, first)];
  return el(
    "h1",
    { class: "sides" },
    `${say(words, "comparison.of")} `,
    one,
    ` ${say(words, "comparison.against")} `,
    other,
  );
}

/**
 * Why there is no comparison, and what to choose.
 * @param {Opened["data"]} data
 * @param {State} state
 * @param {Refused} refused
 * @param {Record<Name, Side>} sides
 */
function drawRefusal(data, state, { problem, side }, sides) {
  const names = { first: nameSide(data, sides.first), against: nameSide(data, sides.against) };
  const word = problem === "not_asked" ? `not_asked_${side}` : problem;
  const clear = drawLink(data, change(data, state, { filters: {} }), "comparison.clear");
  return el(
    "p",
    { class: "nothing", role: "alert" },
    say(data.words, `comparison.${word}`, names),
    ...(problem === "not_asked" ? [" ", clear] : []), // only a filter can leave a side with no question
  );
}

/**
 * Back to the chart, or to the answers of the first side alone.
 * @param {Opened["data"]} data
 * @param {State} state
 * @param {Side} first
 */
function drawWays(data, state, first) {
  const alone = write(data, compareWith(data, state, null));
  const leave = say(data.words, "comparison.leave", { side: nameSide(data, first) });
  const back = drawLink(data, goToTab(data, state, "explore"), "answers.back");
  return el("p", { class: "ways" }, back, el("a", { id: "read-alone", href: alone }, leave));
}

/**
 * The row of the open answer, and the side that is read: the other one when the visitor asked for it, or when it alone
 * was asked this question.
 * @param {Row[]} rows
 * @param {State} state
 * @param {Sides} sides
 * @returns {{ row: Row, shown: Name } | null}
 */
function findOpen(rows, { answer }, { first, against }) {
  if (answer === null) return null;
  const asked = answer.is_against ? against : first;
  const row = rows.find((one) => {
    const line = one[asked.place];
    return line?.shop_id === answer.shop_id && line.question_id === answer.question_id;
  });
  return row ? { row, shown: answer.is_against ? "against" : "first" } : null;
}

/**
 * The list, and the open answer beside it. Escape closes it from both.
 * @param {Opened} opened
 * @param {{ found: Comparison, sides: Sides, open: { row: Row, shown: Name }, above: Node[] }} asked
 * @param {{ state: State, show: Show }} page
 */
function drawReading(opened, { found, sides, open, above }, { state, show }) {
  const { row, shown } = open;
  // A question that one side alone was asked shows this side, and the next one shows the first side again.
  const read = row[sides.first.place] === null ? "first" : shown;
  const [own, other] = read === "first" ? [sides.first, sides.against] : [sides.against, sides.first];
  const lines = found.rows.map((one) => /** @type {QuestionLine} */ (one[own.place] ?? one[other.place]));
  const line = lines[found.rows.indexOf(row)];
  const notes = drawSides(opened, row, sides, shown, state);
  const listed = { lines, source: sides[shown].source };
  const beside = el("div", { class: "beside" }, ...above, drawGroups(opened, found, sides, { state, open: row }));
  const node = el("div", { class: "reading" }, beside, drawAnswer(opened, listed, line, { state, show, sides: notes }));
  node.addEventListener("keydown", ({ key }) => {
    if (key === "Escape") show(openAnswer(state, null));
  });
  return node;
}

/**
 * Of which side the open answer is, and the way to that of the other one. The link keeps its `id`, so the focus stays.
 * @param {Opened} opened
 * @param {Row} row
 * @param {Sides} sides
 * @param {Name} shown
 * @param {State} state
 */
function drawSides(opened, row, sides, shown, state) {
  const { data } = opened;
  const { words } = data;
  const other = sides[shown === "first" ? "against" : "first"];
  const line = row[other.place];
  const title = el("p", { class: "whose" }, say(words, "comparison.answer_of", { side: sides[shown].name }));
  if (line === null) return [title, el("p", {}, say(words, "comparison.never_asked", { side: other.name }))];
  const href = write(data, openAnswer(state, line));
  const link = el("a", { id: "other-side", href }, say(words, "comparison.see_other", { side: other.name }));
  return [title, el("div", { class: "other-side" }, link, drawSign(describeRow(opened, line, other.source)))];
}
