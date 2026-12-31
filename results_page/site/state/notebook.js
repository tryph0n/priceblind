/* The grades of a set in this browser: one entry of `localStorage` for each answer, under the code of the set, and one
 * for the place of the person. An entry for each answer lets two tabs grade side by side: neither writes over what the
 * other one graded. The browser can refuse to save (a private window, a frame of another site, a full disk): the grades
 * then stay in the page, each gesture tries again to save them, and the browser asks before it closes the page, until the
 * person takes a copy. It still asks for a grade that is only begun, because no copy has it.
 */

import { writeNotes } from "../calc/copied-text.js";
import { isGradeOf, readGrade, writeGrade } from "../calc/saved-grade.js";
import { findState } from "../calc/way.js";
import { makeCopies } from "./copies.js";
import { readText, writeText } from "./storage.js";

/** @typedef {import("../data/to-grade.js").Answer} Answer */
/** @typedef {import("../calc/grade.js").Grade} Grade */
/** @typedef {ReturnType<typeof openNotebook>} Notebook */

/** The start of each key. The code of the set follows, then the number of the answer: former.js reads them too. */
export const PREFIX = "priceblind.notes.";

/** @param {import("../data/to-grade.js").ToGrade} data */
export function openNotebook({ set, rule, answers }) {
  const own = PREFIX + set;
  const keyOf = (/** @type {Answer} */ { number }) => `${own}.${number}`;
  /** @type {Record<number, Grade>} */
  const grades = {};
  /** @type {Set<Answer>} */
  const unkept = new Set(); // their grade is only in this page
  /** @type {Set<Answer>} */
  const damaged = new Set(); // what was saved for them is no grade, and nobody graded them again
  let [place, isPlaceKept] = [readPlace(own), true];
  const head = { set, rule, total: answers.length };
  const isBegun = (/** @type {Answer} */ answer) => findState(answer, grades) === "begun";
  const warn = () => warnBeforeClosing(unkept.size > 0 && (!copies.isDone() || [...unkept].some(isBegun)));
  const copies = makeCopies(own, () => writeNotes(head, answers, grades), warn);

  const savePlace = () => {
    isPlaceKept = writeText(own, JSON.stringify({ rule, total: answers.length, place }));
  };
  const saveGrades = () => {
    for (const answer of unkept) {
      if (writeText(keyOf(answer), writeGrade(answer, grades[answer.number]))) unkept.delete(answer);
    }
    warn();
  };
  const read = () => {
    for (const answer of answers) readAgain(answer, readText(keyOf(answer)), { grades, unkept, damaged });
    saveGrades(); // and not the place: two tabs that answer each other's place would never stop
  };
  read();

  return {
    grades,
    copies,
    /** The place of the last visit: what its address named. */
    readPlace: () => place,
    /** Is there something that the browser did not save? */
    isRefused: () => !isPlaceKept || unkept.size > 0,
    /** The numbers of the answers whose saved grade cannot be read. */
    listDamaged: () => [...damaged].map(({ number }) => number),
    /** @param {string} next */
    keepPlace(next) {
      place = next;
      savePlace();
      saveGrades();
    },
    keepGrade(/** @type {Answer} */ answer, /** @type {Grade} */ grade) {
      grades[answer.number] = grade;
      damaged.delete(answer);
      unkept.add(answer);
      saveGrades();
      if (!isPlaceKept) savePlace();
    },
    /** Read again what is saved: another tab may have graded, or somebody erased it. */
    read,
  };
}

/**
 * Take what is saved for an answer, unless the page has a newer grade.
 * @param {Answer} answer
 * @param {string | null} text
 * @param {{ grades: Record<number, Grade>, unkept: Set<Answer>, damaged: Set<Answer> }} known
 */
function readAgain(answer, text, { grades, unkept, damaged }) {
  if (unkept.has(answer)) return;
  const saved = text === null ? null : readGradeOf(answer, text);
  if (saved) {
    grades[answer.number] = saved;
    damaged.delete(answer);
  } else if (grades[answer.number]) {
    unkept.add(answer); // erased or damaged since: the page still has it
  } else if (text !== null) damaged.add(answer);
}

/**
 * Follow what another tab saves, or erases. A page that was out of sight may have missed it.
 * @param {() => void} update
 */
export function followTabs(update) {
  addEventListener("storage", ({ key }) => {
    if (key === null || key.startsWith(PREFIX)) update();
  });
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") update();
  });
}

/**
 * The listener is there only while a grade would be lost: it can keep a page out of the memory of Back.
 * @param {boolean} isNeeded
 */
function warnBeforeClosing(isNeeded) {
  if (isNeeded) addEventListener("beforeunload", askToStay);
  else removeEventListener("beforeunload", askToStay);
}

/** @param {BeforeUnloadEvent} event */
function askToStay(event) {
  event.preventDefault();
}

/** @param {string} own */
function readPlace(own) {
  try {
    const { place } = JSON.parse(readText(own) ?? "{}");
    return typeof place === "string" ? place : null;
  } catch {
    return null;
  }
}

/**
 * @param {Answer} answer
 * @param {string} text
 */
function readGradeOf(answer, text) {
  const saved = readGrade(text);
  return saved && isGradeOf(answer, saved) ? saved.grade : null;
}
