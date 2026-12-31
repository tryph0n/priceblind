/* How the page to grade shows an amount that a text of the shop or of the tests holds. */

/**
 * Keep an amount on one line: "49,90 €" has a no-break space before its sign. For the screen only: the data, the proof of
 * a mistake and the copy keep the text as it is.
 * @param {string} text
 */
export function keepAmounts(text) {
  return text.replace(/(?<=\d) (?=€)/g, "\u00a0");
}
