/* The figure of one measure for some question lines, and how it is written. */

import { readLine } from "./lines.js";
import { makeShare } from "./share.js";

/** @typedef {import("../data/load.js").Limits} Limits */
/** @typedef {import("../data/load.js").Measure} Measure */
/** @typedef {import("../data/opened.js").Answer} Answer */
/** @typedef {import("./lines.js").QuestionLine} QuestionLine */

/**
 * The figure of some lines. `total` is the number of questions that it is a figure of, so without those that nobody can
 * say anything of (`left_out`: no grade, no cost or no wait).
 *
 * A share has `seen` of `total` questions, a range, and `persons`: for how many of them a person graded what it reads.
 * An amount has the number of `answers` that gave it.
 * @typedef {object} Figure
 * @property {number | null} value a share from 0 to 1, or an amount in the unit of the measure. null: there is none
 * @property {number} total
 * @property {number} left_out
 * @property {number | null} low
 * @property {number | null} high
 * @property {number | null} seen
 * @property {number | null} persons
 * @property {number | null} answers
 */

/** What an amount does not have. */
const NO_SHARE = { low: null, high: null, seen: null, persons: null };

/**
 * The figure of a measure for some lines: a share of the questions, or an amount.
 * @param {Measure} measure
 * @param {QuestionLine[]} lines
 * @param {Answer[]} answers all those of the data
 * @returns {Figure}
 */
export function measureLines(measure, lines, answers) {
  return isShare(measure) ? countLines(measure, lines) : measureAmount(measure, lines, answers);
}

/**
 * Is it a share of the questions? Else it is an amount: a cost or a wait.
 * @param {Measure} measure
 */
export function isShare({ calculation }) {
  return calculation === "share_of_first" || calculation === "share_of_worst";
}

/**
 * @param {Measure} measure
 * @param {QuestionLine[]} lines
 * @returns {Figure}
 */
function countLines(measure, lines) {
  const known = lines.filter((line) => readLine(line, measure.column) !== null);
  const seen = known.filter((line) => isSeen(measure, line)).length;
  const byPerson = measure.calculation === "share_of_worst" ? "is_any_by_person" : "is_first_by_person";
  const persons = measure.needs_grade ? known.filter((line) => line[byPerson]).length : 0;
  const left_out = lines.length - known.length;
  return { ...makeShare(seen, known.length), seen, total: known.length, left_out, persons, answers: null };
}

/**
 * Is this question one that the share counts?
 * @param {Measure} measure
 * @param {QuestionLine} line
 */
function isSeen({ column, values }, line) {
  const value = readLine(line, column);
  return Array.isArray(value) ? value.some((one) => values.includes(one)) : value !== null && values.includes(value);
}

/**
 * The amount over the first tries of each series. One that has no amount is left out, never counted as 0.
 * @param {Measure} measure
 * @param {QuestionLine[]} lines
 * @param {Answer[]} answers
 * @returns {Figure}
 */
function measureAmount(measure, lines, answers) {
  const ofLines = lines.map((line) => readAmounts(measure, line, answers));
  const amounts = ofLines.flat();
  const total = ofLines.filter((some) => some.length > 0).length;
  const value = amounts.length > 0 ? calculate(measure, amounts) : null;
  return { ...NO_SHARE, value, total, left_out: lines.length - total, answers: amounts.length };
}

/**
 * The amounts of one question: those of the first try of each series that has one.
 * @param {Measure} measure
 * @param {QuestionLine} line
 * @param {Answer[]} answers
 * @returns {number[]}
 */
function readAmounts({ calculation, column }, line, answers) {
  const isPaid = calculation === "mean_of_1000"; // an answer that never came has no whole cost, but it has a wait
  return line.answers
    .map((index) => answers[index])
    .filter(({ attempt, error }) => attempt === 1 && !(isPaid && error))
    .map((answer) => /** @type {Record<string, any>} */ (answer)[column])
    .filter((amount) => amount !== null);
}

/**
 * @param {Measure} measure
 * @param {number[]} amounts at least one
 */
function calculate({ calculation }, amounts) {
  if (calculation === "mean_of_1000") return (1000 * amounts.reduce((sum, amount) => sum + amount, 0)) / amounts.length;
  const sorted = [...amounts].sort((one, other) => one - other);
  if (calculation === "middle") return findQuantile(sorted, 0.5);
  if (calculation === "slowest_tenth") return findQuantile(sorted, 0.9);
  throw new Error(`There is no calculation "${calculation}"`);
}

/**
 * The value under which this part of the numbers is, on a straight line between the two nearest ones.
 * @param {number[]} sorted
 * @param {number} part
 */
function findQuantile(sorted, part) {
  const position = (sorted.length - 1) * part;
  const [low, high] = [sorted[Math.floor(position)], sorted[Math.ceil(position)]];
  return low + (high - low) * (position - Math.floor(position));
}

/**
 * The words of a figure: "86%", "3 of 6" when there are too few questions for a percentage, "$1.42" or "3.4 s". null:
 * there is nothing to write.
 * The tab Data says this rule: "few" in results_page/words/dataset.py.
 * @param {Measure} measure
 * @param {Limits} limits
 * @param {Pick<Figure, "value" | "seen" | "total">} figure
 */
export function writeFigure(measure, { few }, { value, seen, total }) {
  if (value === null) return null;
  if (seen === null) return fillForm(measure, value.toFixed(measure.decimals));
  return total < few ? writeCount({ seen, total }) : writeShare(measure, value);
}

/**
 * "3 of 6".
 * @param {{ seen: number | null, total: number }} figure of a share
 */
export function writeCount({ seen, total }) {
  return `${seen} of ${total}`;
}

/**
 * The two ends of the range of a share: "58%" and "92%". null: an amount has none.
 * @param {Measure} measure
 * @param {Pick<Figure, "low" | "high">} figure
 */
export function writeRange(measure, { low, high }) {
  if (low === null || high === null) return null;
  return { low: writeShare(measure, low), high: writeShare(measure, high) };
}

/**
 * A share, or a limit of its range. "0%" and "100%" are only for none and all of the questions. Next to them: "<0.1%",
 * or ">99%".
 * @param {Measure} measure
 * @param {number} share
 */
function writeShare(measure, share) {
  const written = writePercent(measure, share);
  const step = 10 ** -measure.decimals;
  if (share > 0 && Number(written) === 0) return `<${fillForm(measure, String(step))}`;
  if (share < 1 && Number(written) === 100) return `>${fillForm(measure, (100 - step).toFixed(measure.decimals))}`;
  return fillForm(measure, written);
}

/**
 * None and all of the questions have no decimal, because they are exact: "0", and not "0.0".
 * @param {Measure} measure
 * @param {number} share
 */
function writePercent({ decimals }, share) {
  return (100 * share).toFixed(share === 0 || share === 1 ? 0 : decimals);
}

/**
 * @param {Measure} measure
 * @param {string} value
 */
export function fillForm({ form }, value) {
  return form.replace("{value}", () => value);
}
