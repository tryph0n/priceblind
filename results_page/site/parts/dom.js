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
 * @param {string} id
 * @returns {HTMLElement}
 */
export function byId(id) {
  const node = document.getElementById(id);
  if (!node) throw new Error(`The page has no element #${id}`);
  return node;
}
