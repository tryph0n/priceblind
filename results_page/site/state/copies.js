/* What a person already took of their grades, copied or in a file: the page then says if something changed since. The
 * whole text is kept in this browser, beside the grades, and in the page when the browser refuses to save.
 */

import { readText, writeText } from "./storage.js";

/** @typedef {ReturnType<typeof makeCopies>} Copies */

/**
 * @param {string} own the start of the keys of the set
 * @param {() => import("../calc/copied-text.js").Notes} write the text of the present grades
 * @param {() => void} [follow] called after each copy
 */
export function makeCopies(own, write, follow = () => {}) {
  const key = `${own}.copied`;
  /** @type {string | null} */
  let unkept = null; // the browser did not save this one
  const readLast = () => unkept ?? readText(key);
  return {
    write,
    /** Did the person take these grades, as they are now? */
    isDone: () => write().text === readLast(),
    /** Did they take some, now or before? */
    hasLast: () => readLast() !== null,
    /** @param {string} text the one that the person has now */
    keep(text) {
      unkept = writeText(key, text) ? null : text;
      follow();
    },
  };
}
