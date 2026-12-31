/* The address of the page to grade: "noter.html#12" is the answer 12, and "noter.html#fin" the end. */

/** What the address names, or "". */
export function readAddress() {
  return location.hash.slice(1);
}

/**
 * Put a place in the address, as one step of Back. The one that the page shows by itself at the opening is no step.
 * @param {string} place
 * @param {{ isStep?: boolean }} [options]
 */
export function putAddress(place, { isStep = true } = {}) {
  if (place === readAddress()) return;
  if (isStep) history.pushState(null, "", `#${place}`);
  else history.replaceState(null, "", `#${place}`);
}
