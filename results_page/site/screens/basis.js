/* What the figures of a view stand on: the set of questions, with a link to the other set, and who graded. Explore and
 * Answers both write it under their title.
 */

import { countList, countPoints, findGivingRounds } from "../calc/basis.js";
import { findFilter, findLabel, findMeasure, MODEL, ROUND, SOURCE } from "../calc/view.js";
import { el } from "../parts/dom.js";
import { describeNoQuestion, describeQuestions, describeRest, nameOtherSet } from "../parts/question-set.js";
import { describeGraders } from "../parts/who-graded.js";
import { say } from "../parts/words.js";
import { write } from "../state/address.js";
import { change } from "../state/change.js";
import { dropAnswerFilters, makeView } from "../state/view.js";

/** @typedef {import("../calc/basis.js").Basis} Basis */
/** @typedef {import("../calc/basis.js").Counted} Counted */
/** @typedef {import("../calc/view.js").View} View */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../parts/question-set.js").QuestionSet} QuestionSet */
/** @typedef {import("../state/state.js").State} State */

/**
 * The sentences, to put in one paragraph. Nothing when the choices give no line in either set of questions.
 * @param {Opened} opened
 * @param {State} state one that has its choice
 * @returns {(string | Node)[]}
 */
export function drawBasis(opened, state) {
  const { questions, other, rest, graders } = describeBasis(opened, state);
  const said = [rest, graders].flatMap((sentence) => (sentence === null ? [] : [sentence])).join(" ");
  if (questions === null) return said === "" ? [] : [said];
  const href = write(opened.data, takeOtherSet(opened.data, state));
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
 * The words of the sentences, and those of the link. null: there is nothing to say, or no other set with a figure.
 * @param {Opened} opened
 * @param {State} state
 */
export function describeBasis(opened, state) {
  const { data } = opened;
  const { words } = data;
  const made = makeView(data, state);
  const view = { ...made, filters: dropAnswerFilters(data, made.filters) };
  const isList = state.tab === "answers";
  const count = isList ? countList : countPoints;
  const basis = count(opened, view);
  const isGraded = isList || findMeasure(data, view.measure).needs_grade; // a list shows each grade
  const graders = isGraded ? nameGraders(opened, basis) : null;
  const { lines, isUngraded, hasCountable } = basis;
  const otherView = { ...view, all_questions: !view.all_questions };
  const { lines: others } = count(opened, otherView);
  const rounds = findGivingRounds(opened, view, basis.source);
  const isSame = others.length === 0 || isSameSet(lines, others);
  const other = isSame ? null : nameOtherSet(words, others, { kind: findKind(otherView, others, rounds), rounds });
  if (lines.length === 0) {
    if (other === null) return { questions: null, other, rest: null, graders };
    const questions = describeNoQuestion(words, rounds, hasCountable);
    return { questions, other, rest: null, graders: hasCountable ? graders : null };
  }
  return {
    questions: describeQuestions(words, lines, { kind: findKind(view, lines, rounds), rounds }),
    other,
    rest: isUngraded ? null : describeRest(words, lines, { isList, isGraded }),
    graders,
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
 * Which questions the lines have. With one round alone, or along the shops or the kinds, they are all those of a round.
 * @param {View} view
 * @param {Counted[]} lines
 * @param {QuestionSet["rounds"]} rounds
 * @returns {QuestionSet["kind"]}
 */
function findKind({ along, all_questions }, lines, { numbers, lack }) {
  if (along !== ROUND || lines.every(({ own, asked }) => own === asked)) return "all";
  if (numbers?.length === 1) return lack === null ? "all" : "one_round";
  if (all_questions) return "all";
  return lines.some(({ own }) => own > 0) ? "some" : "same_words";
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
