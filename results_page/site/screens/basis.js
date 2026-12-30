/* What the figures of a view stand on, in two sentences: the set of questions, with a link to the other set, and who
 * graded. Explore and Answers both write them under their title.
 */

import { makeLines } from "../calc/lines.js";
import { makeChart } from "../calc/points.js";
import { findFilter, findLabel, findMeasure, MODEL, ROUND } from "../calc/view.js";
import { el } from "../parts/dom.js";
import { describeQuestions, nameOtherSet } from "../parts/question-set.js";
import { describeGraders } from "../parts/who-graded.js";
import { write } from "../state/address.js";
import { change } from "../state/change.js";
import { listShown } from "../state/lines.js";
import { dropAnswerFilters, makeView } from "../state/view.js";

/** @typedef {import("../calc/view.js").View} View */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/state.js").State} State */

/**
 * The questions of one line: those of its last round, when the line has one point for each. `all` adds those of its
 * other points, so two sets of questions with the same `all` are the same set.
 * @typedef {{ name: string, total: number, persons: number, all: number, round?: string }} Counted
 */

/**
 * The two sentences, to put in one paragraph. Nothing when the choices give no line.
 * @param {Opened} opened
 * @param {State} state one that has its choice
 * @returns {(string | Node)[]}
 */
export function drawBasis(opened, state) {
  const { questions, other, graders } = describeBasis(opened, state);
  if (questions === null) return [];
  const { data } = opened;
  const href = write(data, change(data, state, { all_questions: !state.all_questions }));
  const link = other === null ? ["."] : [" (", el("a", { id: "other-questions", href }, other), ")."];
  return [questions, ...link, graders === null ? "" : ` ${graders}`];
}

/**
 * The words of the two sentences, and those of the link. null: there is nothing to say, or no other set.
 * @param {Opened} opened
 * @param {State} state
 */
export function describeBasis(opened, state) {
  const { data } = opened;
  const { words } = data;
  const made = makeView(data, state);
  const view = { ...made, filters: dropAnswerFilters(data, made.filters) };
  const count = state.tab === "answers" ? countList : countPoints;
  const { source, lines } = count(opened, view);
  if (lines.length === 0) return { questions: null, other: null, graders: null };

  const { lines: others } = count(opened, { ...view, all_questions: !view.all_questions });
  const isSame = lines.every(({ all }, index) => others[index]?.all === all);
  const models = findFilter(data, MODEL).values.map(({ key }) => key);
  const isOneRound = listShown(data, { models: view.filters[MODEL], filters: view.filters }, ROUND).length === 1;
  const set = {
    isAll: state.all_questions || view.along !== ROUND || isOneRound,
    rounds: (view.filters[ROUND] ?? []).map((round) => findLabel(data, ROUND, round)),
  };
  const isGraded = state.tab === "answers" || findMeasure(data, view.measure).needs_grade; // a list shows each grade
  const giver = isGraded ? opened.sources.get(source ?? "") : undefined;
  return {
    questions: describeQuestions(words, lines, set),
    other: isSame ? null : nameOtherSet(words, others, !state.all_questions),
    graders: giver ? describeGraders(words, giver, addLines(lines), models) : null,
  };
}

/**
 * The questions of the list of Answers. It is one line.
 * @param {Opened} opened
 * @param {View} view
 * @returns {{ source: string | null, lines: Counted[] }}
 */
function countList(opened, view) {
  const { lines, source } = makeLines(opened, view);
  const total = lines.length;
  const persons = lines.filter((line) => line.is_first_by_person).length;
  return { source, lines: total === 0 ? [] : [{ name: MODEL, total, persons, all: total }] };
}

/**
 * The questions of each line of the chart.
 * @param {Opened} opened
 * @param {View} view
 * @returns {{ source: string | null, lines: Counted[] }}
 */
function countPoints(opened, view) {
  const { data } = opened;
  const { lines, source } = makeChart(opened, view);
  const counted = lines.flatMap(({ key, points }) => {
    const known = points.filter(({ total }) => total > 0);
    if (known.length === 0) return [];
    const isOverRounds = view.along === ROUND;
    const some = isOverRounds ? known.slice(-1) : known; // along the shops or the kinds, each point has its own questions
    const round = isOverRounds && points.length > 1 ? { round: findLabel(data, ROUND, some[0].at) } : {};
    const add = (/** @type {typeof points} */ ones, /** @type {"total" | "persons"} */ field) =>
      ones.reduce((sum, one) => sum + (one[field] ?? 0), 0);
    const name = findLabel(data, view.split_by, key);
    return [{ name, total: add(some, "total"), persons: add(some, "persons"), all: add(known, "total"), ...round }];
  });
  return { source, lines: counted };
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
