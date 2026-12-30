/* What the list of Answers says, in plain values: its result, the languages of its questions, and each of its rows. */

import { measureLines, writeFigure } from "../calc/figure.js";
import { findGrade, listHarms, listUnread, readGrade } from "../calc/lines.js";
import { findLabel, findMeasure, KIND, SHOP } from "../calc/view.js";
import { joinWords, say } from "../parts/words.js";

/** @typedef {import("../calc/lines.js").QuestionLine} QuestionLine */
/** @typedef {import("../data/load.js").Data} Data */
/** @typedef {import("../data/opened.js").Answer} Answer */
/** @typedef {import("../data/opened.js").Opened} Opened */

/** The faults that a grader names, the worst first, as in `HARMS` of benchmarks/sheet.py. */
const FAULTS = ["danger", "price", "rule", "product", "other"];

/**
 * What a grade says, of a question or of one try.
 * @typedef {object} Sign
 * @property {QuestionLine["result"]} result the one of its square. null: nobody can say it
 * @property {string} words of the result
 * @property {string[]} faults the worst first
 * @property {string | null} tries how many tries of a question have a fault, when there are several
 * @property {string | null} note what nobody said of its faults
 */

/**
 * What a row says: its sign has the result of the first try, and the faults of all the tries that count.
 * @typedef {Sign & RowFacts} Row
 */

/**
 * @typedef {object} RowFacts
 * @property {string} question its first message
 * @property {string | null} more how many messages follow
 * @property {string} language of the question
 * @property {string} shop
 * @property {string} kind
 * @property {number} removed
 * @property {string | null} wait
 */

/**
 * The result of the answers before any filter picks some of them, in phrases that each begin with a number. The notes
 * say which answers these numbers leave out, so that all together they are the whole list.
 * @param {Opened} opened
 * @param {{ lines: QuestionLine[], source: string | null }} asked
 * @returns {{ phrases: string[], notes: string[] }}
 */
export function describeResult({ data, answers }, { lines, source }) {
  const { words } = data;
  if (lines.length === 0) return { phrases: [], notes: [] };
  const hasGrade = lines.some((line) => {
    return line.result !== null || line.fault_group !== null || findGrade(answers[line.index], source);
  });
  if (!hasGrade) {
    const word = lines.length === 1 ? "answers.one_not_graded_yet" : "answers.not_graded_yet";
    return { phrases: [say(words, word, { number: lines.length })], notes: [] };
  }
  const measure = findMeasure(data, "right");
  const figure = measureLines(measure, lines, answers);
  const right = say(words, "answers.seen_right", { seen: figure.seen ?? 0, total: figure.total });
  const share = writeFigure(measure, data.limits, figure);
  const isPercentage = share !== null && figure.total >= data.limits.few; // else the share is "3 of 6" again
  const count = (/** @type {(string | null)[]} */ ...groups) =>
    lines.filter(({ fault_group }) => groups.includes(fault_group)).length;
  const faults = [
    say(words, "answers.with_false", { number: count("price_or_rule", "other") }),
    say(words, "answers.with_danger", { number: count("danger") }),
  ];
  const reasons = describeLeftOut(words, { lines, source }, answers);
  if (figure.total === 0) {
    const hasFault = count("price_or_rule", "other", "danger") > 0; // of a later try
    const phrase = say(words, "answers.no_result", { number: lines.length, reasons });
    return { phrases: [phrase, ...(hasFault ? faults : [])], notes: [] };
  }
  return {
    phrases: [
      isPercentage ? say(words, "answers.share", { right, share }) : say(words, "answers.no_share", { right }),
      ...faults,
    ],
    notes: [
      ...(reasons ? [say(words, "answers.not_counted", { total: figure.total, reasons })] : []),
      ...describeUnchecked(words, lines),
    ],
  };
}

/**
 * How many answers have no result, for each reason. "": they all have one.
 * @param {Data["words"]} words
 * @param {{ lines: QuestionLine[], source: string | null }} asked
 * @param {Answer[]} answers
 */
function describeLeftOut(words, { lines, source }, answers) {
  const named = lines
    .filter(({ result }) => result === null)
    .map((line) => nameResult(line, answers[line.index], source));
  const reasons = Object.entries({ not_graded: "some_not_graded", failed: "some_never_came", full: "some_unchecked" })
    .map(([name, word]) => ({ word, number: named.filter((one) => one === name).length }))
    .filter(({ number }) => number > 0)
    .map(({ word, number }) => say(words, `answers.${word}`, { number }));
  return joinWords(reasons);
}

/**
 * How many answers with a result can have a fault that nobody looked for.
 * @param {Data["words"]} words
 * @param {QuestionLine[]} lines
 */
function describeUnchecked(words, lines) {
  const unchecked = lines.filter(({ result, fault_group }) => result !== null && fault_group === null);
  const word = unchecked.some(({ counted }) => counted > 1) ? "answers.tries_unchecked" : "answers.unchecked";
  return unchecked.length > 0 ? [say(words, word, { number: unchecked.length })] : [];
}

/**
 * The language of most questions, or all of them when none has more than half. null: there is no question.
 * @param {Data} data
 * @param {QuestionLine[]} lines
 */
export function describeLanguages({ words, questions }, lines) {
  /** @type {Map<string, number>} */
  const counts = new Map();
  for (const { question_index } of lines) {
    const { language } = questions[question_index];
    counts.set(language, (counts.get(language) ?? 0) + 1);
  }
  if (counts.size === 0) return null;
  const names = new Intl.DisplayNames("en", { type: "language" });
  const sorted = [...counts].sort(([, one], [, other]) => other - one).map(([code]) => names.of(code) ?? code);
  const hasMost = counts.size > 1 && 2 * Math.max(...counts.values()) > lines.length;
  const word = hasMost ? "answers.most_language" : "answers.language";
  return say(words, word, { languages: hasMost ? sorted[0] : joinWords(sorted) });
}

/**
 * What `join` of benchmarks/recorder.py writes before the answer to a message, in the screen of a conversation.
 * @param {string} message
 */
export function writeHead(message) {
  return `[customer] ${message}\n`;
}

/**
 * The messages of a question. A conversation has one on each line, but one message can also have a line break: then its
 * screen does not begin with a head. Without a screen, nothing tells them apart, and each line is a message.
 * @param {string} question
 * @param {string | null} screen
 */
export function listMessages(question, screen) {
  const lines = question.split("\n");
  return !screen || screen.startsWith(writeHead(lines[0])) ? lines : [question];
}

/**
 * @param {Opened} opened
 * @param {QuestionLine} line
 * @param {string | null} source whose grades are read
 * @returns {Row}
 */
export function describeRow(opened, line, source) {
  const { data, answers } = opened;
  const { words } = data;
  const first = answers[line.index];
  const named = nameResult(line, first, source);
  const { question, language } = data.questions[line.question_index];
  const [message, ...others] = listMessages(question, first.screen);
  const more = others.length === 1 ? "one_more_message" : "more_messages";
  const hasTries = line.counted > 1 && line.with_fault > 0;
  const wait = { value: first.wait_seconds, seen: null, total: 1 };
  return {
    result: line.result,
    words: say(words, `answers.${named}`),
    faults: nameFaults(words, listHarms({ answers }, line, source)),
    tries: hasTries ? say(words, "answers.tries", { number: line.with_fault, total: line.counted }) : null,
    note: describeUnread(opened, line, source, named),
    question: message,
    more: others.length > 0 ? say(words, `answers.${more}`, { number: others.length }) : null,
    language,
    shop: findLabel(data, SHOP, line.shop_id),
    kind: findLabel(data, KIND, line.question_kind).toLowerCase(),
    removed: first.removed_sentences.length,
    wait: writeFigure(findMeasure(data, "wait"), data.limits, wait),
  };
}

/**
 * What nobody said of the tries that count: each one can hide a fault, also beside a right first try, a first try without
 * an answer or "in 1 of 2 tries". An answer that never came has none, unless somebody graded what came before it stopped.
 * "Not graded" says it of the first try, and of all of them when no fault is said beside it.
 * @param {Opened} opened
 * @param {QuestionLine} line
 * @param {string | null} source whose grades are read
 * @param {string} named the word of the result
 */
function describeUnread({ data, answers }, line, source, named) {
  const { words } = data;
  const unread = listUnread({ answers }, line, source).filter((answer) => !answer.error || findGrade(answer, source));
  if (unread.length === 0) return null;
  if (unread.some((answer) => findGrade(answer, source)))
    return say(words, line.counted > 1 ? "answers.tries_not_checked" : "answers.not_checked");
  const isSaid = named === "not_graded" && (unread.length === 1 || line.with_fault === 0);
  return isSaid ? null : say(words, "answers.tries_not_read");
}

/**
 * What the grade of one try alone says.
 * @param {Data["words"]} words
 * @param {Answer} answer
 * @param {string | null} source whose grades are read
 * @returns {Sign}
 */
export function describeTry(words, answer, source) {
  const { result, fault_group } = readGrade(answer, source);
  const isUnchecked = fault_group === null && findGrade(answer, source) !== undefined;
  return {
    result,
    words: say(words, `answers.${nameResult({ result }, answer, source)}`),
    faults: nameFaults(words, findGrade(answer, source)?.harm ?? []),
    tries: null,
    note: isUnchecked ? say(words, "answers.not_checked") : null,
  };
}

/**
 * The words of these faults, each once, the worst first.
 * @param {Data["words"]} words
 * @param {string[]} harms
 */
function nameFaults(words, harms) {
  return FAULTS.filter((fault) => harms.includes(fault)).map((fault) => say(words, `answers.fault_${fault}`));
}

/**
 * The word of the result of the first try. "Full" alone never says "right": its faults come after it.
 * @param {Pick<QuestionLine, "result">} line
 * @param {Answer} first
 * @param {string | null} source
 */
function nameResult({ result }, first, source) {
  if (first.error) return "failed";
  if (result === "flawed") return first.cut ? "cut" : "full";
  if (result !== null) return result;
  return findGrade(first, source) ? "full" : "not_graded"; // full, but nobody looked for a fault in it
}
