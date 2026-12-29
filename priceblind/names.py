"""The names of the products in a sentence of the AI: the one place that compares a name with a reference.

The customer never sees "[P2]": he reads a name, above the card of the product P2. Only a full title is a name here. A
comparison that is not exact would remove good sentences ("the Steel Mill" for "Steel Mill hand grinder").
"""

import re
from collections import defaultdict
from collections.abc import Mapping, Set

from priceblind.catalog import denying_words, important_words
from priceblind.clauses import NEGATION, NEXT_CLAUSE

CITED = re.compile(r"\bP\d+\b")  # a reference, with or without its brackets
# "**Old drill** [P1]", "Old drill (reference P1)". A comma ends the part of the sentence on this name.
BEFORE_ITS_REFERENCE = re.compile(r"(?:[^\w,;]|_)*(?:(?:reference|référence) \[?)?", re.IGNORECASE)
CITED_TOGETHER = re.compile(r"P\d+\b(?:(?:\W|_)+(?:(?:and|et) \[?)?P\d+\b)*")  # "P1] [P2", "P1, P2", "P1 and P2"
WORD = re.compile(r"[^\W_]")
NEW_PART = re.compile(rf"[,:(–—]|{NEXT_CLAUSE.pattern}", re.IGNORECASE)


def read_as(title: str) -> re.Pattern[str]:
    """The same words, with any space, capital or apostrophe. Not the start of a longer figure: "Pan 1" in "Pan 1.5"."""
    words = re.sub("['’]", "['’]", r"\s+".join(map(re.escape, title.split())))
    return re.compile(rf"(?<![^\W_]){words}(?![^\W_]|[.,]\d)", re.IGNORECASE)


class Names:
    """The titles that the AI read, each with the references of its products.

    A title of one word ("Drill") is left out: it is a common word too. Two products can have the same title.
    """

    def __init__(self, titles: Mapping[str, str]) -> None:
        """titles: {"P1": "Old drill"}"""
        owners = defaultdict[str, set[str]](set)
        for reference, title in titles.items():
            if len(title.split()) > 1:
                owners[" ".join(title.lower().split())].add(reference)
        self.words = {reference: {*important_words(title)} for reference, title in titles.items()}
        # The longest first: "Insulated steel French press 1 L" is not the "French press 1 L".
        self.owners = [(read_as(title), owners[title]) for title in sorted(owners, key=len, reverse=True)]

    def find(self, sentence: str) -> tuple[list[tuple[int, set[str]]], str]:
        """Where each name ends, with its references, and the sentence with an "x" for each sign of these names."""
        found: list[tuple[int, set[str]]] = []
        for pattern, references in self.owners:
            found += [(match.end(), references) for match in pattern.finditer(sentence)]
            sentence = pattern.sub(lambda match: "x" * len(match[0]), sentence)
        return found, sentence

    def named_in(self, sentence: str) -> set[str]:
        """The references of all the products that the sentence names."""
        return set[str]().union(*(references for _, references in self.find(sentence)[0]))

    def is_mixed_up(self, sentence: str, references: Set[str]) -> bool:
        """The sentence gives the name of a product and the reference of another.

        Read just after a name, or when there is one of each and the reference starts or ends the sentence. Elsewhere a
        good sentence can give a short name: "It takes the Tamper 51 mm [P2], not the 58 mm one [P13]." So can the end
        of a sentence, in a part of its own: see `has_its_own_part`.
        """
        found, others = self.find(sentence)
        for end, owners in found:
            gap = BEFORE_ITS_REFERENCE.match(others, end)
            together = CITED_TOGETHER.match(others, gap.end()) if gap else None
            beside = {*CITED.findall(together[0])} & references if together else set[str]()
            if beside and not beside & owners:
                return True
        cited = [match for match in CITED.finditer(others) if match[0] in references]
        if len({frozenset(owners) for _, owners in found}) != 1 or len({match[0] for match in cited}) != 1:
            return False
        end, owners = found[-1]
        reference = cited[0][0]
        if reference in owners:
            return False
        if not WORD.search(others[: cited[0].start()]):
            return True
        is_last = not WORD.search(others[cited[-1].end() :])
        return is_last and not self.has_its_own_part(reference, others[end : cited[-1].start()], owners)

    def has_its_own_part(self, reference: str, after_name: str, owners: Set[str]) -> bool:
        """After the name, a new part of the sentence speaks of the product of the reference, under a short name.

        after_name: the text between the name and the reference, as in "The Steel Mill hand grinder is sold out, but we
        have the Pocket Mill [P1]." The part needs a word of the title of P1 that the title of the name does not have.
        A part that denies proves nothing: "Dark chocolate 100 g is vegan, and has no nuts [P2]", with P2 a nut
        chocolate, is about the dark one.
        """
        new_part = NEW_PART.search(after_name)
        if not new_part:
            return False
        part = after_name[new_part.end() :]
        named = set[str]().union(*(self.words[owner] for owner in owners))
        own_words = self.words.get(reference, set[str]()) - named
        return not own_words.isdisjoint(important_words(part)) and not NEGATION.search(part) and not denying_words(part)
