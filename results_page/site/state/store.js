/* The one place where the state of the page changes. The address holds it, so a link, a click and Back go the same way:
 * the address changes, the page reads it, and draws what it says. */

import { read, write } from "./address.js";

/** @typedef {import("./state.js").Data} Data */
/** @typedef {import("./state.js").State} State */
/** @typedef {import("./settle.js").Problem} Problem */
/** @typedef {(state: State, options?: { isStep?: boolean }) => void} Show */

/** The site that has this page in a frame. No other one gets the address. */
const HUGGING_FACE = "https://huggingface.co";

/**
 * Calls `draw` now, and each time that the address changes, with the state of the address, what the page could not
 * follow in it, and `show`.
 *
 * `show` puts a new state in place of the present one, as one step of Back. With `isStep: false` it adds no step:
 * "Next" of an open answer, for example, so that Back still closes this answer. A plain link to an address does the same
 * as `show`.
 * @param {Data} data
 * @param {(state: State, problems: Problem[], show: Show) => void} draw
 */
export function start(data, draw) {
  const sync = () => {
    const { state, problems } = read(data, location.hash);
    draw(state, problems, show);
  };
  const follow = () => {
    tellFrame();
    sync();
  };
  /** @type {Show} */
  const show = (state, { isStep = true } = {}) => {
    const address = write(data, state);
    if (address === location.hash) return;
    if (isStep) history.pushState(null, "", address);
    else history.replaceState(null, "", address);
    follow();
  };
  addEventListener("hashchange", follow);
  sync();
}

/**
 * Hugging Face gives the address to the page only when it opens, so the page sends each change to the frame round it:
 * https://huggingface.co/docs/hub/spaces-handle-url-parameters
 */
function tellFrame() {
  if (window.parent === window) return;
  window.parent.postMessage({ hash: location.hash }, HUGGING_FACE);
}
