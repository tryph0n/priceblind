/* The address of an answer on the page to grade: "noter.html#12". */

/** @typedef {import("../data/to-grade.js").Answer} Answer */

/**
 * The answer that the address names, or null: it names none, or one that is not in the set.
 * @param {Answer[]} answers
 */
export function readAnswer(answers) {
  return answers.find(({ number }) => location.hash === writeAddress(number)) ?? null;
}

/** Does the address name something? */
export function hasAddress() {
  return location.hash !== "";
}

/**
 * Put the number of an answer in the address, as one step of Back. The first one that the page shows by itself is no step.
 * @param {number} number
 * @param {{ isStep?: boolean }} [options]
 */
export function putAddress(number, { isStep = true } = {}) {
  const address = writeAddress(number);
  if (address === location.hash) return;
  if (isStep) history.pushState(null, "", address);
  else history.replaceState(null, "", address);
}

/** @param {number} number */
function writeAddress(number) {
  return `#${number}`;
}
