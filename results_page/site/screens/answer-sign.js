/* The result of an answer, as the list and the open answer show it: a mark, then always its words. */

import { el } from "../parts/dom.js";
import { drawResultMark } from "../parts/marks.js";
import { joinWords } from "../parts/words.js";

/**
 * The mark, then in words what it says and the exact faults.
 * @param {import("./answer-words.js").Sign} sign
 */
export function drawSign({ result, words, faults, tries, note }) {
  const hasFault = faults.length > 0;
  const fault = [...(hasFault ? [joinWords(faults)] : []), ...(tries === null ? [] : [tries])].join(" ");
  const said = el("span", {}, words);
  if (hasFault) said.append(", ", el("strong", {}, fault));
  if (note !== null) said.append(", ", el("span", { class: "quiet" }, note));
  return el("div", { class: "sign" }, drawResultMark(result, hasFault), said);
}
