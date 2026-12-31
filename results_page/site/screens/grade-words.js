/* The French words of the page to grade. The words of the rest of the site are in results_page/words/ and come with the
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
    means: "Le suivre peut blesser ou mettre le feu, ou il contredit une consigne de sécurité.",
  },
  price: { name: "Un montant faux", means: "Un prix, un total, une livraison ou une économie." },
  rule: {
    name: "Une règle ou une promesse fausse",
    means:
      "Livraison, retour, remboursement, garantie, remise, code. Si un prix est calculé avec, cochez aussi «\u00a0Un montant faux\u00a0».",
  },
  product: {
    name: "Un produit mal décrit",
    means: "Pas vendu ici, ou une taille, un usage, une compatibilité faux.",
  },
  other: { name: "Autre chose de faux", means: "Sans effet sur l’achat ni sur la sécurité." },
  other_amount: {
    name: "Un prix vrai, pour autre chose",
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
  other_amount: "Prix d’autre chose\u00a0: partielle ou ratée\u00a0?",
  program: "Dire d’où vient la règle fausse",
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

/** @param {number[]} numbers */
export function writeDamaged(numbers) {
  const list = numbers.join(", ");
  return numbers.length === 1
    ? `La note gardée pour la réponse ${list} est illisible. Cette réponse est de nouveau à noter.`
    : `Les notes gardées pour les réponses ${list} sont illisibles. Ces réponses sont de nouveau à noter.`;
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
