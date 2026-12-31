/* What a page gives to a person to take elsewhere: a text in their clipboard, or a file. */

import { el } from "./dom.js";

/**
 * A browser can refuse (a page without https, a frame of another site, a setting): the text is then to be shown,
 * selected.
 * @param {string} text
 * @returns {Promise<boolean>} did the browser take it?
 */
export async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

/**
 * Gives a file that the page makes itself: no server has it.
 * @param {string} name
 * @param {string} type
 * @param {string} text
 */
export function saveFile(name, type, text) {
  const address = URL.createObjectURL(new Blob([text], { type }));
  el("a", { href: address, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(address), 60_000); // a browser can read it after the click
}
