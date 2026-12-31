/* One element, made as text and never as HTML: a text of the data cannot become a tag or an address. */

/**
 * One element. An attribute or a child that does not exist is an error, because the browser would write "undefined".
 * @param {string} tag
 * @param {Record<string, string>} [attributes]
 * @param {...(string | Node)} children
 */
export function el(tag, attributes = {}, ...children) {
  if ([...Object.values(attributes), ...children].some((one) => one === undefined || one === null)) {
    throw new Error(`An element ${tag} gets an attribute or a child that does not exist`);
  }
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

/**
 * One element of a drawing.
 * @param {string} tag
 * @param {Record<string, string>} attributes
 * @param {...Node} children
 */
export function svg(tag, attributes, ...children) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

/**
 * Give an element these children. One that is there already is never moved, so what has the focus in it keeps it.
 * @param {HTMLElement} parent
 * @param {Node[]} children
 */
export function setChildren(parent, children) {
  for (const old of [...parent.childNodes]) if (!children.includes(old)) old.remove();
  for (const [index, child] of children.entries()) {
    if (parent.childNodes[index] !== child) parent.insertBefore(child, parent.childNodes[index] ?? null);
  }
}

/**
 * Draw a part of the page without losing the focus. When a drawing takes away what had it, a link that led there for
 * example, the title gets it: a keyboard and a screen reader then go on from the new view and not from the top of the page.
 * Without a title yet, the part itself holds the focus until the next drawing in it.
 * @param {HTMLElement} part
 * @param {() => void} draw
 */
export function keepFocus(part, draw) {
  const held = document.activeElement;
  const isWaiting = held !== document.body && held?.contains(part); // for a title: see below
  const isIn = isWaiting || part.contains(held);
  draw();
  if (!isIn) return;
  // The drawing can give the focus to a better place, and does so once its elements are in the page.
  queueMicrotask(() => {
    const now = document.activeElement;
    if (now !== document.body && !(isWaiting && now === held)) return;
    focusTitle(part);
  });
}

/**
 * A text whose names and addresses can go to the next line after a "/". A copy of it has the same characters.
 * @param {string} text
 */
export function breakAfterSlashes(text) {
  return text.split(/(?<=\/)/).flatMap((part, index) => (index === 0 ? [part] : [el("wbr"), part]));
}

/**
 * A sentence with the name of a model in it: "company/model-5-5" goes to the next line after its "/", and its last
 * hyphen never leaves one character alone there. A copy of it has the same characters.
 * @param {string} text
 */
export function wrapNames(text) {
  return text.split(/([^\s/-]+-[^\s/-](?![^\s,]))/).flatMap((part, index) => {
    return index % 2 === 0 ? breakAfterSlashes(part) : [el("wbr"), el("span", { class: "on-one-line" }, part)];
  });
}

/**
 * Do something once the browser has drawn what changed, so that the visitor does not wait for it.
 * @param {() => void} task
 */
export function afterDrawing(task) {
  // A frame is drawn just after its callback, so the task that follows it comes after the drawing.
  requestAnimationFrame(() => setTimeout(task));
}

/**
 * Load a script or a stylesheet that the opening did not ask for. It ends once the file is there.
 * @param {HTMLElement} node its element
 */
export function loadInHead(node) {
  return new Promise((resolve, reject) => {
    node.addEventListener("load", resolve);
    node.addEventListener("error", () => reject(new Error(`${node.outerHTML} did not load`)));
    document.head.append(node);
  });
}

/**
 * @param {string} id
 * @returns {HTMLElement}
 */
export function byId(id) {
  const node = document.getElementById(id);
  if (!node) throw new Error(`The page has no element #${id}`);
  return node;
}

/**
 * Give the focus to the title of a part, or to the part itself without a title: a keyboard and a screen reader go on
 * from there. The title of a phone is a line of one pixel while an open answer takes the place of the list: a visitor
 * cannot see where the focus is, so the open answer gets it.
 * @param {HTMLElement} part
 * @param {boolean} [hasToScroll] a visitor asked for this place, so it comes into the window; a drawing does not scroll
 */
export function focusTitle(part, hasToScroll = false) {
  const isSeen = (/** @type {HTMLElement} */ one) => one.getBoundingClientRect().height > 1;
  const title =
    [.../** @type {NodeListOf<HTMLElement>} */ (part.querySelectorAll("h1, .open-answer"))].find(isSeen) ??
    part.querySelector("h1") ??
    part;
  title.setAttribute("tabindex", "-1");
  // The scroll of focus() centres a part taller than the window, so its top would be out of view.
  title.focus({ preventScroll: true });
  if (hasToScroll) title.scrollIntoView({ block: "start" });
}

/**
 * A part that scrolls on its own, as a code block or a wide table does: a keyboard stops there while there is
 * something to scroll, and never when all is in view. While it has the focus and no longer scrolls, it keeps a stop that
 * the keyboard cannot reach, until the focus leaves: the focus is not lost under the fingers of the visitor.
 * `data-more` names the sides where more of it is out of view ("left", "right"), for the shade of its edges.
 * @param {HTMLElement} part
 * @returns {HTMLElement}
 */
export function makeScrollable(part) {
  const follow = () => {
    const isScrolling = part.scrollWidth > part.clientWidth || part.scrollHeight > part.clientHeight;
    if (isScrolling) part.setAttribute("tabindex", "0");
    else if (part === document.activeElement) part.setAttribute("tabindex", "-1");
    else part.removeAttribute("tabindex");
    const hidden = part.scrollWidth - part.clientWidth - part.scrollLeft;
    const sides = [part.scrollLeft > 1 ? "left" : "", hidden > 1 ? "right" : ""];
    part.setAttribute("data-more", sides.filter(Boolean).join(" "));
  };
  part.addEventListener("scroll", follow, { passive: true });
  part.addEventListener("blur", follow);
  const watch = new ResizeObserver(follow);
  watch.observe(part);
  for (const child of part.children) watch.observe(child);
  return part;
}
