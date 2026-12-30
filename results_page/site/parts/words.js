/* The words of the page. They are written in Python, in results_page/words/, and come with the data. */

/**
 * The text of a word with its holes filled: "{seen} right of {total}" with { seen: 66, total: 92 }. A word that does not
 * exist, or a hole with no value, is an error that names it: the visitor must never read "undefined".
 * @param {{ key: string, text: string }[]} words
 * @param {string} key the file of the word and its name: "explore.lead"
 * @param {Record<string, string | number>} [values]
 */
export function say(words, key, values = {}) {
  const word = words.find((one) => one.key === key);
  if (!word) throw new Error(`The page has no word ${key}`);
  return word.text.replace(/\{(\w+)\}/g, (_, hole) => {
    const value = values[hole];
    const isThere = typeof value === "string" ? value !== "" : Number.isFinite(value);
    if (!isThere) throw new Error(`The word ${key} has no value for {${hole}}: ${value}`);
    return String(value);
  });
}

/**
 * "one, two and three".
 * @param {string[]} texts
 */
export function joinWords(texts) {
  return new Intl.ListFormat("en-GB").format(texts);
}
