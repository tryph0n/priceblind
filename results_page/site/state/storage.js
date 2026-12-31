/* What this browser keeps for the page to grade. A browser that refuses (a private window, a frame of another site) can
 * throw on the word `localStorage` itself.
 */

/** @param {string} key */
export function readText(key) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

/**
 * @param {string} key
 * @param {string} text
 * @returns {boolean} did the browser take it?
 */
export function writeText(key, text) {
  try {
    localStorage.setItem(key, text);
    return true;
  } catch {
    return false;
  }
}
