/* The French words of the way out of the page to grade: the text to copy, and the file. Same marks as grade-words.js. */

/**
 * The words that say whose grades they are. `begun` tells of the answers that the copy does not have.
 * @typedef {{ copy: string, file: string, refused: string, begun: (numbers: number[]) => string }} Names
 */

const LIST = new Intl.ListFormat("fr");

/** @type {Names} */
export const MINE = {
  copy: "Copier mes notes",
  file: "Enregistrer un fichier",
  refused:
    "Le navigateur refuse la copie. Le texte est là, sélectionné\u00a0: copiez-le à la main, ou enregistrez un fichier.",
  begun: (numbers) =>
    numbers.length === 1
      ? `Finissez la réponse ${numbers[0]}\u00a0: commencée mais pas finie, elle n’est pas dans la copie.`
      : `Finissez les réponses ${LIST.format(numbers.map(String))}\u00a0: commencées mais pas finies, elles ne sont pas dans la copie.`,
};

/** Those of the answers that were on the page before: nobody can finish them any more. */
export const FORMER = {
  title: "Vos notes d’avant",
  why: "De nouvelles réponses sont arrivées. Vos notes sur celles d’avant sont toujours là\u00a0: copiez-les si vous ne les avez pas envoyées.",
  copy: "Copier les notes d’avant",
  file: "Les enregistrer dans un fichier",
  refused: MINE.refused,
  /** @param {number[]} numbers */
  begun: (numbers) =>
    numbers.length === 1
      ? `La réponse ${numbers[0]}, commencée mais pas finie, n’est pas dans la copie.`
      : `Les réponses ${LIST.format(numbers.map(String))}, commencées mais pas finies, ne sont pas dans la copie.`,
};

export const SEND = {
  title: "Mes notes",
  copy_now: "Copier mes notes maintenant",
  end: "Copiez vos notes, puis collez le texte dans la conversation où l’on vous a demandé de noter.",
  nothing: "Rien à copier pour l’instant.",
  same: "Déjà copiées. Vous pouvez recommencer.",
  changed: "Des notes ont changé depuis la dernière copie.",
  text: "Texte de vos notes",
};

/** @param {number} graded the answers that have a whole grade. The others can still have a remark */
function nameNotes(graded) {
  if (graded === 0) return "vos remarques";
  return graded === 1 ? "1 note" : `${graded} notes`;
}

/**
 * @param {number} graded
 * @param {number} total
 */
export function writeToCopy(graded, total) {
  return graded === 0
    ? "Pas encore copiées\u00a0: vos remarques."
    : `Pas encore copiées\u00a0: ${graded} sur ${total}.`;
}

/** @param {number} graded */
export function writeCopied(graded) {
  return `Copié\u00a0: ${nameNotes(graded)}. Collez le texte dans la conversation où l’on vous a demandé de noter.`;
}

/** @param {number} count the grades that were damaged where the browser keeps them */
export function writeUnreadable(count) {
  return count === 1 ? "Une autre est illisible." : `${count} autres sont illisibles.`;
}

/** @param {number} count those of a former set of which none can be copied */
export function writeAllUnreadable(count) {
  return count === 1
    ? "De nouvelles réponses sont arrivées. Votre note sur une réponse d’avant est illisible\u00a0: elle ne peut pas être copiée."
    : `De nouvelles réponses sont arrivées. Vos ${count} notes sur celles d’avant sont illisibles\u00a0: elles ne peuvent pas être copiées.`;
}

/** @param {number} graded */
export function writeSaved(graded) {
  return `Fichier enregistré\u00a0: ${nameNotes(graded)}. Joignez-le à la conversation où l’on vous a demandé de noter.`;
}
