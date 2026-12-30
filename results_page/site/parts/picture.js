/* A chart of the page as a picture that opens alone: an SVG file with its colours, its title and the names that stand
 * around the drawing. The file names its font and does not hold it: with another font, each text keeps its width, so that
 * no two of them meet.
 */

import { svg } from "./dom.js";

/** What the style of the page gives to a drawing, and what a file must say itself. */
const LOOKS = [
  ...["fill", "fill-opacity", "stroke", "stroke-width", "stroke-opacity", "stroke-dasharray", "opacity"],
  ...["font-family", "font-size", "font-weight", "text-anchor", "visibility"],
];
const EDGE = 16;
const TITLE = { size: 18, line: 24 };

/**
 * The picture of a part of the page that has one drawing or more: each drawing, and each text beside them, where the
 * page shows it.
 * @param {HTMLElement} place
 * @param {string} title
 * @returns {string} the text of the file
 */
export function makePicture(place, title) {
  const { left, top, width, height } = place.getBoundingClientRect();
  const page = getComputedStyle(document.body);
  const { backgroundColor: ground } = getComputedStyle(document.documentElement);
  const font = `600 ${TITLE.size}px ${page.fontFamily}`;
  const heads = breakLines(title, width, font);
  const down = EDGE + heads.length * TITLE.line + EDGE / 2;
  const [whole, high] = [width + 2 * EDGE, down + height + EDGE].map(Math.ceil);
  const shift = { x: EDGE - left, y: down - top };
  const picture = svg(
    "svg",
    { width: `${whole}`, height: `${high}`, viewBox: `0 0 ${whole} ${high}` },
    svg("rect", { width: "100%", height: "100%", fill: ground }),
    ...heads.map((text, index) => {
      const at = { x: `${EDGE}`, y: `${EDGE + index * TITLE.line + TITLE.size}` };
      const look = {
        fill: page.color,
        "font-family": page.fontFamily,
        "font-size": `${TITLE.size}px`,
        "font-weight": "600",
      };
      return write(text, measure(text, font).width, { ...at, ...look });
    }),
    ...[...place.querySelectorAll("svg")].filter((one) => one.checkVisibility()).map((one) => copy(one, shift)),
    ...listTexts(place).flatMap((node) => copyText(node, shift)),
  );
  return new XMLSerializer().serializeToString(picture);
}

/**
 * One drawing with the looks that the page gives it.
 * @param {SVGSVGElement} drawing
 * @param {{ x: number, y: number }} shift from the window to the picture
 */
function copy(drawing, shift) {
  const { left, top, width, height } = drawing.getBoundingClientRect();
  const made = /** @type {SVGSVGElement} */ (drawing.cloneNode(true));
  const copies = [made, ...made.querySelectorAll("*")];
  for (const [index, one] of [drawing, ...drawing.querySelectorAll("*")].entries()) {
    const look = getComputedStyle(one);
    copies[index].removeAttribute("style");
    for (const name of LOOKS) copies[index].setAttribute(name, look.getPropertyValue(name));
    if (one instanceof SVGTextElement) keepWidth(copies[index], one.getComputedTextLength());
  }
  const at = { x: left + shift.x, y: top + shift.y, width, height };
  for (const [name, value] of Object.entries(at)) made.setAttribute(name, `${value}`);
  return made;
}

/**
 * The texts that are not in a drawing and that a visitor sees.
 * @param {HTMLElement} place
 */
function listTexts(place) {
  const walk = document.createTreeWalker(place, NodeFilter.SHOW_TEXT);
  /** @type {Text[]} */
  const texts = [];
  while (walk.nextNode()) texts.push(/** @type {Text} */ (walk.currentNode));
  return texts.filter(({ parentElement: parent }) => parent?.checkVisibility() && !parent.closest("svg, .unseen"));
}

/**
 * One text of the page: a text of the picture for each of its lines.
 * @param {Text} node
 * @param {{ x: number, y: number }} shift
 */
function copyText(node, shift) {
  const look = getComputedStyle(/** @type {HTMLElement} */ (node.parentElement));
  /** @type {{ words: string[], left: number, right: number, top: number, bottom: number }[]} */
  const lines = [];
  for (const { 0: word, index } of node.data.matchAll(/\S+/g)) {
    const range = document.createRange();
    range.setStart(node, index);
    range.setEnd(node, index + word.length);
    const { left, right, top, bottom } = range.getBoundingClientRect();
    const last = lines.at(-1);
    if (last && Math.abs(last.top - top) < 1) Object.assign(last, { words: [...last.words, word], right });
    else lines.push({ words: [word], left, right, top, bottom });
  }
  const { color: fill, fontFamily, fontSize, fontWeight } = look;
  const named = { fill, "font-family": fontFamily, "font-size": fontSize, "font-weight": fontWeight };
  const { fontBoundingBoxAscent: above, fontBoundingBoxDescent: under } = measure(
    node.data,
    `${fontWeight} ${fontSize} ${fontFamily}`,
  );
  return lines.map(({ words, left, right, top, bottom }) => {
    const y = (top + bottom + above - under) / 2 + shift.y; // the line on which the letters stand
    return write(words.join(" "), right - left, { x: `${left + shift.x}`, y: `${y}`, ...named });
  });
}

/**
 * @param {string} text
 * @param {number} width that of the page
 * @param {Record<string, string>} attributes
 */
function write(text, width, attributes) {
  const made = svg("text", attributes, document.createTextNode(text));
  keepWidth(made, width);
  return made;
}

/**
 * @param {Element} text
 * @param {number} width in the font of the page
 */
function keepWidth(text, width) {
  if (width === 0) return; // an empty text, and a text of no width is an error of SVG
  text.setAttribute("textLength", `${width}`);
  text.setAttribute("lengthAdjust", "spacingAndGlyphs");
}

/**
 * A title on as many lines as its width needs.
 * @param {string} text
 * @param {number} width
 * @param {string} font
 */
function breakLines(text, width, font) {
  /** @type {string[]} */
  const lines = [];
  for (const word of text.split(" ")) {
    const longer = `${lines.at(-1)} ${word}`;
    if (lines.length === 0 || measure(longer, font).width > width) lines.push(word);
    else lines[lines.length - 1] = longer;
  }
  return lines;
}

/**
 * @param {string} text
 * @param {string} font
 */
function measure(text, font) {
  const pen = /** @type {CanvasRenderingContext2D} */ (document.createElement("canvas").getContext("2d"));
  pen.font = font;
  return pen.measureText(text);
}
