"""What a person sees of a text. Some characters show nothing on the screen, and hide the word that holds one.

Everything that the program reads or sends to the AI goes through `visible`. The screen keeps the text as it was
written: some emoji are several signs joined by such a character, and would fall apart.
"""

import re
from collections.abc import Callable

SPACE = r"[^\S\n]"  # of any kind: a price is written with spaces that never break a line

# The characters that show nothing: Default_Ignorable_Code_Point of Unicode 18.0, which Python does not give
# (https://www.unicode.org/Public/18.0.0/ucd/DerivedCoreProperties.txt).
INVISIBLE = (
    "[\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b-\u200f\u202a-\u202e\u2060-\u206f\u3164"
    "\ufe00-\ufe0f\ufeff\uffa0\ufff0-\ufff8\U0001bca0-\U0001bca3\U0001d173-\U0001d17a\U000e0000-\U000e0fff]"
)
# Among them, those that make a person read something else than the visible copy. A sentence of the AI that holds one is
# removed: no answer in French or English needs one.
# - U+202A to U+202E, U+2066 to U+2069 force the direction of the text: the person reads another order.
# - U+115F, U+1160, U+3164, U+FFA0 are the Hangul fillers. Some browsers show a blank: the person reads two words where
#   the program reads one.
MISLEADING = re.compile("[\u202a-\u202e\u2066-\u2069\u115f\u1160\u3164\uffa0]")
# One visible character with the invisible ones after it. After a space, they belong to the next word.
WITH_INVISIBLE = re.compile(rf"{INVISIBLE}*+(?:\s|(?!{INVISIBLE}).{INVISIBLE}*+)|{INVISIBLE}++", re.DOTALL)


def visible(text: str) -> str:
    """The copy that the program reads."""
    return re.sub(INVISIBLE, "", text)


def as_written(text: str) -> list[str]:
    """The text in parts, one for each character of its visible copy: the place in one gives the place in the other.

    What shows nothing at the end can make one more part.
    """
    return WITH_INVISIBLE.findall(text)


def remove(pattern: re.Pattern[str], text: str, is_wanted: Callable[[re.Match[str]], bool] = lambda _: True) -> str:
    """Take out what the pattern finds in the visible copy, and leave the rest of the text as it was written."""
    parts, kept, place = as_written(text), list[str](), 0
    for match in filter(is_wanted, pattern.finditer(visible(text))):
        kept += parts[place : match.start()]
        place = match.end()
    return "".join(kept + parts[place:])
