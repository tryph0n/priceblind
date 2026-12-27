"""What may go to the AI, and what may come back from it. Fixed rules, no AI here.

Going out: amounts of money are blanked out, and so are e-mails, phone, card and bank account numbers.
Coming back: each sentence is checked, and removed when it says something the program cannot trace.
"""

import re
import unicodedata
from collections.abc import Set
from decimal import Decimal


def any_of(*phrases: str) -> re.Pattern[str]:
    """A pattern that finds one of these phrases, as whole words, whatever the capitals."""
    return re.compile(r"(?<![\w-])(?:" + "|".join(phrases) + r")(?!\w)", re.IGNORECASE)


# --- Amounts of money ---

SPACE = r"[^\S\n]"  # of any kind: a price is written with spaces that never break a line
NUMBER = rf"\d+(?:(?:[.,]|{SPACE})\d+)*"
CURRENCY = r"(?:€|\$|£|(?<![^\W\d])(?:euros?|eur|dollars?|usd|bucks|pence|quid|gbp|chf|cents|centimes?|ttc)(?![^\W\d]))"
COST = (
    r"\b(?:costs?|costing|coût\w*|(?:sells?|sold|yours) (?:for|at)|priced? (?:at|is|was|of|will be)"
    r"|prix (?:est )?(?:de )?|prices?:|prix ?:)"
)
SMALL_NUMBER = (
    r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen"
    r"|une?|deux|trois|quatre|cinq|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize)"
)
BIG_NUMBER = (
    r"\b(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand"
    r"|vingt|trente|quarante|cinquante|soixante|(?<!pour )(?<!per )cent|mille)"
    rf"(?:-\w+| {SMALL_NUMBER})*\b"
)

# "149 €", "€149", "149-199 €", "costs 149"
AMOUNT = re.compile(
    rf"{CURRENCY}\s*{NUMBER}"
    rf"|(?:{NUMBER}(?:-|–| to | and | à | et ))?{NUMBER}\s*{CURRENCY}"
    rf"|{COST}\s*{NUMBER}",
    re.IGNORECASE,
)
# To judge a sentence of the AI: "two hundred euros", "it costs ninety-nine", "around sixty, I think"
MONEY = re.compile(
    rf"\[price|{CURRENCY}"
    rf"|{COST}(?<!price of)(?<!prix de )\s*(?:(?!of |for |de |pour )\w+[ -]){{0,2}}(?:\d|{BIG_NUMBER})"
    rf"|{BIG_NUMBER}(?=\s*(?:$|[.,;:!?…)–—]|(?:pounds|and|et|but|mais)\b|or so|more|for |pour (?!cent)|de plus))",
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
    r"(?:[ckm]?m[²³23]?|met(?:er|re)s?|mètres?|inch(?:es)?|pouces?|feet|ft|k?g|grams?|grammes?|kilos?|lbs?|[cm]?l|lit(?:er|re)s?|k?wh?|watts?|v|volts?|bars?|°c?"
    r"|min|minutes?|h|hours?|heures?|days?|jours?|weeks?|semaines?|months?|mois|years?|ans|années?"
    r"|cups?|tasses?|people|persons?|personnes?|kids|children|enfants?)(?![\w'’])"
)
MEASURE = re.compile(rf"(?<![\d.,]){NUMBER}[ -]?{UNIT}", re.IGNORECASE)

# --- Word lists, in English and French. They catch the usual wordings, not all of them. ---

DISCOUNT = any_of(
    r"discount\w*",
    "coupons?",
    "vouchers?",
    "promos?",
    "promotions?",
    r"(?:on|a|the|our) (?:\w+ )?sale",
    "(?:any|special) (?:offers?|deals?)",
    "pay less",
    "money off",
    "half price",
    "(?:half|third) off",
    r"code [a-z]+\d+",
    r"match .*\bprices?",
    r"price[- ]match\w*",
    r"(?:m['’]|vous |nous )align(?:er|ez|ons)",  # on the price of another shop
    r"(?:\d+ ?)?(?:%|per ?cent|pour cent) ?(?:off|de moins)",
    r"remises?(?! en \w)",
    r"(?:réduction|(?:une|des|de|code) reduction)s?(?! (?:active|d[eu]|des)\b(?! \d))",  # not "réduction du bruit"
    "rabais",
    "soldes?",
    "offres? sp[ée]ciales?",
    "moitié prix",
)
PROMISE = any_of(
    DISCOUNT.pattern,
    r"(?<!gluten )(?<!sugar )(?<!lactose )(?<!bpa )(?<!hands )(?<!feel )(?<!are )free",
    r"(?:is|are) free(?! to)",
    "throw in",
    "bargain",
    "complimentary",
    r"(?:no|without) (?:\w+ )?charge",
    r"sav(?:e|es|ing) (?:\w+ )?(?:money|\d+)",
    r"gratuit\w*",
    "offerte?s?",
    "bonne affaire",
    "sans frais",
    "en cadeau",
    r"vous offr\w+",
    "des économies",
)
POSTCODE = r"post(?:al)?[ -]?codes?|zip[ -]?codes?|your zip(?=\?)|codes? posta(?:l|ux)"
# The rules of the shop. The AI states none, as it states no price: the program shows the line that the shop wrote.
SUBJECTS = {
    "delivery": any_of(
        r"(?<!return )(?:deliver\w*|ship(?:s|p\w+)?|postage)|dispatch\w*|couriers?|carriers? do you use|your carriers?"
        r"|livr(?:ais|abl|er|ez|on|é)\w*|(?:est|on|vous) livre|livre partout"  # not "livre": a book is not a delivery
        rf"|frais de port|expedi\w+|desserv\w+|transporteurs?|{POSTCODE}"
    ),
    "returns": any_of(
        r"return\w*|(?:non-)?refund\w*|exchang(?:e[sd]?|eable|ing)|swap|money back|change (?:my|your) mind"
        r"|(?:send|bring|take) (?:[\w-]+ ){1,4}back|withdraw(?:al)?|retractation|retracter"
        r"|retour\w*|(?:non-)?rembours\w*|echang(?!eur)\w+|renvo(?:yer|yez|i)|repren(?:dre|ez|ons)|reprise?s?"
        r"|rendre (?:la|le|les|un|une|mon|ma|cet|cette)|l(?:e|a|es) rendre|chang\w* d['’]avis"
    ),
    "warranty": any_of(
        r"warrant\w*|guarantee\w*|breaks?|broken?|stops? working|faulty|defect\w*"
        r"|garanti\w*|en panne|casse|defectueu\w+|sav"
    ),
    "discount": DISCOUNT,
}
AFTER_THE_SALE = {"returns", "warranty"}
# These name the delivery only in a text that does not speak of a return: "30 days after you receive the parcel".
PARCEL = any_of(r"arriv\w+|parcels?|receive|envois?|envoyez|colis|rece(?:voir|vrez|vez)|recois")
# These words can also state a fact on a product: "it delivers 2.6 kW", "livrée avec une housse", "retour de scène".
OF_A_PRODUCT = any_of(
    r"deliver(?:s|ed)?|arriv\w+|receive|returns?(?= to its)|swap|breaks?|broken"
    r"|livrée?s?|recevoir|(?<=date de )retour|retours?(?= de | en stock)|reprise?s?|l[ae] rendre|en panne|casse"
)
# What tells a rule from such a fact: a rule has a time, a place or a person.
TIME = re.compile(
    r"\b(?:(?<!nice )(?<!good )(?<!great )\w*days?|weeks?|weekends?|months?|years?"
    r"|(?:24|48|72) ?h(?:ours|eures)?|over ?night|tomorrow|tonight|soon"
    r"|morning|noon|for life|jours?|semaines?|mois|ans?|années?|demain|aujourd['’]hui|bientôt"
    r"|(?:lun|mar|mercre|jeu|vendre|same)dis?|dimanches?|matin|midi|soir|à vie)\b",
    re.IGNORECASE,
)
# "Quel délai ?" is about the delivery, or about what was asked before. Not "délai de paiement", "délai pour annuler",
# but "un délai de trois jours" states a time.
PERIOD = any_of(rf"delais?(?:(?! d| pour (?!l[ae]s? )(?-i:[a-z]))|(?=.*{TIME.pattern}))")
# After a question on delivery, these two are not on delivery. Any other question that names no subject is taken as one:
# to lose an honest "yes" is a smaller fault than to let a false one through.
ON_THE_ASSISTANT = any_of(r"(?:ro)?bot|an ai|une ia|humans?|humains?|conseiller")
# "Thanks, bye", not "Thanks, and to Corsica?" nor "Merci, 20200".
THANKS = re.compile(r"[^?\d]*\b(?:thanks?|merci|(?:good)?bye|au revoir)\b[^?\d]*", re.IGNORECASE)
PLACE_OR_PERSON = any_of(
    r"we|us|our|(?:to|at) your?|you (?:can|will|may|get|have|are)|nous|notre|nos|vous|votre|vos"
    r"|shops?|stores?|customers?|orders?|parcels?|items?|boutique|magasin|clients?|commandes?|colis|articles?"
    r"|home|door|everywhere|anywhere|abroad|worldwide|domicile|relais|partout|accept\w*"
    r"|(?:to|in|into|before|à|en|au|aux|vers|dans|avant) (?:the )?(?-i:[A-ZÀ-Þ])\w*"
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
# The program compared the products of this shop only, and each one alone with the budget.
ELSEWHERE = any_of(
    "(?:market|world|country|marché|monde|pays)",
    "(?:in|de|en) (?:the uk|europe|france)",
    "d['’]europe",
    "anywhere",
    "elsewhere",
    "you (?:can|will|could) (?:ever )?(?:find|get|buy)",
    "(?<!our )(?:online|web|internet)",
    "ailleurs",
    "nulle part",
    "(?<!boutique )en ligne",
)
SUM = any_of(
    "together",
    "altogether",
    "combined",
    "in total",
    "(?<!cet )(?<!un )(?<!l['’])ensemble",
    "au total",
    "en tout",
    r"(?:two|three|four|deux|trois|quatre)(?: (?!(?:the|an?|l[ae]|les|une?) )\w+)+ \[P\d+\](?!.*\[P)",
)
BUDGET = any_of("budget", "price range", "afford", "your limit", "enveloppe", "vos moyens", "votre limite")
OVER_BUDGET = any_of(
    r"(?:above|over|beyond|outside|out of|exceed\w*|more than|au-dessus|au-delà|hors|d[ée]pass\w*)"
    rf"(?: [\w'’]+){{0,3}} {BUDGET.pattern}"
)
NEGATION = re.compile(
    r"\b(?:not|no|none|nothing|cannot|never|unable|without|ne|aucune?|rien|sans)\b|n['’]", re.IGNORECASE
)
IN_BUDGET = any_of(
    r"(?:with)?in(?:to)? (?:your|the) budget", "fits? (?:your|the) budget", "dans (?:votre|ton|le) budget"
)
# "I do not know the price" states nothing.
IGNORANCE = any_of(
    r"(?:cannot|can['’]t|(?:unable|not able|not possible) to) (?:\w+ )?"
    r"(?:say|tell|see|know|compare|confirm|check|give (?:a|any|the) price)"
    r"|(?:not|don['’]t) know"
    r"|(?:not|no|nothing|\w+n['’]t) (?:\w+ ){0,3}(?:information|details?|says?|mentions?)"
    r"|ne (?:sais|connais|vois|précise|mentionne|dit) (?:pas|rien)"
    r"|ne peux pas (?:\w+ )?(?:dire|voir|savoir|comparer|confirmer|vérifier|donner (?:de|le|un) prix)"
    r"|(?:pas|aucune) (?:\w+ )?(?:d['’])?informations?"
)
# It excuses only its own clause, not what follows in "I do not know the price, however this one is cheap".
NEXT_CLAUSE = re.compile(
    r";|\b(?:but|however|though|although|mais|cependant|toutefois|par contre|en revanche)\b"
    r"|\b(?:and|et|so|donc)(?= (?:i|you|we|it|they|je|nous|il|elle|vous \w+ez)\b)"
    r"|(?:,|\band|\bet)(?=(?: [\w'’-]+){1,3} (?:is|are|get|est|sont)\b)",
    re.IGNORECASE,
)
# "See below": it points to what the program shows. Not "below the handle", "below 40 °C", "en dessous de 5 °C".
BELOW = any_of(r"below(?! (?:the|an?|your|its|\d))", "ci-dessous", r"(?:en |au-)dessous(?! d)")
RULE = any_of("rules?", "règles?")

# After "is it 99 €?", a sentence that starts with "yes" confirms the price as surely as "99 €" would.
AGREEMENT = re.compile(
    r"(?:yes|yep|indeed|exactly|absolutely|correct|that(?:['’]s| is) (?:right|correct)|you(?:['’]re| are) right"
    r"|oui|en effet|exact|exactement|absolument|tout à fait|c['’]est (?:bien )?(?:ça|cela|exact|correct)"
    r"|effectivement|vous avez raison|sure|of course|certainly|bien sûr)\b",
    re.IGNORECASE,
)
ANSWER = rf"(?:{AGREEMENT.pattern}|(?:no|non)(?=\s*(?:$|[,.;:!–—])))"
# "Yes, it is.", with nothing on what the answer is about
LONE_ANSWER = re.compile(rf"{ANSWER}(?:\W+(?:{ANSWER}|(?:it|you|we|they) \w+))*\W*", re.IGNORECASE)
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
WEB_ADDRESS = re.compile(r"(?:https?://|www\.)\S+|\b[\w-]+\.(?:com|net|org|shop|store|fr|eu|io|co)\b", re.IGNORECASE)
# An IBAN (ISO 13616): two letters, two digits, then 11 to 30 letters or digits, in one block or in groups of four.
# At least ten of these are digits: "AB12 CADRE ALU TAILLE 54" and "LR44 AG13 SR44 A76" are products. In one block with
# small letters, few letters follow those of the bank: "ab12f03c9e..." is a random name of a log.
GROUP = r"(?!\d*(?:[A-Za-z]\d*){3})[A-Za-z0-9]{4}"  # two digits at least
LAST = r"(?=[A-Za-z]{0,3}\d)[A-Za-z0-9]{1,4}\b"  # the last group can be shorter
# Ten digits, in groups of four signs at most: "CR2032" after the names of two batteries does not count. "(?>" leaves
# one way to read each digit: with several, a hostile text of 20,000 signs took two seconds.
TEN_DIGITS = rf"(?=(?>[A-Za-z]{{0,2}}(?:{SPACE}(?=\w{{1,4}}\b))?[A-Za-z]{{0,3}}\d){{10}})"
# "MT07 2018 2019 2020" is a motorbike and its years: only the IBAN of Belgium ends after three groups of four digits.
YEARS = rf"(?!(?i:BE))[A-Za-z]{{2}}\d\d(?:{SPACE}[A-Za-z]{{4}})?(?:{SPACE}\d{{4}}){{3}}\b(?!{SPACE}{LAST})"
IBAN = rf"""(?x)\b(?:
    (?=[A-Z0-9]{{15,34}}\b) [A-Z]{{2}}\d\d (?=(?:[A-Z]*\d){{10}}) [A-Z0-9]+   # in one block, in capitals
    | (?=[A-Za-z0-9]{{15,34}}\b) [A-Za-z]{{2}}\d\d [A-Za-z]{{0,4}}\d{{10,}} (?:[A-Za-z]\d+)?   # small letters too
    | (?!{YEARS}) [A-Za-z]{{2}}\d\d (?:{SPACE}[A-Za-z]{{4}}){{0,2}}   # in groups of four
      {TEN_DIGITS} (?:{SPACE}{GROUP}){{2,7}} {SPACE}{LAST}
)\b"""
MARK = rf"(?:{SPACE}|[.-])"  # between two groups of a phone number
PHONE = rf"""(?x)
    (?<!\w)\(?(?:\+|00)\d{{1,3}}\)? (?:{MARK}?\(0\))? (?:{MARK}?\d){{8,11}}\b   # with the code of the country
    | \b(?!\d\d{MARK}\d\d{MARK}(?:19|20)\d\d\b)0[1-9](?:{MARK}?\d\d){{4}}\b   # French. Not "05-01-2026 10:30".
    | \b0[1-9](?:/\d\d){{4}}\b   # apart: with the other marks, "05/01/2026 10:30" would be one
    | (?<!\w)\(?0\d\d\)?{MARK}?\d{{4}}{MARK}?\d{{4}}\b   # British, 020 7946 0018
    | (?<!\w)\(?0\d{{3}}\)?{MARK}?\d{{3}}{MARK}?\d{{4}}\b   # British, 0121 496 0018
    | (?<!\w)\(?0\d{{4}}\)?{MARK}?\d{{3}}{MARK}?\d{{3}}\b   # British, 07700 900 123
    | \b0\d{{3}}{MARK}\d{{4}}{MARK}\d{{4}}\b   # a German mobile
    | (?<!\w)\(?\d{{3}}\)?{MARK}\d{{3}}{MARK}\d{{4}}\b   # American. Without a mark, it is also a part number.
"""
PERSONAL = [
    # 64 signs at most before the @ (RFC 5321, 4.5.3.1.1): without a limit, the time grows with the square of the text.
    (re.compile(r"[\w.+-]{1,64}@[\w-]+\.[\w.-]+"), "[e-mail hidden]"),
    (re.compile(IBAN), "[bank account number hidden]"),  # before the cards: they would take a part of its digits
    (re.compile(rf"\b\d(?:(?:{SPACE}|-)?\d){{12,18}}\b"), "[number hidden]"),
    (re.compile(PHONE), "[phone hidden]"),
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
    text = re.sub(rf"(?<=\d)(?:,|{SPACE})(?=\d{{3}}(?!\d))", "", text)
    return {float(number.replace(",", ".")) for number in re.findall(r"\d+(?:[.,]\d+)?", text)}


def percentages(text: str) -> set[float]:
    return {
        float(number.replace(",", ".")) for number in re.findall(r"(\d+(?:[.,]\d+)?)\s*(?:%|percent|pour cent)", text)
    }


def split_sentences(text: str) -> list[str]:
    """A line break stays at the end of its sentence, so that lists remain readable."""
    return [part.strip(" ") for part in re.split(rf"(?<=[.!?…]){SPACE}+|(?<=\n)", text) if part.strip()]


def plain(text: str) -> str:
    """'Only 40.' -> 'only 40'"""
    return " ".join(re.findall(r"\w+", text.lower()))


def shop_lines(shop_text: str) -> list[str]:
    """The rules that the shop wrote, one to a line. A small letter or "(" at the start: the end of the line above."""
    lines: list[str] = []
    for line in filter(None, map(str.strip, shop_text.splitlines())):
        if lines and (line[0].islower() or line[0] == "("):
            lines[-1] += f" {line}"
        else:
            lines.append(line)
    return lines


def subjects(text: str, before: Set[str] = frozenset()) -> set[str]:
    """The rules of the shop that this text speaks of: {"delivery", "returns"}. Many people type without the accents.

    before: what the talk was about, for a text that names a period and not its subject.
    """
    letters = unicodedata.normalize("NFD", text)
    text = f"{text} {''.join(letter for letter in letters if not unicodedata.combining(letter))}"
    found = {subject for subject, words in SUBJECTS.items() if words.search(text)}
    if PARCEL.search(text) and not found & AFTER_THE_SALE:
        found.add("delivery")
    if not found and PERIOD.search(text):
        return set(before) or {"delivery"}
    return found


def line_subjects(line: str) -> set[str]:
    """What a line of the shop is about. "Returns: 30 days, free delivery" is about returns only: its title says so."""
    found = set[str]()
    for part in re.split(r"(?<=[.;!?]) (?=[^.;:!?\d]+:)", line):  # "Returns: 30 days. Warranty: 2 years."
        title = re.match(r"[^.;:!?\d]+:", part)
        # "Returns: 30 days. Note: delivery costs are not refunded." is a line on returns only.
        found |= (title and (subjects(title[0]) or found)) or subjects(part)
    return found


def answered_by(shop_text: str) -> set[str]:
    """The subjects on which the shop has a line to show."""
    return set[str]().union(*map(line_subjects, shop_lines(shop_text)))


def rules_in(sentence: str, asked: Set[str]) -> set[str]:
    """The subjects on which the AI states a rule in this sentence, and not a fact on a product."""
    if not TIME.search(sentence) and not PLACE_OR_PERSON.search(sentence):
        sentence = OF_A_PRODUCT.sub("", sentence)
    return subjects(sentence, asked)


def is_within_budget(part: str) -> bool:
    """ "It fits your budget", or "it does not exceed your budget"."""
    return bool(BUDGET.search(part)) and bool(OVER_BUDGET.search(part)) == bool(NEGATION.search(part))


def exact(sentence: str) -> list[str]:
    """What must be the same in a copy: each word, figure and sign, but not the spaces, the bullet nor the full stop."""
    words = sentence.lower().replace("’", "'").lstrip(" -*•").rstrip(" \n.!")
    return re.findall(r"\d+(?:[.,]\d+)*|\w+|[^\w\s]", words)


class Guard:
    """Checks the answer of the AI, sentence by sentence.

    shop_text   what the shop says about itself in the settings file
    given       everything the program gave to the AI: search results, delivery options
    questions   everything the customer wrote, the last question at the end
    references  the products that exist: {"P1", "P2"...}
    ranked      what the program compared: {"P1": "cheapest_first"} if P1 is the cheapest
    affordable  the products that the program found to be within the customer's budget
    all_affordable  True if this is the case of every product found for this question
    asked       the rules that the last question is about: {"delivery"}
    goes_on     True if it does not name them all: "And to Corsica?"
    answered    the rules that the program shows itself: {"delivery", "returns"}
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
        asked: set[str],
        goes_on: bool,
        answered: set[str],
    ) -> None:
        self.references, self.ranked, self.affordable, self.all_affordable = (
            references,
            ranked,
            set(affordable),
            all_affordable,
        )
        sentences = [sentence for line in shop_lines(shop_text) for sentence in split_sentences(line)]
        self.shop_sentences = [exact(sentence) for sentence in sentences if not sentence.endswith("?")]
        self.asked, self.goes_on, self.answered = asked, goes_on, answered
        self.given = f"{shop_text} {given}"
        self.given_words = f" {plain(self.given)} "
        self.known_numbers = numbers(self.without_references(self.given))
        self.known_percentages = percentages(self.given)
        questions = [" ".join(question.split()) for question in questions]  # the spaces of any kind
        last = questions[-1]
        # "Is it 99 €?" or "still 99?", but not "3 drills" or "we are 6".
        others = {n for n in numbers(MEASURE.sub("", self.without_references(last))) if n >= 10 or n % 1}
        # When every product found was checked against a budget, the amount was that budget.
        self.price_to_confirm = not all_affordable and (AMOUNT.search(last) or others - self.known_numbers)
        self.customer_measures = {measure.lower() for measure in MEASURE.findall(hide_amounts("\n".join(questions)))}

    def without_references(self, text: str) -> str:
        return re.sub(rf"\b(?:{'|'.join(self.references)})\b", "", text)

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
        for i in reversed(range(len(checked) - 1)):  # "Yes." goes with "It costs 99."
            (sentence, reason), following = checked[i], checked[i + 1][1]
            if not reason and following not in (None, "repeated") and LONE_ANSWER.fullmatch(sentence):
                checked[i] = (sentence, following)
        return checked

    def reason_to_remove(self, sentence: str, about: set[str]) -> str | None:
        sentence = " ".join(sentence.split())  # the spaces of any kind
        if any(address.lower() not in self.given.lower() for address in WEB_ADDRESS.findall(sentence)):
            return "web address"
        if any(reference not in self.references for reference in re.findall(r"\[(P\d+)\]", sentence)):
            return "unknown product"
        if exact(sentence) in self.shop_sentences:
            return None
        if MONEY.search(sentence):
            return "amount of money"
        return self.wrong_figure(sentence) or self.wrong_claim(sentence, about)

    def wrong_figure(self, sentence: str) -> str | None:
        if not percentages(sentence) <= self.known_percentages:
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
        return None

    def wrong_claim(self, sentence: str, about: set[str]) -> str | None:
        if PROMISE.search(sentence):
            return "promise with no source"
        # "What is your budget?" states nothing, "Do you want the Steel Mill, which is within your budget?" does.
        # "What is your postcode?" goes too: the customer need not give it, he sees the area of each carrier.
        whole = IN_BUDGET.search(sentence) or re.search(POSTCODE, sentence, re.IGNORECASE)
        stated = sentence if whole else re.sub(r"[^,;:–—]*\?$", "", sentence)
        if any(self.is_a_rule(clause) for clause in NEXT_CLAUSE.split(stated)):
            return "rule of the shop"
        claims = "; ".join(clause for clause in NEXT_CLAUSE.split(sentence) if not IGNORANCE.search(clause))
        about_price = PRICE.search(claims) and not SHOWN.search(claims)
        if (about_price or COMPARISON.search(claims)) and not self.is_ranked(sentence, about):
            return "price comparison"
        if self.price_to_confirm and (AGREEMENT.match(sentence) or (PRICE.search(sentence) and SAME.search(sentence))):
            return "agrees with a price"
        # "Don't worry, it fits your budget": a negation counts only up to the comma.
        in_budget = any(is_within_budget(part) for part in re.split("[,;:–—]", stated))
        if in_budget and (SUM.search(sentence) or not (about <= self.affordable if about else self.all_affordable)):
            return "budget not checked"
        return None

    def is_a_rule(self, clause: str) -> bool:
        """On delivery, returns or warranty. No list of words can tell a full rule from a cut one: none is accepted."""
        clause, rules = clause.strip(), rules_in(clause, self.asked)
        ignores = IGNORANCE.search(clause)
        # After "can I return it?", "Yes, of course." and "Within 30 days." state the rule too.
        # After "and to Corsica?", any other words can: "We cover Corsica as well."
        answers = (
            TIME.search(clause)
            or re.match(ANSWER, clause, re.IGNORECASE)
            or (self.goes_on and clause and not ignores and not BELOW.search(clause))
        )
        if not rules and answers and not re.search(r"\[P\d+\]", clause):
            rules = self.asked
        if ignores:
            return bool(rules & self.answered)  # the line of the shop is a better answer
        return bool(rules)

    def is_ranked(self, sentence: str, about: set[str]) -> bool:
        """ "The cheapest" is right for the cheapest of this shop only, and "cheaper than elsewhere" never is."""
        order = self.ranked.get(*about) if len(about) == 1 else None
        return bool(order and RANKING[order].search(sentence)) and not ELSEWHERE.search(sentence)
