/* The French words of the page to grade, but for those of a grade itself, in grade-form-words.js. The words of the rest of the site are in results_page/words/ and come with the
 * data of the results, which this page must not ask for. A space before ":", "?", "!", ";" and a unit, and those inside
 * « », do not break: they are written \u00a0 here, so that a person who changes a text sees them.
 */

/** @typedef {import("../data/to-grade.js").Answer} Answer */

const TITLE = "Noter les réponses, priceblind";

export const READ = {
  invented: "Réponses inventées",
  invented_why: "Elles servent à essayer la page.",
  read: "Ce que le client a lu",
  customer: "Le client\u00a0:",
  unanswered: "Le client, sans réponse\u00a0:",
  empty: "Aucune réponse.",
  expected: "Réponse attendue",
  peek: "Attendu\u00a0:",
  touch: "Touchez la phrase ou le produit qui a l’erreur.",
};

/** What the page tells the person above an answer. */
export const NOTICES = {
  start:
    "Comparez la réponse attendue avec ce que le client a lu. Puis deux gestes\u00a0: la note, et s’il y a une erreur.",
  kept: "Vos notes restent dans ce navigateur.",
  out: "Ce numéro n’est pas dans la liste. Voici la réponse à noter.",
  refused: "Ce navigateur ne garde pas vos notes. Elles disparaissent quand la page se ferme.",
  alone: "Ouvrir la page seule (nouvel onglet)",
  end: "La flèche de gauche les montre à nouveau.",
  marked: "Avec un doute ou une remarque",
  unkept: "notes non gardées",
};

export const NUMBERS = { see: "Voir les numéros", close: "Fermer", go_to: "Aller au numéro", go: "Aller" };

/** The answers that the arrows go through, `WAYS` of calc/way.js, and the names that the arrows then have. */
export const WAY_WORDS = {
  title: "Les flèches passent par",
  all: { name: "Toutes", before: "Réponse précédente", after: "Réponse suivante" },
  left: {
    name: "Seulement celles à noter",
    before: "Réponse précédente à noter",
    after: "Réponse suivante à noter",
  },
  marked: {
    name: "Seulement avec un doute ou une remarque",
    before: "Réponse précédente avec un doute ou une remarque",
    after: "Réponse suivante avec un doute ou une remarque",
  },
};

/** The setting of the keyboard, and what each key does: `findControl` of calc/keys.js. */
export const KEYS = {
  name: "Noter au clavier",
  list: [
    { keys: ["C", "P", "R"], means: "complète, partielle, ratée" },
    { keys: ["A", "U"], means: "aucune erreur, une erreur" },
    { keys: ["1", "…", "6"], means: "quelle erreur" },
    { keys: ["Entrée"], means: "continuer" },
    { keys: ["←", "→"], means: "réponse d’avant, d’après" },
    { keys: ["N"], means: "aller à un numéro" },
  ],
};

/** What the list of the numbers says of an answer: `findState` of calc/way.js. */
export const STATES = { graded: "notée", begun: "à finir", left: "à noter" };

/** What the page says when it has no answer to show. */
export const PROBLEMS = {
  absent: { title: "Rien à noter", text: "Il n’y a pas de réponse à noter ici.", again: "Regarder à nouveau" },
  missing: {
    title: "Les réponses ne sont pas arrivées",
    text: "Vérifiez votre connexion, puis essayez encore. Vos notes ne changent pas.",
    again: "Essayer encore",
  },
  unreadable: {
    title: "Le fichier des réponses est abîmé",
    text: "Il est peut-être arrivé en partie seulement. Vos notes ne changent pas.",
    again: "Essayer encore",
  },
  mismatch: {
    title: "La page et ses réponses ne vont pas ensemble",
    text: "Une version plus récente de la page est sans doute en ligne. Vos notes ne changent pas.",
    again: "Recharger la page",
  },
};

/** @param {string} shop the name of its folder */
export function nameShop(shop) {
  return shop.replaceAll("_", " ");
}

/**
 * The title of the window. null: the end.
 * @param {number | null} number
 * @param {number} total
 */
export function writeTitle(number, total) {
  return number === null ? TITLE : `Noter la réponse ${number} sur ${total}, priceblind`;
}

/** @param {number} total */
export function writeEnd(total) {
  return `Les ${total} réponses sont notées`;
}

/** @param {number} total */
export function writeAll(total) {
  return `Les ${total} réponses`;
}

/**
 * @param {number} first
 * @param {number} last
 */
export function writeRange(first, last) {
  return `Un numéro de ${first} à ${last}.`;
}

/** @param {number} total */
export function writeTotal(total) {
  return `sur ${total}`;
}

/** @param {number} left */
export function writeLeft(left) {
  return left === 0 ? "tout est noté" : `${left} à noter`;
}

/**
 * How many answers are left, and in their place what the arrows go through when it is not all of them.
 * @param {import("../calc/way.js").Way} way
 * @param {number} left
 * @param {number} marked
 */
export function writeWay(way, left, marked) {
  if (way === "marked") return `seulement ${marked} avec doute ou remarque`;
  return way === "left" ? `seulement ${left} à noter` : writeLeft(left);
}

/** @param {number} number */
export function writeNumber(number) {
  return `Réponse ${number}. `;
}

/** @param {Answer} answer */
export function writeConversation({ messages }) {
  return `Une conversation de ${messages.length} messages`;
}

/** @param {number[]} numbers */
export function writeDamaged(numbers) {
  const list = numbers.join(", ");
  return numbers.length === 1
    ? `La note gardée pour la réponse ${list} est illisible. Cette réponse est de nouveau à noter.`
    : `Les notes gardées pour les réponses ${list} sont illisibles. Ces réponses sont de nouveau à noter.`;
}

/**
 * What a key did, for a screen reader.
 * @param {string} name
 * @param {boolean} isOn
 */
export function writePressed(name, isOn) {
  return `${name}\u00a0: ${isOn ? "oui" : "non"}.`;
}

/** @param {number} number */
export function writeCorrect(number) {
  return `Corriger la ${number}`;
}

/**
 * What a screen reader is told when an answer opens.
 * @param {number} number
 * @param {number} total
 */
export function writeOpened(number, total) {
  return `Réponse ${number} sur ${total}.`;
}
