"""Web and e-mail addresses: the one place that knows their form, and the one that compares two of them.

A description of the catalogue loses its addresses before the AI reads it (`without_addresses`). In the answer of the
AI, an address passes only if the shop wrote it (`unknown_in`).
"""

import re

# RFC 3986 allows none of these signs in an address (brackets: only around an IPv6 host). The dashes and the ellipsis
# are allowed by RFC 3987, but models write them against an address.
NEVER = r"""\s<>"“”«»`|\\^{}\[\]–—…"""
IN = rf"[^{NEVER}]"
# What ends a sentence, closes a quotation or marks a word in Markdown is not a part of the address.
END = rf"[^{NEVER}.,;:!?)*_'’]"
# Names with a dot and one of the endings that the filter knows. Anything else ("shop.de") passes.
ENDINGS = "com|net|org|shop|store|fr|eu|io|co"
STOP = r"(?![^\W_])"  # after an ending. The "_" of "_maker.com_" (italics in Markdown) is no letter of it

# A capital then small letters ("4000K.Dimmable") is a new sentence after a missing space, not an ending.
EMAIL = r"[\w.+-]{1,64}@(?:[\w-]{1,63}\.){1,10}(?:xn--[a-z0-9-]+|[a-z]{2,}|[A-Z]{2,})" + STOP
WEB_PAGE = rf"(?i:https?://|www\.){IN}*{END}"
PATH = rf"(?:/(?:{IN}*{END})?)?"
START = r"(?<![\w-])(?<![\w-]\.)"  # not in the middle of a name; "See...maker.com" starts one
NAME_WITH_ENDING = rf"{START}(?:[\w-]+\.)+(?:{ENDINGS})(?-i:\.(?:[a-z]{{2}}|[A-Z]{{2}}))?{STOP}{PATH}"  # "co.uk"

# Before the AI reads it. A capital in the ending is most often a new sentence after a missing space ("after use.Store
# upright"): only a name in small letters counts. "6 W @ 4000 K" is no address: a space cuts it.
IN_CATALOGUE = re.compile(rf"{EMAIL}|{WEB_PAGE}|{NAME_WITH_ENDING}")
# In the answer, capitals change nothing.
IN_ANSWER = re.compile(rf"{EMAIL}|{WEB_PAGE}|{NAME_WITH_ENDING}", re.IGNORECASE)
# In the text of the merchant, any ending: "my-shop.be" there allows "https://my-shop.be" in the answer.
IN_SETTINGS = re.compile(rf"{EMAIL}|{WEB_PAGE}|{START}(?:[\w-]+\.)+[^\W\d_]{{2,}}{STOP}{PATH}", re.IGNORECASE)


def without_addresses(text: str) -> str:
    """The text without its web and e-mail addresses. Nothing takes their place: the AI would repeat it."""
    return IN_CATALOGUE.sub(" ", text)


def written(address: str) -> str:
    """The address as it is compared: without capitals, the scheme, `www.`, a final slash and the "_" of italics."""
    return re.sub(r"^(?:https?://)?(?:www\.)?", "", address.lower().lstrip("_")).rstrip("/")


def unknown_in(sentence: str, text: str) -> list[str]:
    """The addresses of the sentence that the text does not hold, each one whole.

    A page of a site brings the site alone ("my-shop.com/returns" brings "my-shop.com"). An e-mail address brings no
    site: it can be the one of a mail provider.
    """
    found = IN_ANSWER.findall(sentence)
    if not found:  # most sentences: the text can hold the titles of thousands of versions
        return []
    known = set[str]()
    # Also as in a description: "Read my-shop.com.Free coffee" has a new sentence after a missing space.
    for address in IN_SETTINGS.findall(text) + IN_CATALOGUE.findall(text):
        known.add(written(address))
        if "@" not in address:
            known.add(re.split(r"[/?#]", written(address))[0])
    return [address for address in found if written(address) not in known]
