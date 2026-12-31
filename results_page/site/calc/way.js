/* The way through the answers to grade: which one is next, and how many are left. */

import { findMissing, isMarked, saysMore } from "./grade.js";

/** @typedef {import("../data/to-grade.js").Answer} Answer */

/**
 * What the checks of a grade read of its answer, with its number.
 * @typedef {import("./grade.js").Graded & { number: number }} Numbered
 */

/**
 * The grades that the person began, by the number of their answer.
 * @typedef {Readonly<Record<number, import("./grade.js").Grade>>} Grades
 */

/**
 * @param {Numbered} answer
 * @param {Grades} grades
 */
export function isGraded(answer, grades) {
  const grade = grades[answer.number];
  return grade !== undefined && findMissing(answer, grade) === null;
}

/**
 * Is an answer graded, begun or left? A doubt or a remark begins no grade.
 * @param {Numbered} answer
 * @param {Grades} grades
 */
export function findState(answer, grades) {
  if (isGraded(answer, grades)) return "graded";
  const grade = grades[answer.number];
  const isBegun = grade && (grade.answered !== null || grade.hasMistake !== null || saysMore(grade));
  return isBegun ? "begun" : "left";
}

/**
 * The answers still to grade, in their order.
 * @param {Answer[]} answers
 * @param {Grades} grades
 */
export function listLeft(answers, grades) {
  return answers.filter((answer) => !isGraded(answer, grades));
}

/** The answers that the arrows can go through: all, those left to grade, or those with a doubt or a remark. */
export const WAYS = /** @type {const} */ (["all", "left", "marked"]);
/** @typedef {typeof WAYS[number]} Way */

/**
 * @param {Answer[]} answers
 * @param {Grades} grades
 * @param {Way} way
 */
export function listWay(answers, grades, way) {
  if (way === "left") return listLeft(answers, grades);
  if (way === "all") return answers;
  return answers.filter(({ number }) => grades[number] && isMarked(grades[number]));
}

/**
 * The way that the arrows take. One with no answer leads nowhere: they then go through all of them.
 * @param {Answer[]} answers
 * @param {Grades} grades
 * @param {Way} chosen
 * @returns {Way}
 */
export function settleWay(answers, grades, chosen) {
  return listWay(answers, grades, chosen).length > 0 ? chosen : "all";
}

/**
 * The first answer of a list after this number, or before it, or null at the end. Any list in the order of the numbers
 * will do: all the answers, or only some of them.
 * @param {Answer[]} answers
 * @param {number} from
 * @param {1 | -1} way
 */
export function findNeighbour(answers, from, way) {
  const found =
    way === 1 ? answers.find(({ number }) => number > from) : answers.findLast(({ number }) => number < from);
  return found ?? null;
}

/**
 * The next answer to grade after this number. After the last one it begins again from the first, and null says that none is
 * left.
 * @param {Answer[]} answers
 * @param {Grades} grades
 * @param {number} from
 */
export function findNextToGrade(answers, grades, from) {
  const left = listLeft(answers, grades);
  return findNeighbour(left, from, 1) ?? left[0] ?? null;
}
