/* What the figures of a view stand on: the set of questions, with a link to the other set, and who graded. Explore and
 * Answers both write it under their title.
 */

import { countList, countPoints } from "../calc/basis.js";
import { findFilter, findLabel, findMeasure, MODEL, SOURCE } from "../calc/view.js";
import { el } from "../parts/dom.js";
import { describeQuestions, describeRest, nameOtherSet } from "../parts/question-set.js";
import { describeGraders } from "../parts/who-graded.js";
import { say } from "../parts/words.js";
import { write } from "../state/address.js";
import { change } from "../state/change.js";
import { dropAnswerFilters, makeView } from "../state/view.js";

/** @typedef {import("../calc/basis.js").Basis} Basis */
/** @typedef {import("../calc/basis.js").Counted} Counted */
/** @typedef {import("../calc/points.js").Chart} Chart */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/state.js").State} State */

/**
 * What the sentences say. `other`: the words of the link to the other set. null: there is nothing to say, or no other set
 * with a figure. `isNoneCompared`: only the other set has figures, so the link is the way to have some.
 * @typedef {object} Described
 * @property {string | null} questions
 * @property {string | null} other
 * @property {string | null} rest
 * @property {string | null} graders
 * @property {boolean} isNoneCompared
 */

/**
 * The sentences, to put in one paragraph. Nothing when the choices give no line in either set of questions.
 * @param {Opened["data"]} data
 * @param {State} state
 * @param {Described} described
 * @returns {(string | Node)[]}
 */
export function drawBasis(data, state, { questions, other, rest, graders }) {
  const said = [rest, graders].flatMap((sentence) => (sentence === null ? [] : [sentence])).join(" ");
  if (questions === null) return said === "" ? [] : [said];
  const href = write(data, takeOtherSet(data, state));
  const link = other === null ? [". "] : [" (", el("a", { id: "other-questions", href }, other), "). "];
  return [questions, ...link, said];
}

/**
 * The state that the link to the other set gives.
 * @param {Opened["data"]} data
 * @param {State} state
 */
export function takeOtherSet(data, state) {
  return change(data, state, { all_questions: !state.all_questions });
}

/**
 * What a screen reader hears of the questions, after the link.
 * @param {Opened} opened
 * @param {State} state one that has its choice
 */
export function sayQuestions(opened, state) {
  const { questions, rest } = describeBasis(opened, state);
  if (questions === null) return "";
  return rest === null ? `${questions}.` : `${questions}. ${rest}`;
}

/**
 * The words of the sentences, and those of the link.
 * @param {Opened} opened
 * @param {State} state one that has its choice
 * @param {Chart} [chart] the one of this state, in Explore
 * @returns {Described}
 */
export function describeBasis(opened, state, chart) {
  const { data } = opened;
  const { words } = data;
  const made = makeView(data, state);
  const view = { ...made, filters: dropAnswerFilters(data, made.filters) };
  const isList = state.tab === "answers";
  const basis = isList ? countList(opened, view) : countPoints(opened, view, chart);
  const other = (isList ? countList : countPoints)(opened, { ...view, all_questions: !view.all_questions });
  const isSame = isSameSet(basis.lines, other.lines);
  const isAll = view.all_questions || (isList && isSame);
  const lines = isList && isAll ? basis.lines.map((line) => ({ ...line, total: line.asked })) : basis.lines;
  const isGraded = isList || findMeasure(data, view.measure).needs_grade; // a list shows each grade
  const graders = isGraded ? nameGraders(opened, { ...basis, lines }) : null;

  const isNoneCompared = !basis.hasCountable && other.hasCountable; // the other set can still have too many lines
  const hasOther = isNoneCompared || (!isSame && other.hasCountable && other.lines.length > 0);
  const link = hasOther ? nameOtherSet(words, other.lines, { isAll: !view.all_questions, present: lines }) : null;
  if (hasOther && (lines.length === 0 || isNoneCompared)) {
    const why = say(words, `basis.${findReason(basis, isList, isAll)}`);
    return { questions: why, other: link, rest: null, graders: isNoneCompared ? null : graders, isNoneCompared };
  }
  if (lines.length === 0) return { questions: null, other: null, rest: null, graders, isNoneCompared };
  const kind = isList ? (isAll ? "all" : "compared_list") : findKind(lines, isAll, isSame);
  return {
    questions: describeQuestions(words, lines, kind),
    other: link,
    rest: isList ? null : describeRest(words, lines, { isGraded }), // a list says itself what it does not count
    graders,
    isNoneCompared,
  };
}

/**
 * Do the two sets have the same questions? A line can have a figure in one of them only.
 * @param {Counted[]} lines
 * @param {Counted[]} others
 */
function isSameSet(lines, others) {
  const isKept = lines.every(({ name, all }) => others.some((other) => other.name === name && other.all === all));
  return isKept && others.length === lines.length;
}

/**
 * The words for a set without a figure, when the other set has some.
 * @param {Basis} basis
 * @param {boolean} isList
 * @param {boolean} isAll the chart then has too many lines, and says it itself
 */
function findReason({ hasCountable }, isList, isAll) {
  if (isAll) return "all_any";
  if (hasCountable) return "none_with_figure";
  return isList ? "none_compared_list" : "none_compared";
}

/**
 * Which questions the lines of a chart have. A line can have one round alone that gives some: there is then nothing to
 * compare them with.
 * @param {Counted[]} lines
 * @param {boolean} isAll
 * @param {boolean} isSame are they all the questions, and those that can be compared too?
 * @returns {import("../parts/question-set.js").Kind}
 */
function findKind(lines, isAll, isSame) {
  const [{ round }] = lines;
  if (lines.every((line) => line.round === undefined))
    return lines.some(({ total, asked }) => total < asked) ? "some" : "all";
  if (lines.every((line) => line.isAlone && line.round === round)) return "one_round";
  const hasAlone = lines.some((line) => line.isAlone !== false);
  if (isSame) return hasAlone ? "each_round" : "compared";
  if (isAll) return "each_round";
  return hasAlone ? "some" : "compared";
}

/**
 * Who graded the answers, or that the source of the grades has none of them. null: nobody graded any.
 * @param {Opened} opened
 * @param {Basis} basis
 */
function nameGraders({ data, sources }, { source, lines, isUngraded }) {
  const giver = sources.get(source ?? "");
  if (!giver || (lines.length === 0 && !isUngraded)) return null;
  if (isUngraded) return say(data.words, "basis.graded_none", { source: findLabel(data, SOURCE, giver.key) });
  const models = findFilter(data, MODEL).values.map(({ key }) => key);
  return describeGraders(data.words, giver, addLines(lines), models);
}

/**
 * What a person read of all the lines together.
 * @param {Counted[]} lines
 * @returns {import("../parts/who-graded.js").Read}
 */
function addLines(lines) {
  const [{ round }] = lines;
  return {
    persons: lines.reduce((sum, line) => sum + line.persons, 0),
    total: lines.reduce((sum, line) => sum + line.total, 0),
    isOneEach: lines.length === 1,
    round: lines.every((line) => line.round === round) ? round : null,
  };
}
