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

/** The names of all that is kept here, also by other pages of the same address. */
export function listKeys() {
  try {
    return Object.keys(localStorage);
  } catch {
    return [];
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
