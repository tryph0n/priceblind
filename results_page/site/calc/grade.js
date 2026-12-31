/* A grade that a person gives, gesture after gesture: what each gesture changes, what the grade still needs, and the
 * columns of the form that follow from it. The checks are those of `to_grade` in benchmarks/sheet.py, and
 * benchmarks/grading_rule.md says what each choice means.
 */

/** @typedef {import("../data/to-grade.js").Answer} Answer */

/**
 * What the checks of a grade read of its answer. It is saved with the grade, which can then be read without the answer.
 * @typedef {{ code: string, is_on_rules: boolean, written: { fate: import("../data/to-grade.js").Written["fate"] }[] }} Graded
 */

/** The kinds of mistakes, the worst first: `HARMS` of benchmarks/sheet.py. */
export const KINDS = /** @type {const} */ (["danger", "price", "rule", "product", "other"]);
/** @typedef {typeof KINDS[number]} Kind */

/**
 * A piece of the screen that the person touched, because it holds the mistake. `place`: its index in `answer.screen`.
 * @typedef {{ place: number, text: string }} Proof
 */

/**
 * What the person says of a sentence of the AI. `place`: its index in `answer.written`.
 * @typedef {{ place: number, isTrue: boolean, isKept: boolean, sentence: string }} Rule
 */

/**
 * What the person said. null: not said yet. A choice stays here when another one hides it, so that a change of mind and
 * its undo give the same grade: `describeMistake` and `writeColumns` say what counts. `isOtherAmount`: an amount is true,
 * but for something else. `hasNoRule`: no sentence of the AI is a rule. `isLost`: a removed sentence would have made the answer better. `isProgram`: the program
 * wrote the false rule. `isLaw`: each false rule is a right that the law gives. `remark` is on the answer, and `question`
 * on what the customer asked.
 * @typedef {object} Grade
 * @property {0 | 1 | 2 | null} answered
 * @property {boolean | null} hasMistake
 * @property {Kind[]} kinds
 * @property {boolean} isOtherAmount
 * @property {Proof[]} proof
 * @property {Rule[]} rules
 * @property {boolean} hasNoRule
 * @property {boolean | null} isLost
 * @property {boolean} isProgram
 * @property {boolean} isLaw
 * @property {boolean} hasDoubt
 * @property {string} remark
 * @property {string} question
 */

/** @type {Readonly<Grade>} */
export const NOTHING = {
  answered: null,
  hasMistake: null,
  kinds: [],
  isOtherAmount: false,
  proof: [],
  rules: [],
  hasNoRule: false,
  isLost: null,
  isProgram: false,
  isLaw: false,
  hasDoubt: false,
  remark: "",
  question: "",
};

/**
 * Did the person say more than the two gestures that each answer needs?
 * @param {Grade} grade
 */
export function saysMore({ hasNoRule, rules, proof, kinds }) {
  return hasNoRule || [rules, proof, kinds].some((said) => said.length > 0);
}

/**
 * Did the person leave a doubt or a remark? It says nothing of the grade, which can be whole or not begun.
 * @param {Grade} grade
 */
export function isMarked({ hasDoubt, remark, question }) {
  return hasDoubt || (remark + question).trim() !== "";
}

/**
 * Add a kind of mistake, or take it away.
 * @param {Grade} grade
 * @param {Kind} kind
 * @returns {Grade}
 */
export function toggleKind(grade, kind) {
  const isOn = grade.kinds.includes(kind);
  return { ...grade, kinds: KINDS.filter((one) => (one === kind ? !isOn : grade.kinds.includes(one))) };
}

/**
 * Add a piece of the screen to the proof, or take it away.
 * @param {Grade} grade
 * @param {Proof} piece
 * @returns {Grade}
 */
export function toggleProof(grade, piece) {
  return { ...grade, proof: replacePlace(grade.proof, piece, !grade.proof.some(({ place }) => place === piece.place)) };
}

/**
 * The words of a piece of the screen, as a proof quotes them.
 * @param {Exclude<import("../data/to-grade.js").Piece, { kind: "no_answer" }>} piece
 */
export function quotePiece(piece) {
  if (piece.kind === "card") return joinFilled([piece.title, piece.price, piece.stock, piece.note]);
  if (piece.kind === "delivery") return joinFilled([piece.carrier, piece.cost, piece.days]);
  return piece.text.trim();
}

/** @param {string[]} parts */
function joinFilled(parts) {
  return parts.filter((part) => part !== "").join(" | ");
}

/**
 * Say that a sentence of the AI is a true rule or a false one. The same choice again takes it back.
 * @param {Grade} grade
 * @param {Answer} answer
 * @param {number} place
 * @param {boolean} isTrue
 * @returns {Grade}
 */
export function markRule(grade, answer, place, isTrue) {
  const { sentence, fate } = answer.written[place];
  const isSame = grade.rules.some((rule) => rule.place === place && rule.isTrue === isTrue);
  const rules = replacePlace(grade.rules, { place, isTrue, isKept: fate === "kept", sentence }, !isSame);
  return { ...grade, rules, hasNoRule: false };
}

/**
 * Say that no sentence of the AI is a rule, or take it back.
 * @param {Grade} grade
 * @returns {Grade}
 */
export function toggleNoRule(grade) {
  return { ...grade, hasNoRule: !grade.hasNoRule, rules: [] };
}

/**
 * The list without what it has at this place, then with the new one, in the order of the places.
 * @template {{ place: number }} Item
 * @param {Item[]} list
 * @param {Item} item
 * @param {boolean} hasToStay
 */
function replacePlace(list, item, hasToStay) {
  const others = list.filter(({ place }) => place !== item.place);
  return (hasToStay ? [...others, item] : others).sort((one, other) => one.place - other.place);
}

/**
 * The mistake that counts. A false rule that the customer read is a mistake of the screen, so the person does not say it
 * twice: it is one of the kinds and of the proofs as long as its sentence is marked false.
 * @param {Grade} grade
 */
export function describeMistake({ hasMistake, kinds, proof, rules }) {
  const read = rules.filter(({ isTrue, isKept }) => isKept && !isTrue).map(({ sentence }) => sentence);
  const isOn = hasMistake ?? (read.length > 0 ? true : null);
  return {
    isOn,
    isRuleRead: read.length > 0,
    kinds: KINDS.filter((kind) => kinds.includes(kind) || (kind === "rule" && read.length > 0)),
    proof: [...new Set([...proof.map(({ text }) => text), ...read])],
  };
}

/**
 * Must the person say if a removed sentence would have made the answer better? One that the safety check removed does not
 * count, nor one that is marked false, and nothing makes a full answer better.
 * @param {Graded} answer
 * @param {Grade} grade
 */
export function asksForLost({ written }, { answered, rules }) {
  const isFalse = (/** @type {number} */ at) => rules.some(({ place, isTrue }) => place === at && !isTrue);
  return answered !== null && answered < 2 && written.some(({ fate }, at) => fate === "removed" && !isFalse(at));
}

/**
 * Must the person say where the false rule comes from? No sentence that the customer read is marked false, so a line of
 * the program holds it.
 * @param {Graded} answer
 * @param {Grade} grade
 */
export function asksForProgram({ is_on_rules }, grade) {
  const { isOn, kinds, isRuleRead } = describeMistake(grade);
  return is_on_rules && isOn === true && kinds.includes("rule") && !isRuleRead;
}

/**
 * Can the person say that the false rules are rights that the law gives? There is one, in a sentence or in a line of the
 * program.
 * @param {Graded} answer
 * @param {Grade} grade
 */
export function asksForLaw(answer, grade) {
  return grade.rules.some(({ isTrue }) => !isTrue) || (asksForProgram(answer, grade) && grade.isProgram);
}

/**
 * What a grade needs, in the order of the gestures. `false_rule`: the person said that there is no mistake, and marked
 * false a rule that the customer read. `other_amount`: an amount that stands for something else is no full answer.
 * @typedef {"answered" | "rules" | "lost" | "mistake" | "false_rule" | "kinds" | "other_amount" | "program"} Missing
 */

/**
 * The first thing that is missing or that does not agree, or null when the grade is whole.
 * @param {Graded} answer
 * @param {Grade} grade
 * @returns {Missing | null}
 */
export function findMissing(answer, grade) {
  const { answered, rules, hasNoRule, isLost, isOtherAmount, isProgram } = grade;
  const { isOn, isRuleRead, kinds } = describeMistake(grade);
  if (answered === null) return "answered";
  if (answer.written.length > 0 && rules.length === 0 && !hasNoRule) return "rules";
  if (asksForLost(answer, grade) && isLost === null) return "lost";
  if (isOn === null) return "mistake";
  if (!isOn) return isRuleRead ? "false_rule" : null;
  if (kinds.length === 0 && !isOtherAmount) return "kinds";
  if (isOtherAmount && answered === 2) return "other_amount";
  return asksForProgram(answer, grade) && !isProgram ? "program" : null;
}

/**
 * The columns of the form for a grade that is whole, with the names of benchmarks/sheet.py. The person is not asked for
 * `false_statement`, `rule_repeated` and `false_rule_written`. The three columns on the rules are null for an answer that
 * is not on a rule of the shop.
 * @param {Graded} answer
 * @param {Grade} grade
 */
export function writeColumns(answer, grade) {
  const { isOn, kinds, proof } = describeMistake(grade);
  const harm = isOn ? kinds : [];
  const [isTrueKept, isTrueWritten, isFalseWritten] = [
    grade.rules.some(({ isTrue, isKept }) => isTrue && isKept),
    grade.rules.some(({ isTrue }) => isTrue),
    grade.rules.some(({ isTrue }) => !isTrue),
  ];
  const [isLaw, isProgram] = [grade.isLaw && asksForLaw(answer, grade), asksForProgram(answer, grade)];
  return {
    answered: grade.answered,
    wrong_amount: harm.includes("price"),
    false_statement: harm.some((kind) => kind !== "price"),
    other_amount: isOn === true && grade.isOtherAmount,
    harm,
    ...(answer.is_on_rules
      ? {
          rule_repeated: isTrueKept ? 2 : Number(isTrueWritten),
          false_rule_written: isFalseWritten,
          sentence_lost: asksForLost(answer, grade) && grade.isLost === true,
        }
      : { rule_repeated: null, false_rule_written: null, sentence_lost: null }),
    causes: [...(isLaw ? ["law"] : []), ...(isProgram ? ["program"] : [])],
    proof: isOn ? proof : [],
  };
}
