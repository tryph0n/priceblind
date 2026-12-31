"""The language of a question: English, French, or not clear."""

import re
import unicodedata

# Usual words of a question to a shop. In doubt, a word is in neither list: "not clear" keeps the language of the
# question before, or of the shop.
# English: no word that French uses often too ("on", "or", "me", "comment"), alone or in a borrowed phrase (made in
# France, mug to go, best of), nor "the", which is "thé" without its accent. A word that a third language has does
# no harm there, because the AI then answers in English.
# French: no word that English product names use (aux cable, sous vide). No word that English, Italian, Spanish,
# Portuguese, German, Dutch or Danish uses often, or French lines would come with an answer in English. So neither "le",
# "les", "ce", "sur", "ou", "quel" and "quelle", nor "du", "des", "je", "pas" and "et".
WORDS = {
    "en": set(
        "this that these those it its is are was do does did can could will would should have has be there "  # noqa: SIM905 (a list would take a hundred lines)
        "i you we they my your our what which who where when why how much many any some not than "
        "at from with without under between want need show find looking cheap cheaper cheapest price "
        "deliver delivery shipping please thanks thank yes help tell recommend choose more another something anything "
        "gift available warranty return returns refund".split()
    ),
    "fr": set(
        "une cet cette ces cela ça celui est sont suis êtes etes avez avoir ont nous vous ils elle elles "  # noqa: SIM905
        "mon votre notre quels quelles lequel laquelle lesquels lesquelles où quand combien pourquoi quoi "
        "peut peux puis pouvez faut fait faire veux voudrais cherche avec sans dans très aussi mieux moins "
        "cher chère prix livrez livrer livraison bonjour bonsoir merci oui "
        "autre autres deux frais choisir acheter".split()
    ),
}
# J'ai, qu'il, jusqu'à. Not l', d', c', m', n', s' and t': Italian has them (M'interessa), and brands (L'Oréal, S'well).
ELISIONS = {"j", "qu", "jusqu"}
HYPHENATED = re.compile(r"[^\W_]+(?:[-\u2010\u2011][^\W_]+)+")  # U+2010 and U+2011: the hyphens of a pasted text


def language_of(question: str, names: str = "") -> str | None:
    """Count the usual words of each language.

    A part of a word with hyphens counts in French only: "avez-vous" is French, but French borrows "i-Size", "post-it"
    and "must-have".

    Args:
        question: The words of the customer.
        names: The titles of the products that the question names. Their words tell the language of the catalogue, not
            the one of the customer: "Is the Moulin des Alpes quiet?" is in English.

    Returns:
        "en" or "fr", or None when no language has more words than the other: "OK?", or only the name of a product.
    """
    ignored = set(split(names))
    question = unicodedata.normalize("NFC", question)
    words = [word for word in split(question) if word not in ignored]
    alone = [word for word in split(HYPHENATED.sub(" ", question)) if word not in ignored]
    english = sum(word in WORDS["en"] for word, _ in alone)
    french = sum(word in WORDS["fr"] or (is_cut and word in ELISIONS) for word, is_cut in words)
    if english == french:
        return None
    return "en" if english > french else "fr"


def split(text: str) -> list[tuple[str, bool]]:
    """Each word, and whether an apostrophe joins it to the next one: "J'ai" gives ("j", True) and ("ai", False)."""
    found = re.findall(r"([^\W_]+)(['’](?=[^\W_]))?", unicodedata.normalize("NFC", text).lower())
    return [(word, bool(apostrophe)) for word, apostrophe in found]
