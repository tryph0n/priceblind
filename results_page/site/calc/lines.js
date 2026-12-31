/* The question lines: one for each question of each cell that a view shows. Each number of the page is a count of these
 * lines, and each list shows some of them, so a number and the list that it opens cannot differ.
 */

import { findCommonQuestions, findLastRound, findSource, keepCells, leaveRepeated } from "./cells.js";
import { checkView, findMeasure, isKept, listChosen, ROUND } from "./view.js";

/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/load.js").FaultGroup} FaultGroup */
/** @typedef {import("../data/load.js").Result} Result */
/** @typedef {import("../data/opened.js").Answer} Answer */
/** @typedef {import("../data/opened.js").Cell} Cell */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./view.js").View} View */

/**
 * One question, as one model answered it in one round. The columns have the names of data.json, so that a filter and a
 * measure read them by the column that they name.
 *
 * `result` and `removed_reasons` are those of the first answer. `fault_group` is the worst one among the counted
 * answers. null: nobody can say it.
 * @typedef {object} QuestionLine
 * @property {string} round
 * @property {string} model_id
 * @property {string} shop_id
 * @property {number} question_index
 * @property {string} question_id
 * @property {string} question_kind
 * @property {number} index the first answer, by its index
 * @property {number[]} answers all of them, by their index: each try of each series
 * @property {Result} result
 * @property {FaultGroup} fault_group
 * @property {string[]} removed_reasons
 * @property {number} counted how many answers count for the faults
 * @property {number} with_fault how many of them have a fault
 * @property {boolean} is_graded did the source grade its cell?
 * @property {boolean} is_first_by_person did a person grade the first answer?
 * @property {boolean} is_any_by_person did a person grade a counted answer?
 */

/**
 * The lines of a view, and what they were made with.
 * @typedef {object} Asked
 * @property {QuestionLine[]} lines before any filter on the answers
 * @property {string | null} source whose grades are read
 * @property {number | null} series how many series of each cell count for the faults. null: no grade
 * @property {string | null} round the one round that is shown, or null
 * @property {string | null} last_round the last one shown that this source graded, when the measure needs a grade. Not a
 *   repeat, unless there are only repeats
 * @property {string[]} graded_by_others the rounds shown that only another source graded: they have no figure
 */

const PERSONS = "persons";

/**
 * Makes the question lines of a view. It is the only function that does.
 * @param {Opened} opened
 * @param {View} view
 * @returns {Asked}
 */
export function makeLines(opened, view) {
  const { data } = opened;
  checkView(data, view);
  const { along, split_by, filters, all_questions = false } = view;
  const kept = keepCells(opened, filters);
  const source = findSource(opened, filters, view.round);
  const isGraded = (/** @type {Cell} */ { sources }) => source !== null && sources.has(source);
  const isCounted = findMeasure(data, view.measure).needs_grade ? isGraded : () => true;
  const findLastCounted = (/** @type {Cell[]} */ cells) => {
    const own = leaveRepeated(opened, cells);
    return findLastRound(opened, own.filter(isCounted)) ?? findLastRound(opened, own);
  };

  const round = view.round ?? (along === ROUND ? null : findLastCounted(kept));
  const shown = round === null ? kept : kept.filter(({ run }) => run.round === round);
  const series = view.series ?? findSeries(leaveRepeated(opened, shown.filter(isGraded)));
  // A cell without a grade gives no figure, so it takes no question away and keeps its own. Nor does a repeat.
  const isCommon = findCommonQuestions(opened, leaveRepeated(opened, kept.filter(isCounted)), split_by);
  const usesAll = all_questions || along !== ROUND;
  const worstFirst = listFaultGroups(data);
  const lines = shown.flatMap((cell) => {
    const known = findKnown(opened, isGraded(cell) ? source : null, series);
    return [...cell.asked]
      .filter(([question, [first]]) => usesAll || !isCounted(cell) || isCommon(cell, question, first))
      .map(([question, tries]) => {
        const [{ index }] = tries;
        known[index] ??= makeLine(worstFirst, cell, question, tries, isGraded(cell) ? source : null, series);
        return known[index];
      });
  });
  return {
    lines,
    source,
    series,
    round,
    last_round: findLastCounted(shown),
    graded_by_others: listOthers(shown, isCounted),
  };
}

/**
 * The same number of series for all the cells of a view: a model that was asked more often would else have more faults.
 * The tab Data says this rule: "tries" in results_page/words/dataset.py.
 * @param {Cell[]} graded
 */
function findSeries(graded) {
  return graded.length > 0 ? Math.min(...graded.map(({ runs }) => runs.length)) : null;
}

/**
 * @param {Cell[]} cells
 * @param {(cell: Cell) => boolean} isCounted
 */
function listOthers(cells, isCounted) {
  const ours = new Set(cells.filter(isCounted).map(({ run }) => run.round));
  const others = cells.filter(({ run, sources }) => sources.size > 0 && !ours.has(run.round));
  return [...new Set(others.map(({ run }) => run.round))];
}

/** @type {WeakMap<Opened, Map<string, QuestionLine[]>>} */
const linesOf = new WeakMap();

/**
 * The lines that are made already with these grades, by their first answer. The chart, the other set of questions and
 * the number beside each filter read the same ones, and to make them again is most of the time of a choice.
 * @param {Opened} opened
 * @param {string | null} source
 * @param {number | null} series
 */
function findKnown(opened, source, series) {
  const ofGrades = linesOf.get(opened) ?? new Map();
  linesOf.set(opened, ofGrades);
  const key = JSON.stringify([source, series]);
  const known = ofGrades.get(key) ?? [];
  ofGrades.set(key, known);
  return known;
}

/**
 * The line of one question of a cell, with all its tries.
 * @param {FaultGroup[]} worstFirst
 * @param {Cell} cell
 * @param {number} question
 * @param {Answer[]} tries
 * @param {string | null} source null: it did not grade this cell, so nobody can say anything of this question
 * @param {number | null} series
 * @returns {QuestionLine}
 */
function makeLine(worstFirst, { run, runs }, question, tries, source, series) {
  const [first] = tries;
  const counted = tries.filter((answer) => runs.slice(0, series ?? runs.length).includes(answer.run));
  const groups = counted.map((answer) => readGrade(answer, source).fault_group);
  const isByPerson = (/** @type {Answer} */ answer) => findGrade(answer, source)?.graded_by === PERSONS;
  return {
    round: run.round,
    model_id: run.model_id,
    shop_id: run.shop_id,
    question_index: question,
    question_id: first.question_id,
    question_kind: first.question_kind,
    index: first.index,
    answers: tries.map(({ index }) => index),
    result: readGrade(first, source).result,
    fault_group: findWorst(worstFirst, groups),
    removed_reasons: first.removed_reasons,
    counted: counted.length,
    with_fault: groups.filter((group) => group !== null && group !== "none").length,
    is_graded: source !== null,
    is_first_by_person: isByPerson(first),
    is_any_by_person: counted.some(isByPerson),
  };
}

/**
 * Can a measure count this question? A shop that the source did not grade gives none, when the measure needs a grade.
 * @param {import("../data/load.js").Measure} measure
 * @param {QuestionLine} line
 */
export function isCountable({ needs_grade }, { is_graded }) {
  return is_graded || !needs_grade;
}

/**
 * What this source says of an answer. undefined: it did not grade it.
 * @param {Answer} answer
 * @param {string | null} source
 */
export function findGrade({ grades }, source) {
  return grades.find((grade) => grade.source === source);
}

/**
 * The exact faults of a question for this source, in the tries that count.
 * @param {Pick<Opened, "answers">} opened
 * @param {QuestionLine} line
 * @param {string | null} source
 */
export function listHarms({ answers }, line, source) {
  return line.answers.slice(0, line.counted).flatMap((index) => findGrade(answers[index], source)?.harm ?? []);
}

/**
 * The tries that count and whose faults nobody named: each one can hide a fault, also when another try has one.
 * @param {Pick<Opened, "answers">} opened
 * @param {QuestionLine} line
 * @param {string | null} source
 */
export function listUnread({ answers }, line, source) {
  const counted = line.answers.slice(0, line.counted).map((index) => answers[index]);
  return counted.filter((answer) => readGrade(answer, source).fault_group === null);
}

/**
 * The result and the faults of an answer for this source. One that never came needs no grade: it is not right, and has
 * no fault. Without a source, nobody can say anything.
 * @param {Answer} answer
 * @param {string | null} source
 * @returns {{ result: Result, fault_group: FaultGroup }}
 */
export function readGrade(answer, source) {
  const grade = findGrade(answer, source);
  if (grade) return grade;
  return source !== null && answer.error
    ? { result: "failed", fault_group: "none" }
    : { result: null, fault_group: null };
}

/**
 * The worst known group. Without one, a single answer that nobody graded is enough for null. There is one group at
 * least: a round has only finished runs, and those of a cell ask the same questions (`SAME_TEST` of
 * results_page/rounds.py).
 * @param {FaultGroup[]} worstFirst
 * @param {FaultGroup[]} groups
 * @returns {FaultGroup}
 */
function findWorst(worstFirst, groups) {
  const worst = worstFirst.find((group) => groups.includes(group));
  return worst ?? (groups.includes(null) ? null : "none");
}

/**
 * The groups of faults, the worst first: the order of their filter.
 * @param {Data} data
 */
export function listFaultGroups(data) {
  return /** @type {FaultGroup[]} */ (listOf(data, "fault_group"));
}

/**
 * The values of the filter on this column of the answers, in their order.
 * @param {Data} data
 * @param {string} column
 */
export function listOf(data, column) {
  const filter = data.filters.find((one) => one.column === column);
  if (!filter) throw new Error(`No filter reads the column "${column}"`);
  return filter.values.map(({ key }) => key);
}

/**
 * The lines that the filters on the answers keep: those that a list shows. With "question", the filters on the
 * questions.
 * @template {Pick<QuestionLine, "fault_group" | "result" | "removed_reasons">} T
 * @param {Data} data
 * @param {T[]} lines
 * @param {View["filters"]} filters
 * @param {"answer" | "question"} [reads]
 * @returns {T[]}
 */
export function pickLines(data, lines, filters, reads = "answer") {
  const chosen = listChosen(data, filters, reads);
  return lines.filter((line) => chosen.every(({ key, column }) => isKept(filters[key], readLine(line, column))));
}

/**
 * What a line has in a column. A column that no line has is an error.
 * @param {object} line
 * @param {string} column of data.json
 * @returns {string | string[] | null}
 */
export function readLine(line, column) {
  if (!(column in line)) throw new Error(`A question line has no column "${column}"`);
  return /** @type {Record<string, any>} */ (line)[column];
}

/**
 * The lines by their value in a column.
 * @param {QuestionLine[]} lines
 * @param {string} column one that holds one value
 */
export function groupBy(lines, column) {
  /** @type {Map<string, QuestionLine[]>} */
  const groups = new Map();
  for (const line of lines) {
    const value = /** @type {string} */ (readLine(line, column));
    const group = groups.get(value);
    if (group) group.push(line);
    else groups.set(value, [line]);
  }
  return groups;
}
