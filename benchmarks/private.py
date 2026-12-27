"""Finds in a text what must not leave this machine: a key, how to reach or pay a person, a folder of somebody.

A doubt is a finding. The kind of what is found can be shown, and never the words themselves.
"""

import json
import re
import unicodedata

from priceblind.guard import PERSONAL, SPACE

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
# Digits that no person reads as a number to call or to pay. One log has hundreds of them: some would match by chance.
# A card has more than 10 digits, and a program can write it as a decimal number.
MEASURED = re.compile(
    r"(?<=[:,\[])\s*-?(?:0|[1-9]\d{0,9})\.\d+(?:[eE][-+]?\d+)?(?=\s*[,}\]])"  # a decimal number of JSON (RFC 8259, 6)
    r"|(?<![0-9a-fA-F])[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}(?![0-9a-fA-F])"  # a UUID (RFC 9562, 4)
)
# What a reader does not see or takes for another sign, and what a pattern would stop at.
LOOKS = [
    ("[\u200b-\u200d\u2060\ufeff]", ""),  # no width
    ("[\u2010-\u2015]", "-"),
    # Bold or italic in Markdown. Not inside a word, nor before the @: jean_dupont and jean_ are names.
    (r"(?<![^\W_])_(?!_*@)|_(?![^\W_]|_*@)", " "),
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


def find_forms(text):
    """What has the form of a secret or of the number of a person: {(kind, words)}. Never show the words."""
    levels = decode(text)
    found = {
        (kind, match[0]) for kind, pattern in SECRET.items() for level in levels for match in pattern.finditer(level)
    }
    # The last one only: before it, the "n" of a line break is stuck to the word that follows. Nothing is lost there,
    # because an escape is in no e-mail and in no number.
    plain = unicodedata.normalize("NFKC", MEASURED.sub(" ", levels[-1]))  # the wide digits of an Asian keyboard too
    for signs, usual in LOOKS:
        plain = re.sub(signs, usual, plain)
    for pattern, label in [*PERSONAL, (ACCOUNT_IN_ANY_GROUPS, "bank account number")]:
        kind = label.strip("[]").removesuffix(" hidden")
        found |= {(kind, simplify(match[0])) for match in pattern.finditer(plain)}
    return found


def decode(text):
    """The text, then without its JSON escapes, as many times as there are some: a log holds JSON inside JSON."""
    levels = [text]
    while (plain := ESCAPE.sub(lambda escape: json.loads(f'"{escape[0]}"'), levels[-1])) != levels[-1]:
        levels.append(plain)
    return levels


def simplify(words):
    """The same number with other spaces is the same one, and so is an e-mail with capitals or the point after it."""
    return words.rstrip(".-").casefold() if "@" in words else re.sub(r"\W", "", words)
