/* What a person reads before they grade: what the customer asked, what came on the screen, and the expected answer. */

import { keepAmounts } from "../calc/amounts.js";
import { cutAtGradeWords } from "../calc/expected.js";
import { describeMistake, quotePiece, toggleProof } from "../calc/grade.js";
import { el, makeScrollable } from "../parts/dom.js";
import { SEND } from "./grade-send-words.js";
import { NOTICES, nameShop, READ, writeConversation, writeEnd, writeNumber } from "./grade-words.js";

/** @typedef {import("../data/to-grade.js").Answer} Answer */
/** @typedef {import("../data/to-grade.js").Piece} Piece */
/** @typedef {import("../data/to-grade.js").Card} Card */

/**
 * A piece with its index in `answer.screen`.
 * @typedef {{ piece: Piece, place: number }} Placed
 */

/**
 * Makes of a node with this piece something to touch, or gives it back as it is.
 * @typedef {(node: HTMLElement, placed: Placed) => HTMLElement} Touch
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
  const number = el("b", { class: "number", "aria-hidden": "true" }, String(answer.number)); // the title says it too
  return el("div", { class: "asked" }, number, el("p", { class: "shop" }, nameShop(answer.shop)), title);
}

/**
 * @param {number} total
 * @param {HTMLElement} send the way out of the grades
 * @param {HTMLElement[]} marked the buttons of the answers with a doubt or a remark
 */
export function drawEnd(total, send, marked) {
  const again = marked.length > 0 ? [el("h2", {}, NOTICES.marked), el("ul", { class: "hundred" }, ...marked)] : [];
  return el("div", { class: "asked" }, el("h1", {}, writeEnd(total)), el("p", {}, SEND.end), send, ...again);
}

/** @param {Answer} answer */
export function drawExpected({ key }) {
  const parts = cutAtGradeWords(keepAmounts(key)).map((part, index) => (index % 2 === 1 ? el("b", {}, part) : part));
  const text = makeScrollable(el("p", { class: "expected" }, ...parts)); // a long one, beside the answer
  return el("section", { class: "part key" }, el("h2", {}, READ.expected), text);
}

/**
 * What the customer read, message by message. After "a mistake", each part of it can be touched, to say where.
 * @param {Answer} answer
 * @param {import("../calc/grade.js").Grade} grade
 * @param {import("./grade-form.js").Gestures} gestures
 */
export function drawScreen(answer, grade, { change }) {
  const isOpen = describeMistake(grade).isOn === true;
  /** @type {Touch} */
  const touch = (node, { piece, place }) => {
    if (!isOpen || piece.kind === "no_answer") return node;
    const text = quotePiece(piece);
    const isOn = grade.proof.some((one) => one.place === place);
    return makeTouch(node, `piece-${place}`, text, isOn, () => change(toggleProof(grade, { place, text })));
  };
  const rest = answer.messages.slice(answer.asked).map((text) => drawMessage(READ.unanswered, text, answer.language));
  return el(
    "section",
    { class: "part" },
    el("h2", {}, READ.read),
    ...(isOpen ? [el("p", { class: "quiet" }, READ.touch)] : []),
    el(
      "div",
      { class: "screen" },
      ...splitMessages(answer.screen).flatMap((placed) => drawTurn(answer, placed, touch)),
      ...rest,
    ),
  );
}

/**
 * A box to tick over a part of the screen, whose words are its name.
 * @param {HTMLElement} node
 * @param {string} id
 * @param {string} name
 * @param {boolean} isOn
 * @param {() => void} toggle
 */
function makeTouch(node, id, name, isOn, toggle) {
  const input = /** @type {HTMLInputElement} */ (el("input", { type: "checkbox", id, "aria-label": name }));
  input.checked = isOn;
  input.addEventListener("change", toggle);
  const label = node.tagName === "SPAN" ? el("label", { class: "touch" }, input, node) : node;
  if (label === node) {
    node.classList.add("touch", "is-block");
    node.append(input);
  }
  return label;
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
 * @param {Touch} touch
 */
function drawTurn(answer, placed, touch) {
  const [heads, said, cards, lines] = [[], [], [], []].map(() => /** @type {Node[]} */ ([]));
  for (const one of placed) {
    const { piece } = one;
    if (piece.kind === "customer") heads.push(drawMessage(READ.customer, piece.text, piece.language));
    else if (piece.kind === "no_answer") lines.push(el("p", {}, READ.empty));
    else if (piece.kind === "sentence") said.push(touch(drawSentence(piece), one), document.createTextNode(" "));
    else if (piece.kind === "card") cards.push(touch(drawCard(piece), one));
    else if (piece.kind === "safety") cards.at(-1)?.appendChild(el("p", { lang: piece.language }, piece.text));
    else lines.push(touch(drawLine(piece), one));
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
    return el(
      "p",
      { class: "delivery", lang: piece.language },
      ...parts.map((part) => el("span", {}, keepAmounts(part))),
    );
  }
  return el("p", { class: piece.kind, lang: piece.language }, keepAmounts(piece.text));
}
