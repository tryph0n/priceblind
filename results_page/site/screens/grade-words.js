/* The French words of the page to grade. The words of the rest of the site are in results_page/words/ and come with the
 * data of the results, which this page must not ask for. A space before ":", "?", "!", ";" and a unit, and those inside
 * « », do not break: they are written \u00a0 here, so that a person who changes a text sees them.
 */

/** @typedef {import("../data/to-grade.js").Answer} Answer */

export const TITLE = "Noter les réponses, priceblind";

export const READ = {
  invented: "Réponses inventées",
  invented_why: "Elles servent à essayer la page.",
  read: "Ce que le client a lu",
  customer: "Le client\u00a0:",
  unanswered: "Le client, sans réponse\u00a0:",
  empty: "Aucune réponse.",
  expected: "Réponse attendue",
  peek: "Attendu\u00a0:",
  before: "Réponse précédente",
  after: "Réponse suivante",
  out: "Ce numéro n’est pas dans la liste. Voici la réponse à noter.",
};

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
 * The title of the window.
 * @param {number} number
 * @param {number} total
 */
export function writeTitle(number, total) {
  return `Noter la réponse ${number} sur ${total}, priceblind`;
}

/** @param {number} total */
export function writeTotal(total) {
  return `sur ${total}`;
}

/** @param {number} left */
export function writeLeft(left) {
  return left === 0 ? "tout est noté" : `${left} à noter`;
}

/** @param {number} number */
export function writeNumber(number) {
  return `Réponse ${number}. `;
}

/** @param {Answer} answer */
export function writeConversation({ messages }) {
  return `Une conversation de ${messages.length} messages`;
}
