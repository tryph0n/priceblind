/* The one state of the page, for now the tab, and the one place that changes it: the address (#explore) gives it. */

/**
 * Calls `onChange({ tab })` now, and each time that the address changes. An unknown name gives the first tab.
 * @param {string[]} names
 * @param {(state: { tab: string }) => void} onChange
 */
export function start(names, onChange) {
  const sync = () => {
    const name = location.hash.replace(/^#\/?/, "");
    onChange({ tab: names.includes(name) ? name : names[0] });
  };
  addEventListener("hashchange", sync);
  sync();
}
