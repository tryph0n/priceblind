/* The French words of the way out of the page to grade: the text to copy, and the file. Same marks as grade-words.js. */

/** @typedef {{ copy: string, file: string, refused: string }} Names the words that say whose grades they are */

/** @type {Names} */
export const MINE = {
  copy: "Copier mes notes",
  file: "Enregistrer un fichier",
  refused:
    "Le navigateur refuse la copie. Le texte est là, sélectionné\u00a0: copiez-le à la main, ou enregistrez un fichier.",
};

/** Those of the answers that were on the page before. */
export const FORMER = {
  title: "Vos notes d’avant",
  why: "De nouvelles réponses sont arrivées. Vos notes sur celles d’avant sont toujours là\u00a0: copiez-les si vous ne les avez pas envoyées.",
  copy: "Copier les notes d’avant",
  file: "Les enregistrer dans un fichier",
  refused: MINE.refused,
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

/** @param {number} graded */
export function writeSaved(graded) {
  return `Fichier enregistré\u00a0: ${nameNotes(graded)}. Joignez-le à la conversation où l’on vous a demandé de noter.`;
}
