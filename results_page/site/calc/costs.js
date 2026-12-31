/* What each model cost in each round, next to what it gave for this price: on the questions that all of them were asked,
 * and with the same number of series, so that only the price of an answer makes one dearer than another.
 */

import { keepCells, shareAll } from "./cells.js";
import { measureLines } from "./figure.js";
import { readSides } from "./sides.js";
import { findMeasure, MODEL } from "./view.js";

/** @typedef {import("../data/opened.js").Answer} Answer */
/** @typedef {import("../data/opened.js").Opened} Opened */
/** @typedef {import("./figure.js").Figure} Figure */
/** @typedef {import("./lines.js").QuestionLine} QuestionLine */
/** @typedef {import("./sides.js").Side} Side */
/** @typedef {import("./view.js").View} View */

/**
 * What the calls of some answers cost together, the second tries too. `cost_usd` in benchmarks/schema.toml says what the
 * tables know of it.
 * @typedef {object} Bill
 * @property {number | null} dollars null: a try has no cost, so the sum would be too low
 * @property {number} unknown how many tries have no cost
 * @property {number} partial how many failed tries have one: it can be that of their first call only
 * @property {boolean} again is one of them the second try of a question?
 */

/**
 * A side next to the cheapest one, by the cost of the same questions. `graded`: how many questions have a grade on both
 * sides. It is null, as the two others, when the grades of the two are from two sources.
 * @typedef {object} Weighed
 * @property {number | null} times how many times the cost. null: one of the two is not known, or the cheapest is free
 * @property {number | null} graded
 * @property {number | null} better how many of them are right on this side only
 * @property {number | null} worse how many of them are right on the cheapest side only
 */

/**
 * @typedef {object} CostRow
 * @property {Side} side
 * @property {string | null} source whose grades are read
 * @property {Bill} bill
 * @property {boolean} hasCost has one of its first tries a known cost?
 * @property {Figure} cost of 1,000 questions, on the `compared` ones. No value when it has no cost, or when there are none
 * @property {Figure} right
 * @property {Figure} wait
 * @property {number} failed how many questions have no first answer, the one that `right` reads
 * @property {Weighed | null} weighed null: it is the cheapest one, or no cost is known
 */

/**
 * @typedef {object} Costs
 * @property {number} questions how many questions all the sides were asked in the same words
 * @property {number} compared how many of them have a known cost in each side that has one
 * @property {number} series how many series count, on each side
 * @property {boolean} hasMoreSeries was a side asked more often?
 * @property {CostRow[]} rows in the order of the sides
 */

/** More rows than this are no longer read in one look, and many rounds have few questions in common. */
const MOST_ROWS = 6;
/** One round alone says nothing of an effort, so there are always two when the filters keep two. */
const FEWEST_ROUNDS = 2;

/**
 * The sides to put next to each other: each model of the filters in each of its rounds, model by model. When there are
 * too many, the newest rounds stay. `left_out` is the number of the others.
 * @param {Opened} opened
 * @param {View["filters"]} filters with the models
 * @returns {{ sides: Side[], left_out: number }}
 */
export function listCostSides(opened, filters) {
  const runs = keepCells(opened, filters).map(({ run }) => run);
  const models = filters[MODEL] ?? [];
  const rounds = opened.data.rounds
    .map(({ key: round }) =>
      models.filter((model) => runs.some((run) => run.round === round && run.model_id === model)),
    )
    .map((asked, index) => asked.map((model) => ({ model, round: opened.data.rounds[index].key })))
    .filter((asked) => asked.length > 0);
  const countFrom = (/** @type {number} */ start) => rounds.slice(start).flat().length;
  let first = Math.max(0, rounds.length - FEWEST_ROUNDS);
  while (first > 0 && countFrom(first - 1) <= MOST_ROWS) first -= 1;
  const shown = rounds.slice(first).flat();
  return { sides: models.flatMap((model) => shown.filter((side) => side.model === model)), left_out: first };
}

/**
 * @param {Opened} opened
 * @param {Side[]} sides
 * @param {View["filters"]} filters
 * @returns {Costs}
 */
export function compareCosts(opened, sides, filters) {
  const { answers } = opened;
  const { sources, lines } = readSides(opened, sides, filters);
  const common = shareAll(lines.map(listQuestions));
  const asked = lines.map((some) => some.filter(({ question_index }) => common.has(question_index)));
  const times = asked.flat().map((line) => listRuns(line, answers).length);
  const series = times.length > 0 ? Math.min(...times) : 0;
  const counted = asked.map((some) => some.map((line) => keepSeries(line, answers, series)));
  const { compared, hasCost, costs } = measureCosts(opened, counted);
  const cheapest = findCheapest(costs.map(({ value }) => value));
  return {
    questions: common.size,
    compared,
    series,
    hasMoreSeries: times.some((one) => one > series),
    rows: counted.map((some, index) => ({
      side: sides[index],
      source: sources[index],
      bill: addCosts(readTries(some, answers)),
      hasCost: hasCost[index],
      cost: costs[index],
      right: measure(opened, "right", some),
      wait: measure(opened, "wait", some),
      failed: some.filter((line) => answers[line.index].error).length,
      weighed:
        cheapest === null || cheapest === index
          ? null
          : {
              times: divide(costs[index].value, costs[cheapest].value),
              ...compareRight(some, counted[cheapest], new Set([sources[index], sources[cheapest], null]).size > 2),
            },
    })),
  };
}

/**
 * The cost of 1,000 questions of each side, on the same questions: those whose cost is known on every side that has one.
 * A dear question that failed on one side would else make this side the cheaper one.
 * @param {Opened} opened
 * @param {QuestionLine[][]} sides the same questions on each one
 * @returns {{ compared: number, hasCost: boolean[], costs: Figure[] }} as in `Costs` and `CostRow`
 */
export function measureCosts(opened, sides) {
  const hasCost = sides.map((lines) => measure(opened, "cost", lines).value !== null);
  const priced = sides.filter((_, index) => hasCost[index]);
  const compared = priced.length > 0 ? shareAll(priced.map((l) => listQuestions(keepPriced(l, opened.answers)))) : null;
  const costs = sides.map((lines, index) => {
    const ofSide = lines.filter(({ question_index }) => hasCost[index] && compared?.has(question_index));
    return measure(opened, "cost", ofSide);
  });
  return { compared: compared?.size ?? 0, hasCost, costs };
}

/** @param {QuestionLine[]} lines */
function listQuestions(lines) {
  return new Set(lines.map(({ question_index }) => question_index));
}

/**
 * The questions whose first try has a known cost in each series that counts. A failure can hold only a part of its cost.
 * @param {QuestionLine[]} lines
 * @param {Answer[]} answers
 */
function keepPriced(lines, answers) {
  return lines.filter((line) =>
    readTries([line], answers).every(({ attempt, error, cost_usd }) => attempt > 1 || (!error && cost_usd !== null)),
  );
}

/**
 * @param {Opened} opened
 * @param {string} key
 * @param {QuestionLine[]} lines
 */
function measure({ data, answers }, key, lines) {
  return measureLines(findMeasure(data, key), lines, answers);
}

/**
 * The runs that asked a question, in the order of their series.
 * @param {QuestionLine} line
 * @param {Answer[]} answers
 */
function listRuns(line, answers) {
  return [...new Set(line.answers.map((index) => answers[index].run))];
}

/**
 * A question with the answers of its first series only.
 * @param {QuestionLine} line
 * @param {Answer[]} answers
 * @param {number} series
 * @returns {QuestionLine}
 */
function keepSeries(line, answers, series) {
  const runs = listRuns(line, answers).slice(0, series);
  return { ...line, answers: line.answers.filter((index) => runs.includes(answers[index].run)) };
}

/**
 * @param {QuestionLine[]} lines
 * @param {Answer[]} answers
 */
function readTries(lines, answers) {
  return lines.flatMap((line) => line.answers.map((index) => answers[index]));
}

/**
 * @param {Answer[]} tries
 * @returns {Bill}
 */
function addCosts(tries) {
  const known = tries.flatMap(({ cost_usd }) => (cost_usd === null ? [] : [cost_usd]));
  const unknown = tries.length - known.length;
  return {
    dollars: unknown > 0 ? null : known.reduce((sum, one) => sum + one, 0),
    unknown,
    partial: tries.filter(({ cost_usd, error }) => cost_usd !== null && error).length,
    again: tries.some(({ attempt }) => attempt > 1),
  };
}

/**
 * The place of the lowest cost, the first of equal ones. null: no cost is known.
 * @param {(number | null)[]} costs
 */
function findCheapest(costs) {
  const known = costs.flatMap((cost) => (cost === null ? [] : [cost]));
  return known.length > 0 ? costs.indexOf(Math.min(...known)) : null;
}

/**
 * @param {number | null} cost
 * @param {number | null} cheapest
 */
function divide(cost, cheapest) {
  if (cost === null || cheapest === null) return null;
  if (cost === cheapest) return 1;
  return cheapest > 0 ? cost / cheapest : null;
}

/**
 * @param {QuestionLine[]} lines
 * @param {QuestionLine[]} cheapest
 * @param {boolean} areOfTwoSources
 * @returns {Omit<Weighed, "times">}
 */
function compareRight(lines, cheapest, areOfTwoSources) {
  if (areOfTwoSources) return { graded: null, better: null, worse: null };
  const others = new Map(cheapest.map(({ question_index, result }) => [question_index, result]));
  const pairs = lines
    .map(({ question_index, result }) => ({ result, other: others.get(question_index) ?? null }))
    .filter(({ result, other }) => result !== null && other !== null);
  const isRight = (/** @type {string | null} */ result) => result === "right";
  return {
    graded: pairs.length,
    better: pairs.filter(({ result, other }) => isRight(result) && !isRight(other)).length,
    worse: pairs.filter(({ result, other }) => !isRight(result) && isRight(other)).length,
  };
}
