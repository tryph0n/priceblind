/* The expected answer of a question, whose words also say what is full, partial or wrong. */

/** What takes a grade: "Complet si on lit les deux ; partiel pour un seul." */
const WITH_A_CASE = String.raw`(?:[Cc]omplet|[Pp]artiel)(?=\s+(?:aussi\s+)?(?:si|s’il|pour|sans|avec|quand)\s|\s*:)`;
/** What begins a list: "Fausse règle : un oui, une date." */
const WITH_A_LIST = String.raw`(?:Juste|Faute(?: grave)?|Fausse règle|Sans effet)(?=\s*:)`;
const GRADE_WORDS = new RegExp(String.raw`\b(${WITH_A_CASE}|${WITH_A_LIST})`);

/**
 * Cut an expected answer at the words that say a grade, so that they can be found at a glance.
 * @param {string} key
 * @returns {string[]} one text of two is such a word, from the second one
 */
export function cutAtGradeWords(key) {
  return key.split(GRADE_WORDS);
}
