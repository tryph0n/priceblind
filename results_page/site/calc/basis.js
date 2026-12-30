/* The questions that the figures of a view stand on: how many each line has, and how many of them have no figure. */

import { makeLines, readLine } from "./lines.js";
import { makeChart } from "./points.js";
import { findFilter, findLabel, findMeasure, MODEL, ROUND, SOURCE } from "./view.js";

/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./lines.js").QuestionLine} QuestionLine */
/** @typedef {import("./points.js").Point} Point */
/** @typedef {import("./view.js").View} View */

/**
 * The questions of one line: those of its last round with a figure, when the line has one point for each round.
 * @typedef {object} Counted
 * @property {string} name
 * @property {number} total those that its sentence counts: with a figure for a chart, all of them for a list
 * @property {number} asked
 * @property {number} left those without a figure, or without a grade in a list
 * @property {number} own those of the shops that the source did not grade: they keep their own questions, and not only
 *   the common ones
 * @property {boolean} isElsewhere did another source grade one of those that are `left`?
 * @property {number} persons
 * @property {number} all the questions of all its points: two sets with the same number are the same set
 * @property {string} [round] the number of its round, when the line has others
 */

/**
 * What the figures stand on. `isUngraded`: there are questions, and the source graded none of them. `hasCountable`: the
 * measure can count some of them. It is false when the rounds have no question in common.
 * @typedef {{ source: string | null, lines: Counted[], isUngraded: boolean, hasCountable: boolean }} Basis
 */

/**
 * The rounds that give the common questions. A round gives them when the line has questions in it, and grades of this
 * source when the measure needs some.
 * @typedef {object} GivingRounds
 * @property {string[] | null} numbers null: not the same rounds for each line
 * @property {boolean} isChosen did the visitor choose some rounds?
 * @property {"grades" | "answers" | null} lack what the other rounds shown lack. Without a choice, nobody expects a round
 *   without answers. null: there is no other round
 */

/**
 * The questions of the list of Answers. It is one line.
 * @param {Opened} opened
 * @param {View} view
 * @returns {Basis}
 */
export function countList(opened, view) {
  const { lines, source } = makeLines(opened, view);
  if (lines.length === 0) return { source, lines: [], isUngraded: false, hasCountable: false };
  const total = lines.length;
  const unread = lines.filter(({ result }) => result === null);
  const line = {
    name: MODEL,
    ...{ total, asked: total, left: unread.length, all: total },
    persons: lines.filter((one) => one.is_first_by_person).length,
    own: countOwn(findMeasure(opened.data, view.measure), lines),
    isElsewhere: hasOtherGrades(opened, unread, source),
  };
  return { source, lines: [line], isUngraded: unread.length === total, hasCountable: true };
}

/**
 * The questions of each line of the chart that has a figure.
 * @param {Opened} opened
 * @param {View} view
 * @returns {Basis}
 */
export function countPoints(opened, view) {
  const { data } = opened;
  const { lines: asked } = makeLines(opened, view);
  const { source, lines: drawn } = makeChart(opened, view);
  const measure = findMeasure(data, view.measure);
  const { column } = findFilter(data, view.split_by);
  const lines = drawn.flatMap(({ key, points }) => {
    const last = points.findLast(({ total }) => total > 0);
    if (!last) return [];
    const isOverRounds = view.along === ROUND; // along the shops or the kinds, each point has its own questions
    const mine = asked.filter((one) => readLine(one, column) === key && (!isOverRounds || one.round === last.at));
    const unread = measure.needs_grade ? mine.filter((one) => readLine(one, measure.column) === null) : [];
    const total = add(isOverRounds ? [last] : points, "total");
    const line = {
      name: findLabel(data, view.split_by, key),
      ...{ total, asked: mine.length, left: mine.length - total, all: add(points, "questions") },
      persons: add(isOverRounds ? [last] : points, "persons"),
      own: countOwn(measure, mine),
      isElsewhere: hasOtherGrades(opened, unread, source),
    };
    return [isOverRounds && points.length > 1 ? { ...line, round: findLabel(data, ROUND, last.at) } : line];
  });
  const hasCountable = asked.some(({ is_graded }) => is_graded || !measure.needs_grade);
  return { source, lines, isUngraded: drawn.length > 0 && lines.length === 0, hasCountable };
}

/**
 * Which rounds give the common questions of a view over the rounds.
 * @param {Opened} opened
 * @param {View} view
 * @param {string | null} source of the grades of this view
 * @returns {GivingRounds}
 */
export function findGivingRounds(opened, view, source) {
  const { data } = opened;
  const chosen = view.filters[ROUND] ?? [];
  const filters = { ...view.filters, ...(source === null ? {} : { [SOURCE]: [source] }) };
  const { lines } = makeLines(opened, { ...view, filters, round: null, along: ROUND, all_questions: true });
  const { needs_grade } = findMeasure(data, view.measure);
  const { column } = findFilter(data, view.split_by);
  /** @type {Map<unknown, { asked: Set<string>, giving: Set<string> }>} */
  const found = new Map();
  for (const line of lines) {
    const key = readLine(line, column);
    const { asked, giving } = found.get(key) ?? { asked: new Set(), giving: new Set() };
    asked.add(line.round);
    if (line.is_graded || !needs_grade) giving.add(line.round);
    found.set(key, { asked, giving });
  }
  const drawn = [...found.values()].filter(({ giving }) => giving.size > 0);
  const lists = drawn.map(({ giving }) => data.rounds.filter(({ key }) => giving.has(key)).map(({ key }) => key));
  const [first] = lists;
  const isSame = lists.length > 0 && lists.every((list) => list.join() === first.join());
  const isUngraded = drawn.some(({ asked, giving }) => giving.size < asked.size);
  const isUnanswered = drawn.some(({ asked }) => chosen.some((round) => !asked.has(round)));
  return {
    numbers: isSame ? first.map((round) => findLabel(data, ROUND, round)) : null,
    isChosen: chosen.length > 0,
    lack: isUngraded ? "grades" : isUnanswered ? "answers" : null,
  };
}

/**
 * @param {Point[]} points
 * @param {"total" | "persons" | "questions"} field
 */
function add(points, field) {
  return points.reduce((sum, point) => sum + (point[field] ?? 0), 0);
}

/**
 * How many questions are of a shop that the source did not grade, when the measure needs a grade.
 * @param {import("../data/load.js").Measure} measure
 * @param {QuestionLine[]} lines
 */
function countOwn({ needs_grade }, lines) {
  return needs_grade ? lines.filter(({ is_graded }) => !is_graded).length : 0;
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
