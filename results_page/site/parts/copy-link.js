/* The button that copies the address of the present view, to send it to somebody. */

import { el } from "./dom.js";
import { copyText } from "./hand-over.js";

/**
 * The button, and the place of what it says. Also in the frame of huggingface.co, the link is the one of the page
 * itself: it opens the page alone, without the bar of that site. When the browser refuses the copy, the address is
 * there, selected.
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
    const address = location.href;
    if (await copyText(address)) {
      said.append(copied);
      return;
    }
    const input = /** @type {HTMLInputElement} */ (el("input", { type: "text", readonly: "", value: address }));
    place.append(el("label", {}, refused, " ", input));
    input.select();
  });
  return place;
}
