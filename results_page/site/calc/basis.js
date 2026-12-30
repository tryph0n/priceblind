/* The questions that the figures of a view stand on: how many each line has, and how many of them have no figure. */

import { makeLines, readLine } from "./lines.js";
import { makeChart } from "./points.js";
import { findFilter, findLabel, findMeasure, MODEL, ROUND } from "./view.js";

/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./lines.js").QuestionLine} QuestionLine */
/** @typedef {import("./points.js").Chart} Chart */
/** @typedef {import("./points.js").Point} Point */
/** @typedef {import("./view.js").View} View */

/**
 * The questions of one line: those of its last round with a figure, when the line has one point for each round.
 * @typedef {object} Counted
 * @property {string} name
 * @property {number} total those with a figure. In a list, those of the shops that the source graded
 * @property {number} asked
 * @property {boolean} isElsewhere did another source grade one of those without a figure?
 * @property {number} persons
 * @property {number} all the questions of all its points: two sets with the same number are the same set
 * @property {string} [round] the number of its round, when the line has others
 * @property {boolean} [isAlone] does this round alone give its questions? The others have none that the measure can count
 */

/**
 * What the figures stand on. `isUngraded`: there are questions, and the source graded none of them. `hasCountable`: the
 * measure can count some of them. It is false when the rounds have no question in common.
 * @typedef {{ source: string | null, lines: Counted[], isUngraded: boolean, hasCountable: boolean }} Basis
 */

/**
 * The questions of the list of Answers. It is one line.
 * @param {Opened} opened
 * @param {View} view
 * @returns {Basis}
 */
export function countList(opened, view) {
  const { lines: asked, source } = makeLines(opened, view);
  const { length: total } = asked.filter(findCountable(opened, view));
  const persons = asked.filter((one) => one.is_first_by_person).length;
  const line = { name: MODEL, total, asked: asked.length, all: asked.length, persons, isElsewhere: false };
  const isUngraded = asked.length > 0 && asked.every(({ result }) => result === null);
  return { source, lines: asked.length > 0 ? [line] : [], isUngraded, hasCountable: total > 0 };
}

/**
 * The questions of each line of the chart that has a figure.
 * @param {Opened} opened
 * @param {View} view
 * @param {Chart} [chart] the one of this view, when it is made already: it is long to make
 * @returns {Basis}
 */
export function countPoints(opened, view, chart = makeChart(opened, view)) {
  const { data } = opened;
  const { source, asked, lines: drawn } = chart;
  const measure = findMeasure(data, view.measure);
  const { column } = findFilter(data, view.split_by);
  const countable = asked.filter(findCountable(opened, view));
  const lines = drawn.flatMap(({ key, points }) => {
    const last = points.findLast(({ total }) => total > 0);
    if (!last) return [];
    const isOverRounds = view.along === ROUND; // along the shops or the kinds, each point has its own questions
    const mine = asked.filter((one) => readLine(one, column) === key && (!isOverRounds || one.round === last.at));
    const unread = measure.needs_grade ? mine.filter((one) => readLine(one, measure.column) === null) : [];
    const line = {
      name: findLabel(data, view.split_by, key),
      ...{ total: add(isOverRounds ? [last] : points, "total"), asked: mine.length, all: add(points, "questions") },
      persons: add(isOverRounds ? [last] : points, "persons"),
      isElsewhere: hasOtherGrades(opened, unread, source),
    };
    if (!isOverRounds || points.length === 1) return [line];
    const giving = new Set(countable.filter((one) => readLine(one, column) === key).map((one) => one.round));
    return [{ ...line, round: findLabel(data, ROUND, last.at), isAlone: giving.size === 1 }];
  });
  return { source, lines, isUngraded: drawn.length > 0 && lines.length === 0, hasCountable: countable.length > 0 };
}

/**
 * @param {Point[]} points
 * @param {"total" | "persons" | "questions"} field
 */
function add(points, field) {
  return points.reduce((sum, point) => sum + (point[field] ?? 0), 0);
}

/**
 * Which questions the measure can count: a shop that the source did not grade gives none, when it needs a grade.
 * @param {Opened} opened
 * @param {View} view
 * @returns {(line: QuestionLine) => boolean}
 */
function findCountable({ data }, view) {
  const { needs_grade } = findMeasure(data, view.measure);
  return ({ is_graded }) => is_graded || !needs_grade;
}

/**
 * Did another source grade an answer to one of these questions?
 * @param {Opened} opened
 * @param {QuestionLine[]} lines
 * @param {string | null} source
 */
function hasOtherGrades({ answers }, lines, source) {
  const grades = lines.flatMap((line) => line.answers).flatMap((index) => answers[index].grades);
  return grades.some((grade) => grade.source !== source);
}
