/* The place of the names of a chart: on several lines when they are long, and never one over the other. */

/** @typedef {(text: string, weight?: number) => number} Measure the width of a text, in pixels */

/**
 * The lines of a name, none wider than `most`. It is cut after a space, a hyphen or a slash, else inside a word.
 * @param {string} name
 * @param {number} most
 * @param {Measure} measure
 * @returns {string[]}
 */
export function wrapName(name, most, measure) {
  const lines = [""];
  for (const word of name.match(/[^\s/-]*[\s/-]|[^\s/-]+$/g) ?? []) {
    const longer = lines[lines.length - 1] + word;
    if (measure(longer.trimEnd()) <= most) {
      lines[lines.length - 1] = longer;
      continue;
    }
    if (lines[lines.length - 1]) lines.push("");
    for (const sign of word) {
      if (measure(lines[lines.length - 1] + sign.trimEnd()) > most) lines.push("");
      lines[lines.length - 1] += sign;
    }
  }
  return lines.map((line) => line.trim());
}

/**
 * The middle of each block, as near as it can be to the place that it wants, with no two that touch and none outside
 * 0 to `height`. The blocks keep the order of the places that they want.
 * @param {{ wanted: number, height: number }[]} blocks their heights are at most `height` together
 * @param {number} height
 * @returns {number[]}
 */
export function spreadBlocks(blocks, height) {
  const order = blocks.map((_, index) => index).sort((a, b) => blocks[a].wanted - blocks[b].wanted || a - b);
  /** @type {{ members: number[], top: number, height: number, tops: number }[]} */
  const groups = [];
  for (const index of order) {
    const block = blocks[index];
    let group = { members: [index], top: 0, height: block.height, tops: block.wanted - block.height / 2 };
    group.top = keepInside(group.tops, group.height, height);
    let before = groups.at(-1);
    while (before && before.top + before.height > group.top) {
      groups.pop();
      // `tops`: the sum of the tops that the members want for their group.
      const tops = before.tops + group.tops - before.height * group.members.length;
      const members = [...before.members, ...group.members];
      group = { members, top: 0, height: before.height + group.height, tops };
      group.top = keepInside(tops / members.length, group.height, height);
      before = groups.at(-1);
    }
    groups.push(group);
  }
  /** @type {number[]} */
  const middles = [];
  for (const { members, top } of groups) {
    let y = top;
    for (const index of members) {
      middles[index] = y + blocks[index].height / 2;
      y += blocks[index].height;
    }
  }
  return middles;
}

/**
 * @param {number} top
 * @param {number} size
 * @param {number} height
 */
function keepInside(top, size, height) {
  return Math.max(0, Math.min(top, height - size));
}
