/* What a person reads before they grade: what the customer asked, what came on the screen, and the expected answer. */

import { cutAtGradeWords } from "../calc/expected.js";
import { el, makeScrollable } from "../parts/dom.js";
import { nameShop, READ, writeConversation, writeNumber } from "./grade-words.js";

/** @typedef {import("../data/to-grade.js").Answer} Answer */
/** @typedef {import("../data/to-grade.js").Piece} Piece */
/** @typedef {import("../data/to-grade.js").Card} Card */

/**
 * A piece with its index in `answer.screen`.
 * @typedef {{ piece: Piece, place: number }} Placed
 */

/**
 * The shop, and the question as the title. The messages of a conversation come with their answers, so its title says how
 * many there are.
 * @param {Answer} answer
 */
export function drawAsked(answer) {
  const isConversation = answer.messages.length > 1;
  const title = isConversation
    ? el("h1", {}, writeConversation(answer))
    : el("h1", { class: "is-asked" }, el("span", { lang: answer.language }, answer.messages[0]));
  title.prepend(el("span", { class: "unseen" }, writeNumber(answer.number)));
  return el("div", { class: "asked" }, el("p", { class: "shop" }, nameShop(answer.shop)), title);
}

/** @param {Answer} answer */
export function drawExpected({ key }) {
  const parts = cutAtGradeWords(key).map((part, index) => (index % 2 === 1 ? el("b", {}, part) : part));
  const text = makeScrollable(el("p", { class: "expected" }, ...parts)); // a long one, beside the answer
  return el("section", { class: "part key" }, el("h2", {}, READ.expected), text);
}

/**
 * What the customer read, message by message.
 * @param {Answer} answer
 */
export function drawScreen(answer) {
  const rest = answer.messages.slice(answer.asked).map((text) => drawMessage(READ.unanswered, text, answer.language));
  return el(
    "section",
    { class: "part" },
    el("h2", {}, READ.read),
    el(
      "div",
      { class: "screen" },
      ...splitMessages(answer.screen).flatMap((placed) => drawTurn(answer, placed)),
      ...rest,
    ),
  );
}

/**
 * A line of the customer begins a message. An answer to one question has no such line.
 * @param {Piece[]} screen
 * @returns {Placed[][]}
 */
function splitMessages(screen) {
  /** @type {Placed[][]} */
  const messages = [];
  for (const [place, piece] of screen.entries()) {
    if (piece.kind === "customer" || messages.length === 0) messages.push([]);
    messages[messages.length - 1].push({ piece, place });
  }
  return messages;
}

/**
 * @param {Answer} answer
 * @param {Placed[]} placed
 */
function drawTurn(answer, placed) {
  const [heads, said, cards, lines] = [[], [], [], []].map(() => /** @type {Node[]} */ ([]));
  for (const { piece } of placed) {
    if (piece.kind === "customer") heads.push(drawMessage(READ.customer, piece.text, piece.language));
    else if (piece.kind === "no_answer") lines.push(el("p", {}, READ.empty));
    else if (piece.kind === "sentence") said.push(drawSentence(piece), document.createTextNode(" "));
    else if (piece.kind === "card") cards.push(drawCard(piece));
    else if (piece.kind === "safety") cards.at(-1)?.appendChild(el("p", { lang: piece.language }, piece.text));
    else lines.push(drawLine(piece));
  }
  return [
    ...heads,
    el(
      "div",
      { class: "reply" },
      ...(said.length > 0 ? [el("p", { class: "said" }, ...said)] : []),
      ...(cards.length > 0 ? [el("ul", { class: "products", lang: answer.shop_language }, ...cards)] : []),
      ...(lines.length > 0 ? [el("div", { class: "added" }, ...lines)] : []),
    ),
  ];
}

/**
 * @param {string} who
 * @param {string} text
 * @param {string} language
 */
function drawMessage(who, text, language) {
  return el("p", { class: "message" }, el("span", { class: "quiet" }, who), " ", el("span", { lang: language }, text));
}

/** @param {import("../data/to-grade.js").Text} piece */
function drawSentence({ text, language }) {
  return el("span", { lang: language }, text);
}

/** @param {Card} card */
function drawCard({ title, price, stock, note, language }) {
  const facts = [stock, note].filter((fact) => fact !== "").map((fact) => el("p", { lang: language }, fact));
  return el("li", {}, el("b", {}, title), " ", el("span", { class: "price", lang: language }, price), ...facts);
}

/** @param {import("../data/to-grade.js").Text | import("../data/to-grade.js").Delivery} piece */
function drawLine(piece) {
  if (piece.kind === "delivery") {
    const parts = [piece.carrier, piece.cost, piece.days].filter((part) => part !== "");
    return el("p", { class: "delivery", lang: piece.language }, ...parts.map((part) => el("span", {}, part)));
  }
  return el("p", { class: piece.kind, lang: piece.language }, piece.text);
}
