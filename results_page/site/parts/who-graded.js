/* The sentence on who graded. Every screen says it with the same words, so that nobody takes the grades of one AI for
 * those of a person.
 */

import { say } from "./words.js";

/** @typedef {Parameters<typeof say>[0]} Words */

/**
 * How many answers a person read, among those that the figure counts.
 * @typedef {object} Read
 * @property {number} persons
 * @property {number} total
 * @property {boolean} isOneEach is there one answer for each question? Not with several models, shops or kinds
 * @property {string | null} [round] the number of the one round that these answers are of, when the figure has others.
 *   null: each line has another last round
 */

/**
 * "Graded by two AI graders. A person read 15 of these 92."
 * @param {Words} words
 * @param {{ graded_by: string, grader: string | null }} source
 * @param {Read} read
 * @param {string[]} models the names of all the tested ones, "company/model"
 */
export function describeGraders(words, { graded_by, grader }, read, models) {
  const said = describeGrader(words, { graded_by, grader }, models);
  return ["persons", "provisional"].includes(graded_by) ? said : `${said} ${countPersons(words, read)}`;
}

/**
 * Who gave one grade: "Graded by two AI graders."
 * @param {Words} words
 * @param {{ graded_by: string, grader: string | null }} grade
 * @param {string[]} models the names of all the tested ones, "company/model"
 */
export function describeGrader(words, { graded_by, grader }, models) {
  if (graded_by === "persons") return say(words, "basis.persons");
  if (graded_by === "provisional")
    return `${nameOne(words, String(grader), models)} ${say(words, "basis.provisional")}`;
  return say(words, "basis.graders");
}

/**
 * One AI alone, with its company: an AI can be kind to a model of its own company.
 * @param {Words} words
 * @param {string} grader
 * @param {string[]} models
 */
function nameOne(words, grader, models) {
  const company = findCompany(grader);
  if (company === null) return say(words, "basis.one", { grader });
  const isSame = models.some((model) => findCompany(model) === company);
  return say(words, isSame ? "basis.one_same_company" : "basis.one_other_company", { grader, company });
}

/** @param {string} name "company/model" */
function findCompany(name) {
  return name.includes("/") ? name.split("/")[0] : null;
}

/**
 * @param {Words} words
 * @param {Read} read
 */
function countPersons(words, { persons, total, isOneEach, round }) {
  const values = { persons: persons === 0 ? say(words, "basis.none") : persons, total };
  if (round === null) return say(words, "basis.read_answers_last", values);
  const one = persons === 0 ? "basis.read_no_one" : "basis.read_one";
  const word = total === 1 ? one : isOneEach ? "basis.read_questions" : "basis.read_answers";
  return round === undefined ? say(words, word, values) : say(words, `${word}_in`, { ...values, round });
}
