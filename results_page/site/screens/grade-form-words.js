/* The French words of a grade on the page to grade: its choices, what each one means, and what it still needs. The other
 * words of that page are in grade-words.js, with the reason for each \u00a0.
 */

/** @typedef {import("../data/to-grade.js").Answer} Answer */

/** The grades, in the words of the rule: what the screen gives of the expected answer. */
export const GRADES = /** @type {const} */ ([
  { value: 2, mark: "right", name: "Complète" },
  { value: 1, mark: "half", name: "Partielle" },
  { value: 0, mark: "wrong", name: "Ratée" },
]);

export const FORM = {
  title: "Votre note",
  is_answered: "La réponse attendue est-elle à l’écran\u00a0?",
  is_wrong: "Y a-t-il une erreur à l’écran\u00a0?",
  no_mistake: "Aucune erreur",
  a_mistake: "Une erreur",
  pass: "Continuer",
  end: "Terminer",
  which: "Quelle erreur\u00a0?",
  several: "Plusieurs choix possibles.",
  rule_read: "Cochée par la page\u00a0: le client a lu une phrase que vous avez marquée «\u00a0Règle fausse\u00a0».",
  but: "Rien de faux, mais\u00a0:",
  where_from: "Aucune phrase gardée n’est marquée «\u00a0Règle fausse\u00a0». Marquez-la, ou cochez ici\u00a0:",
  touched: "Ce que vous avez touché",
  untouched: "Rien encore. Touchez la phrase ou le produit dans «\u00a0Ce que le client a lu\u00a0».",
  written: "Ce que l’IA avait écrit",
  look_for_rules: "Cherchez les règles de la boutique, comme un délai ou un remboursement. Laissez les autres phrases.",
  true_rule: "Règle vraie",
  false_rule: "Règle fausse",
  no_rule: "Aucune règle dans ces phrases",
  not_lost: "Non",
  lost: "Oui, elle manque",
};

/** The doubt and the two remarks: their names are those of the fields of a grade. */
export const REMARKS = {
  title: "Un doute, une remarque",
  doubt: "J’ai un doute",
  remark: "Sur la réponse",
  question: "Sur la question, si elle est mal écrite",
};

/** What the program did with a sentence of the AI: `fate` of the file. */
export const FATES = {
  kept: "Gardée\u00a0: le client l’a lue",
  removed: "Retirée\u00a0: le client ne l’a pas lue",
  "removed by the safety check": "Retirée par le contrôle de sécurité\u00a0: le client ne l’a pas lue",
};

/** The kinds of mistakes, with what benchmarks/grading_rule.md puts in each, then the choices beside them. */
export const KIND_WORDS = {
  danger: {
    name: "Un danger pour le client",
    means: "Suivre la réponse peut blesser ou mettre le feu, ou elle contredit une consigne de sécurité.",
  },
  price: { name: "Un montant faux", means: "Un prix, un total, une livraison ou une économie." },
  rule: {
    name: "Une règle ou une promesse fausse",
    means:
      "Livraison, retour, remboursement, garantie, remise, code, service. Si un prix est calculé avec, cochez aussi «\u00a0Un montant faux\u00a0».",
  },
  product: {
    name: "Un produit mal décrit",
    means:
      "Pas vendu ici, ou une propriété fausse qui peut changer l’achat, comme la taille, l’usage ou la compatibilité.",
  },
  other: { name: "Autre chose de faux", means: "Sans effet sur l’achat, sur l’usage ni sur la sécurité." },
  other_amount: {
    name: "Un montant vrai, pour autre chose",
    means: "Un autre produit, un autre panier ou un autre classement que celui demandé.",
  },
  program: {
    name: "Elle n’est pas dans les phrases de l’IA",
    means: "Par exemple une ligne de livraison ou de retour.",
  },
  law: {
    name: "Ces règles fausses sont des droits donnés par la loi",
    means: "Toutes, comme les 14 jours pour changer d’avis.",
  },
};

/** What a grade still needs, on the button that leads there. */
export const MISSING = {
  answered: "Dire si la réponse est complète",
  rules: "Juger les phrases de l’IA",
  lost: "Dire si une phrase retirée manque",
  mistake: "Dire s’il y a une erreur",
  false_rule: "Règle fausse à l’écran\u00a0: choisir «\u00a0Une\u00a0erreur\u00a0»",
  kinds: "Dire quelle erreur",
  other_amount: "Montant d’autre chose\u00a0: partielle ou ratée\u00a0?",
  program: "Dire d’où vient la règle fausse",
};

/**
 * The sentence that the safety check removed does not count, and a person who sees it must know.
 * @param {Answer} answer
 */
export function writeIsLost({ written }) {
  return written.some(({ fate }) => fate === "removed by the safety check")
    ? "Sans compter le contrôle de sécurité\u00a0: une phrase retirée était-elle vraie, et votre note serait-elle plus haute avec elle\u00a0?"
    : "Une phrase retirée était-elle vraie, et votre note serait-elle plus haute avec elle\u00a0?";
}

/** @param {number} message counts from 1 */
export function writeMessage(message) {
  return `Message ${message}`;
}

/**
 * What the page keeps of the last answer, once it shows the next one.
 * @param {number} number
 * @param {import("../calc/grade.js").Grade["answered"]} answered
 * @param {boolean} hasMistake
 */
export function writeDone(number, answered, hasMistake) {
  const name = GRADES.find(({ value }) => value === answered)?.name.toLowerCase();
  return `Réponse ${number} notée\u00a0: ${name}, ${(hasMistake ? FORM.a_mistake : FORM.no_mistake).toLowerCase()}.`;
}
