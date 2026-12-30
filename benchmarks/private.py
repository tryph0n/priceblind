"""Finds in a text what must not leave this machine: a key, how to reach or pay a person, a folder of somebody.

A doubt is a finding. The kind of what is found can be shown, and never the words themselves.
"""

import bisect
import json
import re
import unicodedata

from priceblind.guard import PERSONAL, SPACE
from priceblind.visible import INVISIBLE

ESCAPE = re.compile(r'\\(?:u[0-9a-fA-F]{4}|["\\/bfnrt])')  # https://www.rfc-editor.org/rfc/rfc8259#section-7
# How the keys of each service begin. The length is not asked, because a service changes it. The beginnings are those of
# the rules of Gitleaks (github.com/gitleaks/gitleaks, config/gitleaks.toml) and, for xai- and gsk_, of the detectors of
# TruffleHog (github.com/trufflesecurity/trufflehog). A key of Mistral has no known beginning: only its value finds it.
KEY = r"""(?<![a-zA-Z])(?:
    sk-[\w-]{16}                                           # OpenAI, Anthropic, OpenRouter, DeepSeek
    | (?:xai-|gsk_|pplx-|hf_|api_org_)[a-zA-Z0-9_]{16}     # xAI, Groq, Perplexity, Hugging Face
    | (?:gh[oprsu]_|github_pat_|glpat-)[\w-]{16}           # GitHub, GitLab
    | [sr]k_(?:live|prod|test)_\w{10}                      # Stripe
    | xox[a-z]-[\w-]{10}                                   # Slack
    | (?:A3T[A-Z0-9]|AKIA|ASIA|ABIA|ACCA)[A-Z2-7]{16}      # Amazon
    | AIza[\w-]{35}                                        # Google
    | eyJ[\w-]{8,}\.eyJ[\w-]{8,}\.                         # a signed token: https://www.rfc-editor.org/rfc/rfc7519
    | -----BEGIN[ ][A-Z ]*PRIVATE[ ]KEY                    # https://www.rfc-editor.org/rfc/rfc7468#section-10
)"""
HEADER = r"""(?ix)
    \b(?:authorization|x-api-key)\b[\\"']*\s*[:=,]\s*(?:b?[\\"'])*\w\S*   # in a message, in JSON, in a Python error
    | \bbearer\s+[\w.~+/-]{8,}   # https://www.rfc-editor.org/rfc/rfc6750#section-2.1
"""
ACCOUNT = r"/(?:accounts?|organizations?|projects|subscriptions|tenants)/(?=[\w-]*\d)[\w-]{8,}"
FOLDER = r"""(?x)
    (?<![\w.-])(?:/mnt)?(?:/[a-z])?/(?:home|Users|root|tmp|var/tmp|var/folders|private/tmp|private/var)/[\w.-]+
    | \b[a-zA-Z]:\\(?:Users|Temp|Windows\\Temp)\\[^\\\s]+
"""
SECRET = {
    "a known form of a key": re.compile(KEY, re.VERBOSE),
    "the value of an Authorization header": re.compile(HEADER),
    "an account number in an address": re.compile(ACCOUNT, re.IGNORECASE),
    "a path of a home or temporary folder": re.compile(FOLDER),
}
# The guard knows an IBAN in one block or in groups of four only, because it must not hide a title. Here a doubt is a
# finding, so any groups count: "NL20 INGB 0001234567". Capital letters only: with small ones, the random names that
# Inspect gives would match too. The second form is an account without the letters of an IBAN: 23 digits in France.
ACCOUNT_IN_ANY_GROUPS = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]){11,30}\b|\b\d{20,34}\b")
# What the evaluation tool and the program write in a log by themselves. A number that lies inside one of these is no
# finding: a log has thousands of them, and some have the form of a card or of a phone number by chance. Nothing else is
# left out, whatever holds it: an e-mail, a key, an IBAN with its letters. Each form is as narrow as what is really
# written, because more digits than that are the number of somebody.
OF_THE_TOOL = re.compile(
    # A duration or a price, as a decimal number of JSON (RFC 8259, 6). A double keeps 17 digits (IEEE 754), and
    # pydantic, which writes the log, puts four zeros at most before them. The number is taken only after the name of a
    # field, so a number in free text is never a duration. Ten digits before the point at most: a card can be written
    # "4111...1.0".
    r'(?<=":)\s*-?(?:0\.0{0,4}|(?!(?:\.?[0-9]){18})[1-9][0-9]{0,9}\.)[0-9]{1,17}'
    r"(?:[eE][-+]?[0-9]{1,3})?(?=\s*[,}\]])"
    # When a warning was written, in milliseconds: 13 digits, so 4 after the point. In its own field only.
    r'|(?<="created":)\s*1[0-9]{12}\.[0-9]{1,4}(?=\s*,\s*"filename"\s*:\s*")'
    # A UUID (RFC 9562, 4).
    r"|(?<![0-9a-fA-F])[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}(?![0-9a-fA-F])"
    # The hash of a text, of a file or of a commit. No number lies inside: its digits are not a whole word. It is here
    # for a number that is stuck to it, see find_forms. One of digits only does not count: it can be an account. About
    # four in a million look like an IBAN in small letters: a finding too, which only keeps a series on this machine.
    r"|(?<![0-9a-zA-Z])(?=[0-9]*[a-f])[0-9a-f]{32,64}(?![0-9a-zA-Z])"
)
# What the program and Inspect AI know of the machine that asked is under this name. None: a public copy says nothing.
MACHINE = re.compile(r'"deployment"\s*:\s*(?!\s|null)', re.IGNORECASE)
# What a reader does not see or takes for another sign, and what a pattern would stop at.
LOOKS = [
    (INVISIBLE, ""),
    ("[\u2010-\u2015]", "-"),
    # Bold or italic in Markdown. Not inside a word, nor before the @: jean_dupont and jean_ are names.
    # All those in a row at once ("++"): one by one, 200,000 of them took eight seconds.
    (r"(?<!_)(?!(?<=\w)_[^\W_])_++(?!@)", lambda row: " " * len(row[0])),
    (SPACE, " "),
]


def search(text, values, public=frozenset()):
    """The kinds of what this text holds and must not.

    values: what is searched as it is, with its kind: {value: kind}. public: from `find_forms` of a text that everybody
    can read already. A value is never public, and no form of SECRET is: some match only the beginning of a key, so an
    example in a public text would hide a real key that begins in the same way.
    """
    levels = decode(text)
    kinds = {kind for value, kind in values.items() if any(value in level for level in levels)}
    return kinds | {kind for kind, words in find_forms(text) if kind in SECRET or (kind, words) not in public}


def names_machine(text):
    """Does this JSON describe the machine that asked, at any depth, also in a text that holds JSON itself?

    The text is searched and not what a parser gives: of two fields with one name, a parser keeps the last only.
    """
    return any(MACHINE.search(level) for level in decode(text))


def find_forms(text):
    """What has the form of a secret or of the number of a person: {(kind, words)}. Never show the words."""
    levels = decode(text)
    found = {
        (kind, match[0]) for kind, pattern in SECRET.items() for level in levels for match in pattern.finditer(level)
    }
    # The last one only: before it, the "n" of a line break is stuck to the word that follows. Nothing is lost there,
    # because an escape is in no e-mail and in no number.
    whole = levels[-1]
    # Then with each form of the tool on its own line, and a space for each "_" and each sign that shows nothing: a
    # number can be stuck to a word by one of them, and the patterns look for whole words. The first reading finds what
    # holds such a sign, or what goes over the end of a form.
    apart = re.sub(f"_|{INVISIBLE}", " ", whole)
    return found | find_personal(whole) | find_personal(OF_THE_TOOL.sub(r"\n\g<0>\n", apart))


def find_personal(text):
    """The e-mails and the numbers of a person in this text, but for the numbers inside a form of the tool."""
    plain = unicodedata.normalize("NFKC", text)  # the wide digits of an Asian keyboard too
    for signs, usual in LOOKS:
        plain = re.sub(signs, usual, plain)
    # The tool writes its forms with the usual signs: what gets such a form only here is not from the tool.
    written = {words.strip() for words in OF_THE_TOOL.findall(text)}
    spans = [match.span() for match in OF_THE_TOOL.finditer(plain) if match[0].strip() in written]
    found = set()
    for pattern, label in [*PERSONAL, (ACCOUNT_IN_ANY_GROUPS, "bank account number")]:
        kind, place = label.strip("[]").removesuffix(" hidden"), 0
        while match := pattern.search(plain, place):
            words = simplify(match[0])
            if words.isdecimal() and is_inside(match, spans):
                place = match.start() + 1  # and not its end: a number that begins inside can go on after the form
            else:
                place = match.end()
                found.add((kind, words))
    return found


def is_inside(match, spans):
    """Is the whole match in one of these spans? They are in their order, and none covers a part of another."""
    before = bisect.bisect(spans, match.start(), key=lambda span: span[0])
    return before > 0 and match.end() <= spans[before - 1][1]


def decode(text):
    """The text, then without its JSON escapes, as many times as there are some: a log holds JSON inside JSON."""
    levels = [text]
    while (plain := ESCAPE.sub(lambda escape: json.loads(f'"{escape[0]}"'), levels[-1])) != levels[-1]:
        levels.append(plain)
    return levels


def simplify(words):
    """The same number with other spaces is the same one, and so is an e-mail with capitals or the point after it."""
    return words.rstrip(".-").casefold() if "@" in words else re.sub(r"\W", "", words)
