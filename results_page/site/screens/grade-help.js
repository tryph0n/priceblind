/* "Comment noter": the rule of grading in a sheet over the page, open at the part that a person asked for. */

import { el } from "../parts/dom.js";
import { drawResultMark } from "../parts/marks.js";
import { makeSheet } from "../parts/sheet.js";
import { GRADES } from "./grade-form-words.js";
import { GRADE_MEANS, HELP, HELP_NAMES } from "./grade-help-words.js";
import { NUMBERS } from "./grade-words.js";

/** @typedef {import("./grade-help-words.js").Part} Part */

export function makeHelp() {
  const sheet = makeSheet(HELP_NAMES.title, NUMBERS.close);
  const grades = GRADES.flatMap(({ value, mark, name }) => [
    el("dt", {}, drawResultMark(mark), name),
    el("dd", {}, GRADE_MEANS[value]),
  ]);
  const parts = HELP.map(({ part, title, cases }) => {
    const heads = part === "grades" ? [el("dl", {}, ...grades)] : [];
    const list = el("ul", {}, ...cases.map((one) => el("li", {}, one)));
    const node = /** @type {HTMLDetailsElement} */ (el("details", {}, el("summary", {}, title), ...heads, list));
    return { part, node };
  });
  sheet.append(el("div", { class: "help" }, ...parts.map(({ node }) => node)));
  return {
    sheet,
    /** @param {Part} asked the other parts are closed, one touch away */
    open(asked) {
      sheet.showModal();
      for (const { part, node } of parts) node.open = part === asked;
      const found = parts.find(({ part }) => part === asked)?.node;
      found?.querySelector("summary")?.focus({ preventScroll: true });
      found?.scrollIntoView({ block: "start" });
    },
  };
}

/**
 * The button that opens a part of it, where the question is asked.
 * @param {string} id
 * @param {string} name
 * @param {Part} part
 * @param {(part: Part) => void} explain
 */
export function makeAsk(id, name, part, explain) {
  const button = el("button", { type: "button", class: "link", id, "aria-haspopup": "dialog" }, name);
  button.addEventListener("click", () => explain(part));
  return button;
}
