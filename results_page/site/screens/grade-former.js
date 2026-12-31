/* What the page says when the answers changed since the last visit: the grades of the former ones can still be copied. */

import { el } from "../parts/dom.js";
import { makeSend } from "./grade-send.js";
import { FORMER, writeAllUnreadable, writeUnreadable } from "./grade-send-words.js";

/**
 * Above the first answer of each visit until they are copied, then under the list of the numbers: over each answer, they
 * would push the question away.
 * @param {import("../state/former.js").Former[]} sets
 */
export function makeFormer(sets) {
  const place = el("section", { class: "former", "aria-label": FORMER.title });
  const ways = sets.map(({ set, total, unreadable, copies }) => {
    if (!copies) {
      const all = writeAllUnreadable(unreadable);
      return { isTaken: () => false, first: all, later: all, send: [] };
    }
    const lost = unreadable > 0 ? writeUnreadable(unreadable) : "";
    const send = [makeSend(copies, { set, total }, FORMER).node];
    return { isTaken: copies.isDone, first: `${FORMER.why} ${lost}`.trim(), later: lost, send };
  });
  let isFirst = true;
  return {
    place,
    /** Draw them again, for an answer that opens: what to say above it. */
    draw() {
      const told = isFirst ? ways.filter(({ isTaken }) => !isTaken()) : [];
      isFirst = false;
      const others = ways.filter((way) => !told.includes(way));
      place.replaceChildren(
        ...(others.length > 0 ? [el("h2", {}, FORMER.title)] : []),
        ...others.flatMap(({ later, send }) => (later === "" ? send : [el("p", {}, later), ...send])),
      );
      return told.map(({ first, send }) => el("div", { class: "notice is-problem" }, first, ...send));
    },
  };
}
