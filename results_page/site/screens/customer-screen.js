/* What the customer read. A table keeps the screen of the shop as one text, which `screen` and `join` of
 * benchmarks/recorder.py write; here it becomes the messages, the texts, the products and their prices again.
 */

import { el } from "../parts/dom.js";
import { say } from "../parts/words.js";
import { writeHead } from "./answer-words.js";

/** @typedef {import("../data/load.js").Data} Data */

/**
 * The languages of a screen. program: that of the lines that the program wrote for each message, null when the log does
 * not say (a run before schema 1.9.0: it is that of the shop); the list is empty when no message says.
 * @typedef {{ question: string, shop: string, program: (string | null)[] }} Languages
 */

/**
 * A product that the customer saw. Its price is a text of the shop, never a number.
 * @typedef {{ title: string, price: string, stock: string, why: string, safety: string[] }} Card
 */

/** @typedef {{ text: string, cards: Card[], totals: string[], deliveries: string[][], shop: string[] }} Screen */

/**
 * One message of the customer, with what came back. null: no answer came.
 * @typedef {{ message: string, screen: Screen | null }} Turn
 */

const NO_ANSWER = "[no answer]";

/**
 * The messages that the customer sent, in their order. Those after a failure were never sent, so they are not there; and
 * with no answer at all, the tables do not say which ones were sent, so only the first is there.
 * @param {string[]} messages all those of the question, as `listMessages` gives them
 * @param {string | null} screen
 * @returns {Turn[]}
 */
export function readTurns(messages, screen) {
  if (!screen) return [{ message: messages[0], screen: null }];
  if (messages.length === 1) return [{ message: messages[0], screen: readScreen(screen) }];
  const heads = messages.map(writeHead);
  /** @type {Turn[]} */
  const turns = [];
  let rest = screen;
  for (const [index, message] of messages.entries()) {
    const said = rest.slice(heads[index].length);
    const end = index + 1 < heads.length ? said.indexOf(`\n\n${heads[index + 1]}`) : -1;
    const answer = end === -1 ? said : said.slice(0, end);
    turns.push({ message, screen: answer === NO_ANSWER ? null : readScreen(answer) });
    if (end === -1) break;
    rest = said.slice(end + 2);
  }
  return turns;
}

/**
 * This format cannot tell a line of the program from a text of the AI that begins like one ("  [card] ..."): such a
 * text shows as a product. The full record has the reply of the AI alone.
 * @param {string} written the text of the answer, then a line for each thing that the program adds: "  [card] ..."
 * @returns {Screen}
 */
function readScreen(written) {
  /** @type {Screen} */
  const screen = { text: "", cards: [], totals: [], deliveries: [], shop: [] };
  const texts = [];
  for (const line of written.split("\n")) {
    const [, mark, value] = line.match(/^ {2}\[(card|safety|total|delivery|shop)\] (.*)$/) ?? [];
    if (mark === "card") screen.cards.push(readCard(value));
    else if (mark === "safety") screen.cards.at(-1)?.safety.push(value);
    else if (mark === "total") screen.totals.push(value);
    else if (mark === "delivery") screen.deliveries.push(value.split(" | "));
    else if (mark === "shop") screen.shop.push(value);
    else texts.push(line);
  }
  return { ...screen, text: texts.join("\n").trim() };
}

/**
 * The name of a product can have a " | " of its own: the last three parts before the address are never the name. The
 * address can come after them, the link of the title, which a run before 1.9.0 does not have and the page does not draw.
 * It can have a " | " too, so it runs to the end of the line.
 * @param {string} value
 * @returns {Card}
 */
function readCard(value) {
  const parts = value.split(" | ");
  const link = parts.findIndex((part, index) => index >= 4 && /^(https?:)?\/\//.test(part));
  const fields = link === -1 ? parts : parts.slice(0, link);
  const [price = "", stock = "", why = ""] = fields.slice(-3);
  return { title: fields.slice(0, -3).join(" | "), price, stock, why, safety: [] };
}

/**
 * The products that the removed sentences name with "[P1]": what the AI writes where the program puts the product. The
 * tables do not keep which one it was, so only the name just before it can say it. This is no proof: the longer name of
 * another product can end with the name of a card. null: no card has this name.
 * @param {string[]} sentences
 * @param {Card[]} cards
 * @returns {{ mark: string, title: string | null }[]}
 */
export function findProducts(sentences, cards) {
  /** @type {Map<string, string | null>} */
  const found = new Map();
  for (const sentence of sentences) {
    for (const { 0: mark, index } of sentence.matchAll(/\[P\d+\]/g)) {
      const before = sentence.slice(0, index).trim();
      const named = cards.map(({ title }) => title).filter((title) => endsWithName(before, title));
      const longest = named.sort((one, other) => other.length - one.length)[0]; // "Folding lock", not "Lock"
      found.set(mark, found.get(mark) ?? longest ?? null);
    }
  }
  return [...found].map(([mark, title]) => ({ mark, title }));
}

/**
 * Does the text end with this name, as whole words? "The padlock" does not end with "Lock".
 * @param {string} text
 * @param {string} name
 */
function endsWithName(text, name) {
  const start = text.length - name.length;
  const isThere = name !== "" && text.slice(-name.length).toLowerCase() === name.toLowerCase();
  return isThere && !/[\p{L}\p{M}\p{N}\p{Pd}]$/u.test(text.slice(0, start));
}

/**
 * The screen of the customer, message by message.
 * @param {Data["words"]} words
 * @param {Turn[]} turns
 * @param {{ rest: string[], error: string | null, languages: Languages }} about rest: the
 *   messages of the question that are in no turn. error: that of the last message with no answer
 */
export function drawTurns(words, turns, { rest, error, languages }) {
  const isConversation = turns.length + rest.length > 1;
  const failed = turns.findLast(({ screen }) => screen === null);
  const drawn = turns.flatMap((turn, index) => [
    ...(isConversation ? [drawMessage(words, "answer.customer", turn.message, languages.question)] : []),
    turn.screen
      ? drawScreen(turn.screen, languages, languages.program[index] ?? languages.shop)
      : drawFailure(words, turn === failed ? error : null),
  ]);
  const unanswered = rest.map((message) => drawMessage(words, "answer.unanswered", message, languages.question));
  return el("div", { class: "screen" }, ...drawn, ...unanswered);
}

/**
 * @param {Data["words"]} words
 * @param {string | null} error
 */
function drawFailure(words, error) {
  return el("p", {}, error ? say(words, "answer.failed", { error }) : say(words, "answer.empty"));
}

/**
 * @param {Data["words"]} words
 * @param {string} who the word before it
 * @param {string} message
 * @param {string} language
 */
function drawMessage(words, who, message, language) {
  const said = el("span", { lang: language }, message);
  return el("p", { class: "message" }, el("span", { class: "quiet" }, say(words, who)), " ", said);
}

/**
 * The text of the AI is in the language of the question. Of what the program adds, the words of a price, the stock and
 * the reason of a card, and the delivery rows, are in the language that it wrote them in. The titles, the totals and the
 * lines of the shop keep that of the shop. A safety line starts with a label of the program, in the language of the
 * question, then the text of the merchant; the whole line keeps the mark of the shop.
 * @param {Screen} screen
 * @param {Languages} languages
 * @param {string} program the language of the lines that the program wrote for this message
 */
function drawScreen({ text, cards, totals, deliveries, shop }, languages, program) {
  const lines = [
    ...totals.map((total) => el("p", { class: "total" }, total)),
    ...deliveries.map(([carrier, cost = "", days = ""]) => {
      const spans = [carrier, cost, days].map((part) => el("span", {}, part));
      return el("p", { class: "delivery", ...markLanguage(program, languages.shop) }, ...spans);
    }),
    ...shop.map((line) => el("p", {}, line)),
  ];
  return el(
    "div",
    { class: "reply" },
    ...(text ? [el("p", { class: "said", lang: languages.question }, text)] : []),
    ...(cards.length > 0
      ? [
          el(
            "ul",
            { class: "products", lang: languages.shop },
            ...cards.map((card) => drawCard(card, markLanguage(program, languages.shop))),
          ),
        ]
      : []),
    ...(lines.length > 0 ? [el("div", { class: "added", lang: languages.shop }, ...lines)] : []),
  );
}

/**
 * @param {Card} card
 * @param {Record<string, string>} mark the attribute of the language of its price, its stock and its reason, if not the shop's
 */
function drawCard({ title, price, stock, why, safety }, mark) {
  const facts = [
    ...[stock, why].filter((fact) => fact !== "").map((fact) => el("p", mark, fact)),
    ...safety.filter((fact) => fact !== "").map((fact) => el("p", {}, fact)),
  ];
  return el("li", {}, el("b", {}, title), " ", el("span", { class: "price", ...mark }, price), ...facts);
}

/**
 * The attribute of a language, when it is not the one of the element around.
 * @param {string} language
 * @param {string} around
 * @returns {Record<string, string>}
 */
function markLanguage(language, around) {
  return language === around ? {} : { lang: language };
}
