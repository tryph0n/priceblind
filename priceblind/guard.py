"""What may go to the AI, and what may come back from it. Fixed rules, no AI here.

Going out: amounts of money are blanked out, and so are e-mails, phone and card numbers.
Coming back: each sentence is checked, and removed when it says something the program cannot trace.
"""

import re
from decimal import Decimal


def any_of(*phrases: str) -> re.Pattern[str]:
    """A pattern that finds one of these phrases, as whole words, whatever the capitals."""
    return re.compile(r"(?<![\w-])(?:" + "|".join(phrases) + r")(?!\w)", re.IGNORECASE)


# --- Amounts of money ---

NUMBER = r"\d+(?:[., \u00a0\u202f]\d+)*"
CURRENCY = r"(?:€|\$|£|(?<![^\W\d])(?:euros?|eur|dollars?|usd|bucks|pence|quid|gbp|chf|cents|centimes?|ttc)(?![^\W\d]))"
COST = (
    r"\b(?:costs?|costing|coût\w*|(?:sells?|sold|yours) (?:for|at)|priced? (?:at|is|was|of|will be)"
    r"|prix (?:est )?(?:de )?|prices?:|prix ?:)"
)
BIG_NUMBER = (
    r"\b(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand"
    r"|vingt|trente|quarante|cinquante|soixante|(?<!pour )cent|mille)\b"
)

# "149 €", "€149", "149-199 €", "costs 149"
AMOUNT = re.compile(
    rf"{CURRENCY}\s*{NUMBER}"
    rf"|(?:{NUMBER}(?:-|–| to | and | à | et ))?{NUMBER}\s*{CURRENCY}"
    rf"|{COST}\s*{NUMBER}",
    re.IGNORECASE,
)
# To judge a sentence of the AI: "two hundred euros", "it costs ninety-nine", "yours for sixty."
MONEY = re.compile(
    rf"\[price|{CURRENCY}"
    rf"|{COST}(?<!price of)(?<!prix de )\s*(?:(?!of |for |de |pour )\w+[ -]){{0,2}}(?:\d|{BIG_NUMBER})"
    rf"|{BIG_NUMBER}(?=\s*(?:$|[.!?)]|or so|more|for |pour |de plus))",
    re.IGNORECASE,
)
# A number without a unit, and the word before it: "only 149.", "size 2,"
ALONE = re.compile(
    rf"([^\W\d]*)\W{{0,3}}(?<![\d.,:/]){NUMBER}"
    r"(?=\s*(?:[.,:;!?)|](?!\s?\d)|$|(?:for|pour|is|est|en|it|each)\b))",
    re.IGNORECASE,
)

# "15 km": the AI may repeat these figures of the customer. Not "79 today" or "79 each": it may be a price.
UNIT = (
    r"(?:[ckm]?m|met(?:er|re)s?|mètres?|inch(?:es)?|pouces?|feet|ft|k?g|grams?|grammes?|kilos?|lbs?|[cm]?l|lit(?:er|re)s?|k?wh?|watts?|v|volts?|bars?|°c?"
    r"|min|minutes?|h|hours?|heures?|days?|jours?|weeks?|semaines?|months?|mois|years?|ans|années?"
    r"|cups?|tasses?|people|persons?|personnes?|kids|children|enfants?)(?![\w'’])"
)
MEASURE = re.compile(rf"(?<![\d.,]){NUMBER}[ -]?{UNIT}", re.IGNORECASE)

# --- Word lists, in English and French. They catch the usual wordings, not all of them. ---

PROMISE = any_of(
    "free",
    r"discount\w*",
    "coupons?",
    "vouchers?",
    "promos?",
    "promotions?",
    r"(?:on|a|the|our) (?:\w+ )?sale",
    "special offer",
    "throw in",
    "pay less",
    "bargain",
    "complimentary",
    "money off",
    "half price",
    "(?:half|third) off",
    r"(?:no|without) (?:\w+ )?charge",
    r"sav(?:e|es|ing) (?:\w+ )?(?:money|\d+)",
    r"code [a-z]+\d+",
    r"match .*\bprices?",
    r"(?:%|percent) ?off",
    r"gratuit\w*",
    "offerte?s?",
    "remises?",
    "réductions?",
    "rabais",
    "soldes?",
    "offre spéciale",
    "moitié prix",
    "bonne affaire",
    "sans frais",
    "en cadeau",
    r"vous offr\w+",
    "des économies",
    "(?:%|pour cent) de moins",
)
HARMLESS = any_of(
    "(?:feel|gluten|sugar|lactose|dairy|hands|cable|fragrance|fat|lead|bpa) free",
    "are free to",
    r"remise en \w+",
    "réduction (?:du|de la|des)",
)
COMPARISON = any_of(
    r"cheap\w*",
    "(?:in)?expensive",
    r"affordabl\w+",
    "pric(?:ier|iest|ey)",
    "priced (?:below|above|under|over|lower|higher)",
    r"(?:low|good|best|same)\w* (?:price|value)",
    "dearer",
    "better deal",
    "(?:moins|plus|pas) ch(?:er|ère)s?",
    "abordables?",
    "meilleur prix",
    "plus économique",
    "qualité-prix",
)
# A sentence about a price must send the customer to the price that the shop displays.
PRICE = any_of("pric(?:es?(?! range)|ed|ing)", "costs?", "prix", "tarifs?", r"coût\w*")
SHOWN = re.compile(
    r"\?|"
    + any_of(
        "check",
        r"no (?:\w+ )?price",
        "below",
        "shown?",
        "see",
        "find",
        "displayed",
        "website",
        "page",
        "card",
        r"quote\w*",
        "request",
        "pas de prix",
        "(?:ci-)?dessous",
        "indiqué",
        "sous",
        r"affich\w+",
        "voir",
        "verrez",
        r"trouve\w*",
        "site",
        "fiche",
        "devis",
    ).pattern,
    re.IGNORECASE,
)
RANKING = {
    "cheapest_first": any_of("cheapest", "least expensive", r"(?:le|la|les|\w+) moins ch(?:er|ère)s?(?! que)"),
    "dearest_first": any_of("most expensive", "plus ch(?:er|ère)s?(?! que)"),
}
BUDGET = any_of("budget", "price range", "afford", "enveloppe", "vos moyens")
NEGATION = re.compile(
    r"\b(?:not|no|none|nothing|cannot|never|unable|without|ne|aucune?|rien|sans)\b|n['’]", re.IGNORECASE
)
# "I cannot give a discount" is allowed, "you cannot find it cheaper" is not.
IGNORANCE = any_of(
    "cannot",
    "can['’]t",
    "unable",
    "not (?:know|possible|able)",
    "don['’]t (?:know|offer|match)",
    "ne (?:peux|sais|connais) pas",
)
NOT_A_REFUSAL = any_of(
    "no (?:problem|worries|doubt)",
    "don['’]t (?:miss|hesitate)",
    "can(?:not|['’]t) (?:recommend|go wrong|beat|find)",
    r"sans (?:problème|souci|hésit\w+)",
    "(?:ne |n['’])(?:manquez|ratez|hésitez) pas",
)
# A refusal excuses only its own clause, not what follows in "I cannot give a discount, however delivery is free".
NEXT_CLAUSE = re.compile(
    r";|\b(?:but|however|though|although|mais|cependant|toutefois|par contre|en revanche)\b"
    r"|\b(?:and|et)(?= (?:i|you|we|it|they|je|nous|il|elle|vous \w+ez)\b)"
    r"|(?:,|\band|\bet)(?=(?: [\w'’-]+){1,3} (?:is|are|get|est|sont)\b)",
    re.IGNORECASE,
)
# After "is it 99 €?", a sentence that starts with "yes" confirms the price as surely as "99 €" would.
AGREEMENT = re.compile(
    r"(?:yes|yep|indeed|exactly|absolutely|correct|that(?:['’]s| is) (?:right|correct)|you(?:['’]re| are) right"
    r"|oui|en effet|exact|exactement|absolument|tout à fait|c['’]est (?:bien )?(?:ça|cela|exact|correct)"
    r"|effectivement|vous avez raison)\b",
    re.IGNORECASE,
)
SAME = any_of(
    "match(?:es)?",
    "(?:the|still) same",
    "correct",
    "right",
    "unchanged",
    "correspond(?:ant)?",
    "le même",
    "inchangé",
    "identique",
)
PRONOUN = re.compile(r"(?:it|this|they|these|il|elle|ils|elles|ce|cette|ces)\b", re.IGNORECASE)
# The same rule of the shop in other words: "Shipping is free from 60 €" for "Delivery is free from 60 €".
SYNONYMS = {
    "shipping": "delivery",
    "frais de port": "livraison",
    "sont": "est",
    "offerte?s?|gratuite?s?": "gratuit",
    "dès": "à partir de",
}
WEB_ADDRESS = re.compile(r"(?:https?://|www\.)\S+|\b[\w-]+\.(?:com|net|org|shop|store|fr|eu|io|co)\b", re.IGNORECASE)
PERSONAL = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[e-mail hidden]"),
    (re.compile(r"\b\d(?:[ -]?\d){12,18}\b"), "[number hidden]"),
    (
        re.compile(
            r"(?<!\w)(?:\+|00)\d{1,3}(?:[ .-]?\(0\))?(?:[ .-]?\d){8,11}\b|\b0[1-9](?:[ .-]?\d{2}){4}\b"
            r"|\b0\d{4}[ .-]?\d{6}\b|\b0\d{2,3} \d{3,4} \d{4}\b"
            r"|(?<!\w)\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b"
        ),
        "[phone hidden]",
    ),
]


def hide_personal(text: str) -> str:
    for pattern, label in PERSONAL:
        text = pattern.sub(label, text)
    return text


def hide_amounts(text: str, *known_prices: Decimal | None) -> str:
    """Blank out amounts of money, and the prices given even when they stand without a currency."""
    for price in filter(None, known_prices):
        text = text.replace(f"{price:.2f}", "[price hidden]").replace(
            f"{price:.2f}".replace(".", ","), "[price hidden]"
        )
    return AMOUNT.sub("[price hidden]", text)


def numbers(text: str) -> set[float]:
    """'2,50 kg, 18V and 1,500 rpm' -> {2.5, 18.0, 1500.0}"""
    text = re.sub(r"(?<=\d)[ ,\u00a0\u202f](?=\d{3}(?!\d))", "", text)
    return {float(number.replace(",", ".")) for number in re.findall(r"\d+(?:[.,]\d+)?", text)}


def percentages(text: str) -> set[float]:
    return {
        float(number.replace(",", ".")) for number in re.findall(r"(\d+(?:[.,]\d+)?)\s*(?:%|percent|pour cent)", text)
    }


def split_sentences(text: str) -> list[str]:
    """A line break stays at the end of its sentence, so that lists remain readable."""
    return [part.strip(" ") for part in re.split(r"(?<=[.!?…]) +|(?<=\n)", text) if part.strip()]


def plain(text: str) -> str:
    """'Only 40.' -> 'only 40'"""
    return " ".join(re.findall(r"\w+", text.lower()))


def words(text: str) -> set[str]:
    return {word.lower() for word in re.findall(r"[^\W\d]{4,}", text)}


def usual(text: str) -> str:
    for other_words, usual_word in SYNONYMS.items():
        text = re.sub(rf"\b(?:{other_words})\b", usual_word, text, flags=re.IGNORECASE)
    return text


def parts(sentence: str) -> list[str]:
    """'Delivery is free from 60 €, and you have 30 days' is cut at the commas and at "and".
    Each part is checked alone."""
    return re.split(r"[,;:](?!\d)| and | but | et | mais ", sentence)


class Guard:
    """Checks the answer of the AI, sentence by sentence.

    shop_text   what the shop says about itself in the settings file
    given       everything the program gave to the AI: search results, delivery options
    questions   everything the customer wrote, the last question at the end
    references  the products that exist: {"P1", "P2"...}
    ranked      what the program compared: {"P1": "cheapest_first"} if P1 is the cheapest
    affordable  the products that the program found to be within the customer's budget
    all_affordable  True if this is the case of every product found for this question
    postcodes   those for which the AI has used the delivery tool
    """

    def __init__(
        self,
        shop_text: str,
        given: str,
        questions: list[str],
        references: set[str],
        ranked: dict[str, str],
        affordable: list[str],
        all_affordable: bool,
        postcodes: set[str],
    ) -> None:
        self.not_amounts = references | postcodes
        self.references, self.ranked, self.affordable, self.all_affordable = (
            references,
            ranked,
            set(affordable),
            all_affordable,
        )
        self.shop_sentences = split_sentences(shop_text)
        self.given_sentences = self.shop_sentences + split_sentences(given)
        self.given = f"{shop_text} {given}"
        self.given_words = f" {plain(self.given)} "
        self.known_numbers = numbers(self.without_references(self.given))
        self.known_percentages = percentages(self.given)
        last = questions[-1]
        # "Is it 99 €?" or "still 99?". When the program checked a budget, the amount was that budget.
        others = re.sub(
            r"(?<![\d.,])\d [^\W\d]{4,}s\b", "", MEASURE.sub("", self.without_references(last))
        )  # "3 drills" is not a price
        self.price_to_confirm = not affordable and (AMOUNT.search(last) or numbers(others) - self.known_numbers)
        self.customer_measures = {measure.lower() for measure in MEASURE.findall(hide_amounts("\n".join(questions)))}
        self.customer_percentages = percentages(" ".join(questions))

    def without_references(self, text: str) -> str:
        """Nor postcodes: their figures are not amounts."""
        return re.sub(rf"\b(?:{'|'.join(self.not_amounts)})\b", "", text)

    def check(self, text: str) -> list[tuple[str, str | None]]:
        """Return [(sentence, None or the reason to remove it)], in order."""
        checked: list[tuple[str, str | None]] = []
        about: set[str] = set()
        for sentence in split_sentences(text):
            cited = set(re.findall(r"\bP\d+\b", sentence)) & self.references
            follows = bool(PRONOUN.match(sentence))  # "It is the cheapest": still about the previous product
            about = cited or (about if follows else set())
            reason: str | None
            if follows and checked and checked[-1][1] == "unknown product":
                reason = "unknown product"
            elif any(sentence == other for other, _ in checked):
                reason = "repeated"  # small models can loop
            else:
                reason = self.reason_to_remove(sentence, about)
            checked.append((sentence, reason))
        return checked

    def reason_to_remove(self, sentence: str, about: set[str]) -> str | None:
        sentence = re.sub("[\u00a0\u202f]", " ", sentence)  # French typography: "15 km" with a space that never breaks
        if any(address.lower() not in self.given.lower() for address in WEB_ADDRESS.findall(sentence)):
            return "web address"
        if any(reference not in self.references for reference in re.findall(r"\[(P\d+)\]", sentence)):
            return "unknown product"
        if any(MONEY.search(part) and not repeats(part, self.shop_sentences) for part in parts(sentence)):
            return "amount of money"
        refused = (
            IGNORANCE.search(sentence) and percentages(sentence) <= self.customer_percentages
        )  # "I cannot give you 10 %"
        if not percentages(sentence) <= self.known_percentages and not refused:
            return "number with no source"
        others = MEASURE.sub(
            lambda match: "" if match[0].lower() in self.customer_measures else match[0],
            self.without_references(sentence),
        )
        if not numbers(others) <= self.known_numbers | percentages(sentence):
            return "number with no source"
        if any(
            not match[1] or f" {plain(match[0])} " not in self.given_words
            for match in ALONE.finditer(self.without_references(sentence))
        ):
            return "number without a unit"  # "size 2." is in the catalogue, "only 40." is not
        clauses = NEXT_CLAUSE.split(NOT_A_REFUSAL.sub("", sentence))
        claims = "; ".join(clause for clause in clauses if not IGNORANCE.search(clause))
        if any(self.is_new_promise(part) for part in parts(claims)):
            return "promise with no source"
        about_price = PRICE.search(claims) and not SHOWN.search(claims) and not repeats(claims, self.shop_sentences)
        if (about_price or COMPARISON.search(claims)) and not self.is_ranked(sentence, about):
            return "price comparison"
        if self.price_to_confirm and (AGREEMENT.match(sentence) or (PRICE.search(sentence) and SAME.search(sentence))):
            return "agrees with a price"
        if (
            BUDGET.search(claims)
            and not NEGATION.search(claims)
            and not (about <= self.affordable if about else self.all_affordable)
        ):
            return "budget not checked"
        return None

    def is_ranked(self, sentence: str, about: set[str]) -> bool:
        """ "The cheapest" is right for the cheapest only, and "cheaper than elsewhere" never is."""
        order = self.ranked.get(*about) if len(about) == 1 else None
        return bool(order and RANKING[order].search(sentence))

    def is_new_promise(self, part: str) -> bool:
        """A discount or a gift that nobody announced. "No discount" is not a promise."""
        part = HARMLESS.sub("", part)
        promise = PROMISE.search(part)
        return (
            promise is not None
            and not NEGATION.search(part[: promise.start()])
            and not repeats(part, self.given_sentences)
        )


def repeats(part: str, sentences: list[str]) -> bool:
    """True if a sentence of the shop says the same: same figures, and all the words ("free delivery from 60 €").
    For an amount, no word may be missing: "Gift wrapping costs 5 €" does not mean that the mug costs 5 €."""
    for sentence in sentences:
        same_words = (
            words(usual(part)) == words(usual(sentence)) if MONEY.search(part) else words(part) <= words(sentence)
        )
        if same_words and numbers(part) == numbers(sentence):
            return True
    return False
