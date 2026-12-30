/* The pairs of questions of two sides, for a comparison. */

/** @typedef {import("../data/load.js").Data} Data */

/**
 * What a side has for a question: an answer, or a question line.
 * @typedef {{ index: number, question_index: number, question_id: string }} Asked
 */

/**
 * Each question once, with what it has on each side, or null. A pair is first the same question (the same line of
 * `questions`: the same words and the same expected answer), then the same name in the same shop, then the same words
 * in the same shop. The two last ones are a question that changed: `question_index` is not the same on the two sides.
 * @template {Asked} T
 * @param {Data["questions"]} questions
 * @param {T[]} before
 * @param {T[]} after
 * @returns {{ before: T | null, after: T | null }[]} those of the after side first, in its order
 */
export function pairQuestions(questions, before, after) {
  /** @type {((asked: T) => number | string)[]} */
  const keys = [
    ({ question_index }) => question_index,
    ({ question_index, question_id }) => JSON.stringify([questions[question_index].shop_id, question_id]),
    ({ question_index }) => JSON.stringify([questions[question_index].shop_id, questions[question_index].question]),
  ];
  const left = new Map(before.map((asked) => [asked.index, asked]));
  /** @type {Map<number, T>} */
  const twins = new Map(); // of the after side, by index
  for (const key of keys) {
    /** @type {Map<number | string, T>} */
    const waiting = new Map();
    for (const asked of left.values()) if (!waiting.has(key(asked))) waiting.set(key(asked), asked);
    for (const asked of after) {
      const twin = twins.has(asked.index) ? undefined : waiting.get(key(asked));
      if (!twin) continue;
      waiting.delete(key(asked));
      left.delete(twin.index);
      twins.set(asked.index, twin);
    }
  }
  return [
    ...after.map((asked) => ({ before: twins.get(asked.index) ?? null, after: asked })),
    ...[...left.values()].map((asked) => ({ before: asked, after: null })),
  ];
}
