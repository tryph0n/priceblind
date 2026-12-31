/* Reads the answers that a person grades by hand: to-grade.json, or the reason why there are none. Nothing in this file
 * says which model gave an answer.
 */

import { loadPacked } from "./packed.js";

/** The number of the form that this page reads: `FORMAT` of results_page/to_grade.py. */
export const FORMAT = 1;

const FILE = "to-grade.json.gz.txt";

/**
 * A piece of what the customer read. `language` is the one of its words, but for the title of a card, which is in the
 * language of the shop.
 * @typedef {{ kind: "customer" | "sentence" | "safety" | "total" | "delivery_title" | "shop", language: string, text: string }} Text
 * @typedef {{ kind: "card", language: string, title: string, price: string, stock: string, note: string, link: string }} Card
 * @typedef {{ kind: "delivery", language: string, carrier: string, cost: string, days: string }} Delivery
 * @typedef {Text | Card | Delivery | { kind: "no_answer" }} Piece
 */

/**
 * A sentence of the AI on a rule of the shop. `message` counts from 1.
 * @typedef {{ message: number, sentence: string, fate: "kept" | "removed" | "removed by the safety check" }} Written
 */

/**
 * `asked`: how many of `messages` were asked. After one without an answer, the others were not.
 * @typedef {{ number: number, code: string, shop: string, shop_language: string, language: string, is_on_rules: boolean, messages: string[], asked: number, key: string, screen: Piece[], written: Written[] }} Answer
 */

/**
 * The fields are described in `FIELDS` of results_page/to_grade.py. `set` and `rule` are the codes of the answers and of
 * the rule that says how to grade them.
 * @typedef {{ format: number, is_invented: boolean, set: string, rule: string, answers: Answer[] }} ToGrade
 */

/** @typedef {"absent" | "missing" | "unreadable" | "mismatch"} Problem */

/**
 * @param {import("./packed.js").Fetch} [fetchFile]
 * @returns {Promise<{ data: ToGrade, problem?: undefined } | { problem: Problem, data?: undefined }>}
 */
export function loadToGrade(fetchFile) {
  return loadPacked(FILE, FORMAT, fetchFile);
}
