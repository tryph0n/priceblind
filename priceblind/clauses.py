"""The parts of a sentence of the AI: where the next clause starts, and the words that deny."""

import re

NEGATION = re.compile(
    r"\b(?:not|no|none|nothing|cannot|never|unable|without|ne|aucune?|rien|sans)\b|n['’]", re.IGNORECASE
)
# "I do not know the price, however this one is cheap": what is true of a clause is not true of the next one.
NEXT_CLAUSE = re.compile(
    r";|\b(?:but|however|though|although|mais|cependant|toutefois|par contre|en revanche)\b"
    r"|\b(?:and|et|so|donc)(?= (?:i|you|we|it|they|je|nous|il|elle|vous \w+ez)\b)"
    r"|(?:,|\band|\bet)(?=(?: [\w'’-]+){1,3} (?:is|are|get|est|sont)\b)",
    re.IGNORECASE,
)
