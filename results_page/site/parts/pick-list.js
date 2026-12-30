/* A list of the browser where one value is chosen. The list lies over the chosen name and cannot be seen, because its own
 * text can neither wrap nor be as wide as the name: a long model name would be cut.
 */

import { breakAfterSlashes, el } from "./dom.js";

/**
 * @param {string} id
 * @param {string} label
 * @param {{ value: string, name: string, why?: string | null }[]} options `why`: this one cannot be chosen, for this reason
 * @param {string} chosen the value of one of them
 * @param {(value: string) => void} choose
 */
export function drawPickList(id, label, options, chosen, choose) {
  const items = options.map(({ value, name, why = null }) =>
    why === null ? el("option", { value }, name) : el("option", { value, disabled: "" }, `${name} (${why})`),
  );
  const list = /** @type {HTMLSelectElement} */ (el("select", { id, "aria-label": label }, ...items));
  list.value = chosen;
  list.addEventListener("change", () => choose(list.value));
  const name = options.find(({ value }) => value === chosen)?.name ?? "";
  const seen = el("span", { "aria-hidden": "true" }, ...breakAfterSlashes(name));
  return { node: el("span", { class: "pick" }, seen, list), list };
}
