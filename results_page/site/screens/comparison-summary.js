/* What a comparison says above its list: how many questions moved, what the exact test says of it, and what is not the
 * same between the two sides. For two models, a small table of their figures comes first.
 */

import { measureCosts } from "../calc/costs.js";
import { measureLines, writeFigure } from "../calc/figure.js";
import { findFilter, findLabel, findMeasure, MODEL, SOURCE } from "../calc/view.js";
import { breakAfterSlashes, el } from "../parts/dom.js";
import { drawMark, LOOKS } from "../parts/marks.js";
import { nameQuestions } from "../parts/question-set.js";
import { describeGrader } from "../parts/who-graded.js";
import { joinWords, say } from "../parts/words.js";
import { giveMarks } from "../state/lines.js";
import { nameNewFaults } from "./comparison-words.js";
import { describeDifference, drawConditions } from "./conditions.js";
import { drawPhrase } from "./list-notes.js";

/** @typedef {import("../calc/compare.js").Comparison} Comparison */
/** @typedef {import("../calc/conditions.js").ReadSide} ReadSide */
/** @typedef {import("../calc/lines.js").QuestionLine} QuestionLine */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("../state/state.js").State} State */
/** @typedef {import("./comparison.js").Sides} Sides */

/** The rows of the table of two models. */
const MEASURES = ["right", "cost", "wait"];

/** The filters that keep some runs of the first side, and say nothing of the other one. */
const OF_FIRST = ["effort", "program", "options", "provider"];

/**
 * @param {Opened} opened
 * @param {State} state
 * @param {Comparison} found
 * @param {Sides} sides
 * @returns {Node[]}
 */
export function drawSummary(opened, state, found, sides) {
  const { words } = opened.data;
  const { first, against } = sides;
  const quiet = (/** @type {string[]} */ sentences) =>
    sentences.length > 0 ? [el("p", { class: "basis" }, sentences.join(" "))] : [];
  /** @type {[ReadSide, ReadSide]} */
  const compared = [
    { ...against, shops: found.shops },
    { ...first, shops: found.shops },
  ];
  const isTwoModels = first.model !== against.model && found.both.length > 0;
  return [
    ...(isTwoModels ? drawModels(opened, state, found, sides) : []),
    ...(found.counts === null
      ? [el("p", { class: "not-counted" }, explainNotCounted(opened, state, found, sides))]
      : [drawCounts(words, found, sides), ...drawTest(words, found), ...defineGroups(words, found)]),
    ...quiet([...nameGraders(opened, sides), ...describeFirstOnly(opened, state, sides)]),
    ...quiet([describeDifference(opened, compared)]),
    drawConditions(opened, compared),
  ];
}

/**
 * "19 worse, 11 better, 7 moved and still not right, 60 the same, of 97 questions.", then the new faults in red. The side
 * that is worse or better is named first: the newer one for a model in two rounds, and for two models the one that
 * the table places last, since neither is what the other became.
 * @param {Opened["data"]["words"]} words
 * @param {Comparison} found one that is counted
 * @param {Sides} sides
 */
function drawCounts(words, { counts, new_faults }, sides) {
  const { worse, better, moved, same } = /** @type {NonNullable<Comparison["counts"]>} */ (counts);
  const total = worse + better + moved + same;
  if (total === 0) return el("p", { class: "seen" }, say(words, "comparison.none_compared"));
  const phrase = (/** @type {string} */ name, /** @type {number} */ number) =>
    drawPhrase(say(words, `comparison.${name}`, { number, questions: nameQuestions(words, total) }));
  const isStill = worse === 0 && better === 0;
  const after = sides.first.place === "after" ? sides.first : sides.against;
  const isOneModel = sides.first.model === sides.against.model;
  const named = say(words, isOneModel ? "comparison.for_newer" : "comparison.for_side", { side: after.name });
  return el(
    "p",
    { class: "seen" },
    ...(isStill ? [] : [`${named} `]),
    ...(isStill
      ? [`${say(words, "comparison.none_moved")} `]
      : [...phrase("count_worse", worse), ...phrase("count_better", better)]),
    ...phrase("count_moved", moved),
    ...phrase("count_same", same),
    ...(new_faults
      ? [el("span", { class: "new-fault" }, ...drawPhrase(`${nameNewFaults(words, new_faults, sides)}.`))]
      : []),
  );
}

/**
 * The answer of the test in words, then its numbers. Nothing when no question became right or stopped being so: there
 * is then nothing to test.
 * @param {Opened["data"]["words"]} words
 * @param {Comparison} found one that is counted
 */
function drawTest(words, { sign_test, counts }) {
  if (sign_test === null || counts === null || counts.better + counts.worse === 0) return [];
  const { better, worse } = counts;
  const p = sign_test.p < 0.001 ? "<\u00a00.001" : `=\u00a0${sign_test.p.toFixed(3)}`;
  return [
    el("p", { class: "test" }, say(words, `comparison.test_${sign_test.result.replaceAll(" ", "_")}`)),
    el("p", { class: "basis" }, say(words, "comparison.test", { better, worse, p })),
  ];
}

/**
 * What the words of the counts mean, when one of them has a question.
 * @param {Opened["data"]["words"]} words
 * @param {Comparison} found one that is counted
 */
function defineGroups(words, { counts }) {
  if (counts === null || counts.better + counts.worse + counts.moved === 0) return [];
  return [el("p", { class: "basis" }, say(words, "comparison.groups"))];
}

/**
 * Why nothing is counted, and what to choose.
 * @param {Opened} opened
 * @param {State} state
 * @param {Comparison} found
 * @param {Sides} sides
 */
function explainNotCounted({ data }, { filters }, { not_counted }, { first, against }) {
  const ungraded = [against, first].filter(({ source }) => source === null).map(({ name }) => name);
  const word = not_counted === "no_grade" && ungraded.length > 1 ? "no_grades" : not_counted;
  const chosen = filters[SOURCE]?.map((source) => findLabel(data, SOURCE, source)) ?? [];
  return say(data.words, `comparison.${word}`, { sides: joinWords(ungraded), filter: joinWords(chosen) });
}

/**
 * Who graded: one sentence when it is the same for both sides, else one for each.
 * @param {Opened} opened
 * @param {Sides} sides
 */
function nameGraders({ data, sources }, { first, against }) {
  const { words } = data;
  const models = findFilter(data, MODEL).values.map(({ key }) => key);
  const describe = (/** @type {string | null} */ key) => {
    const source = sources.get(key ?? "");
    return source ? describeGrader(words, source, models) : null;
  };
  const [one, other] = [describe(against.source), describe(first.source)];
  if (one === other) return one === null ? [] : [one];
  return [against, first].flatMap(({ name, source }) => {
    const grader = describe(source);
    return grader === null ? [] : [say(words, "comparison.graded", { side: name, grader })];
  });
}

/**
 * @param {Opened} opened
 * @param {State} state
 * @param {Sides} sides
 */
function describeFirstOnly({ data }, { filters }, { first, against }) {
  const chosen = OF_FIRST.filter((key) => filters[key]?.length > 0).map((key) =>
    findFilter(data, key).label.toLowerCase(),
  );
  if (chosen.length === 0) return [];
  const names = { filters: joinWords(chosen), first: first.name, against: against.name };
  return [say(data.words, "comparison.only_first", names)];
}

/**
 * The figures of two models on the questions that both were asked in the same words. Without grades to count together,
 * the row of the right answers is not there. The costs leave out the same questions on both sides, and a sentence under
 * the table says it.
 * @param {Opened} opened
 * @param {State} state
 * @param {Comparison} found
 * @param {Sides} sides
 */
function drawModels(opened, state, { both, counts }, { first, against }) {
  const { data, answers } = opened;
  const { words } = data;
  const columns = [against, first];
  const marks = giveMarks(
    state.marks,
    columns.map(({ model }) => model),
    LOOKS.length,
  );
  const heads = columns.map(({ model, name }) => {
    return el("th", { scope: "col" }, drawMark(marks[model]), " ", ...breakAfterSlashes(name));
  });
  const lines = columns.map(({ place }) => both.map((row) => /** @type {QuestionLine} */ (row[place])));
  const measures = MEASURES.filter((key) => counts !== null || !findMeasure(data, key).needs_grade);
  const costs = measureCosts(opened, lines);
  const isLeftOut = costs.hasCost.every(Boolean) && costs.compared < both.length;
  const rows = measures.map((key) => {
    const measure = findMeasure(data, key);
    const cells =
      key === "cost"
        ? writeCosts(data, measure, costs, both.length)
        : lines.map((some) => writeCell(data, measureLines(measure, some, answers), measure));
    return el("tr", {}, el("th", { scope: "row" }, measure.label), ...cells.map((cell) => el("td", {}, cell)));
  });
  const caption = say(words, "comparison.models_on", { questions: nameQuestions(words, both.length) });
  const table = el(
    "table",
    { class: "two-models" },
    el("caption", {}, caption),
    el("thead", {}, el("tr", {}, el("td"), ...heads)),
    el("tbody", {}, ...rows),
  );
  return [table, ...(isLeftOut ? [el("p", { class: "basis" }, say(words, "comparison.on_same_costs"))] : [])];
}

/**
 * "$2.40, on 19 of the 20" when a cost is missing on one side, or the amount alone.
 * @param {Opened["data"]} data
 * @param {import("../data/load.js").Measure} measure
 * @param {ReturnType<typeof measureCosts>} known
 * @param {number} questions
 */
function writeCosts(data, measure, { compared, hasCost, costs }, questions) {
  const { words } = data;
  return costs.map((figure, index) => {
    if (hasCost[index] && compared === 0) return say(words, "comparison.no_common_cost");
    const written = writeCell(data, figure, measure);
    if (!hasCost[index] || compared === questions) return written;
    return `${written}, ${say(words, "costs.of_questions", { total: compared, questions })}`;
  });
}

/**
 * "83 of 97, 86%" for a share, or the amount alone.
 * @param {Opened["data"]} data
 * @param {import("../calc/figure.js").Figure} figure
 * @param {import("../data/load.js").Measure} measure
 */
function writeCell({ words, limits }, figure, measure) {
  const written = writeFigure(measure, limits, figure);
  if (written === null) return say(words, "comparison.no_figure");
  const { seen, total } = figure;
  if (seen === null || total < limits.few) return written; // with few questions, it is "3 of 6" already
  return say(words, "comparison.share", { seen, total, share: written });
}
