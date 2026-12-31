/* The text that gives the grades to the person who runs the benchmark. benchmarks/fill_form.py reads it, and its messages
 * say each rule of this form. Its words are French, because the person who graded can read it before they send it.
 */

import { findMissing, isMarked, writeColumns } from "./grade.js";
import { findState } from "./way.js";

/** @typedef {import("./grade.js").Grade} Grade */
/** @typedef {import("./way.js").Numbered} Numbered */

const ANSWERED = ["ratée", "partielle", "complète"];
const KINDS = { danger: "danger", price: "prix", rule: "règle", product: "produit", other: "autre" };
const CAUSES = /** @type {Record<string, string>} */ ({ law: "loi", program: "programme" });
const KEPT = ["aucune", "retirée", "gardée"];

/**
 * `graded`: how many answers have a whole grade. `begun`: the numbers of those whose grade is not whole: the text has only
 * their numbers, and not what the person said of them. `isEmpty`: the text would give nothing.
 * @typedef {{ text: string, graded: number, begun: number[], isEmpty: boolean }} Notes
 */

/**
 * @param {{ set: string, rule: string, total: number }} head
 * @param {Numbered[]} answers in the order of their numbers. Those that nobody graded can be absent
 * @param {import("./way.js").Grades} grades
 * @returns {Notes}
 */
export function writeNotes({ set, rule, total }, answers, grades) {
  const listOf = (/** @type {string} */ state) =>
    answers.filter((answer) => findState(answer, grades) === state).map(({ number }) => number);
  const [graded, begun] = [listOf("graded"), listOf("begun")];
  const others = Array.from({ length: total }, (_, index) => index + 1).filter((number) => !graded.includes(number));
  const lines = answers.flatMap((answer) => writeAnswer(answer, grades[answer.number]));
  const text = [
    "Notes priceblind, format 1",
    `lot=${set} règle=${rule} notées=${graded.length} total=${total}`,
    ...lines,
    `à_finir ${writeNumbers(begun)}`.trim(),
    `à_noter ${writeNumbers(others)}`.trim(),
    `fin ${graded.length}\n`,
  ].join("\n");
  return { text, graded: graded.length, begun, isEmpty: lines.length === 0 };
}

/**
 * The line of an answer, or none when there is no whole grade, doubt or remark to give.
 * @param {Numbered} answer
 * @param {Grade | undefined} grade
 */
function writeAnswer(answer, grade) {
  if (!grade) return [];
  const isWhole = findMissing(answer, grade) === null;
  if (!isWhole && !isMarked(grade)) return [];
  const columns = isWhole ? writeColumns(answer, grade) : null;
  const words = [
    answer.number,
    answer.code,
    columns ? ANSWERED[Number(columns.answered)] : "à_noter",
    ...(columns ? writeMistake(columns) : []),
    ...(grade.hasDoubt ? ["doute=oui"] : []),
    ...writeText("preuve", columns?.proof.join(" / ") ?? ""),
    ...writeText("note", grade.remark),
    ...writeText("question", grade.question),
  ];
  return [words.join(" ")];
}

/** @param {ReturnType<typeof writeColumns>} columns */
function writeMistake({ harm, other_amount, causes, rule_repeated, false_rule_written, sentence_lost }) {
  const kinds = harm.map((kind) => KINDS[kind]).join("+");
  const said = (/** @type {boolean | null} */ isSo) => (isSo ? "oui" : "non");
  const ofRule = [`règle_vraie=${KEPT[Number(rule_repeated)]}`, `règle_fausse=${said(false_rule_written)}`];
  return [
    `erreurs=${kinds || "aucune"}`,
    ...(other_amount ? ["prix_d_autre_chose=oui"] : []),
    ...(causes.length > 0 ? [`cause=${causes.map((cause) => CAUSES[cause]).join("+")}`] : []),
    ...(rule_repeated === null ? [] : [...ofRule, `phrase_perdue=${said(sentence_lost)}`]),
  ];
}

/**
 * The words of a person or of the screen, on one line. The reader of the text refuses a NUL sign, and half of a sign that
 * takes two, which a cut can leave.
 * @param {string} name
 * @param {string} words
 */
function writeText(name, words) {
  const whole = words.replaceAll("\0", "").replace(/\p{Surrogate}/gu, "\ufffd");
  return whole.trim() === "" ? [] : [`${name}=${JSON.stringify(whole.trim())}`];
}

/**
 * Numbers in their order, as in 2-35,37.
 * @param {number[]} numbers
 */
function writeNumbers(numbers) {
  const starts = numbers.filter((number) => !numbers.includes(number - 1));
  const ends = numbers.filter((number) => !numbers.includes(number + 1));
  return starts.map((start, index) => (start === ends[index] ? `${start}` : `${start}-${ends[index]}`)).join(",");
}
