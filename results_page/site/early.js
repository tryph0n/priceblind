/* Runs before main.js, which waits for all the modules of the opening. For a link that already shows something, it asks
 * at once for what its tab shows, and for the chart library in Explore: they are the longest to load. index.html names the
 * modules of this file first, so that it waits for no other one.
 */

import { prepareLibrary } from "./parts/library.js";
import { loadTab } from "./screens/tab-content.js";
import { findShownTab } from "./state/state.js";

const shown = findShownTab(location.hash);
if (shown) loadTab(shown);
if (shown === "explore") prepareLibrary();
