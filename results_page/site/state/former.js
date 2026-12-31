/* The grades of the sets that were on the page before this one. Their answers are not on the page any more, and no grade
 * of theirs goes to a new answer: their text can only be copied. It is made of what the browser saved, because each grade
 * is saved with what the text says of its answer.
 */

import { writeNotes } from "../calc/copied-text.js";
import { readGrade } from "../calc/saved-grade.js";
import { makeCopies } from "./copies.js";
import { PREFIX } from "./notebook.js";
import { listKeys, readText } from "./storage.js";

/**
 * `unreadable`: how many of its grades are damaged, and so not in the text.
 * @typedef {{ set: string, total: number, unreadable: number, copies: import("./copies.js").Copies }} Former
 */

const CODE = /^[0-9a-f]{8}$/;

/**
 * @param {string} present the code of the set on the page
 * @returns {Former[]} those that have something to copy
 */
export function listFormer(present) {
  const names = listKeys().flatMap((key) => (key.startsWith(PREFIX) ? [key.slice(PREFIX.length)] : []));
  const sets = names.filter((name) => CODE.test(name) && name !== present).sort();
  return sets.flatMap((set) => {
    const head = readHead(PREFIX + set);
    if (!head) return [];
    const copies = makeCopies(PREFIX + set, () => {
      const { answers, grades } = readGrades(PREFIX + set, head.total);
      return writeNotes({ set, ...head }, answers, grades);
    });
    if (copies.write().isEmpty) return [];
    return [{ set, total: head.total, unreadable: readGrades(PREFIX + set, head.total).unreadable, copies }];
  });
}

/**
 * What `savePlace` of notebook.js saved.
 * @param {string} own
 * @returns {{ rule: string, total: number } | null}
 */
function readHead(own) {
  try {
    const { rule, total } = JSON.parse(readText(own) ?? "{}");
    return CODE.test(rule) && Number.isInteger(total) ? { rule, total } : null;
  } catch {
    return null;
  }
}

/**
 * @param {string} own
 * @param {number} total
 */
function readGrades(own, total) {
  /** @type {Record<number, import("../calc/grade.js").Grade>} */
  const grades = {};
  const answers = [];
  let unreadable = 0;
  for (let number = 1; number <= total; number += 1) {
    const text = readText(`${own}.${number}`);
    if (text === null) continue;
    const saved = readGrade(text);
    if (saved) {
      grades[number] = saved.grade;
      answers.push({ number, ...saved.answer });
    } else unreadable += 1;
  }
  return { answers, grades, unreadable };
}
