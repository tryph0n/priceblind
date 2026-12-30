/* The button that copies the address of the present view, to send it to somebody. */

import { el } from "./dom.js";

/** The Space of this page: `SPACE` of results_page/send_site.py. */
const SPACE = "https://huggingface.co/spaces/sam-bot/priceblind-tests";

/**
 * The address of the view. In a frame, the address of the page is not the one that the visitor sees: a link to it would
 * open the page without the site round it.
 */
function findAddress() {
  return window.parent === window ? location.href : SPACE + location.hash;
}

/**
 * The button, and the place of what it says. When the browser refuses the copy, the address is there, selected.
 * @param {{ copy: string, copied: string, refused: string }} words on the button, after the copy, and before the
 *   address to copy by hand
 */
export function drawCopyLink({ copy, copied, refused }) {
  const button = el("button", { type: "button", class: "as-link" }, copy);
  const said = el("span", { role: "status" });
  const place = el("p", { class: "copy-link" }, button, " ", said);
  button.addEventListener("click", async () => {
    place.querySelector("label")?.remove();
    said.replaceChildren();
    const address = findAddress();
    try {
      await navigator.clipboard.writeText(address);
      said.append(copied);
    } catch {
      const input = /** @type {HTMLInputElement} */ (el("input", { type: "text", readonly: "", value: address }));
      place.append(el("label", {}, refused, " ", input));
      input.select();
    }
  });
  return place;
}
