"""What may go to the AI, and what may come back from it. Fixed rules, no AI here.

Going out: amounts of money are blanked out, and so are e-mails, phone, card and bank account numbers.
Coming back: each sentence is checked, and removed when it says something the program cannot trace.
"""

import re
import unicodedata
from collections.abc import Container, Set
from decimal import Decimal

from priceblind.addresses import unknown_in
from priceblind.barcode import hide_but_barcodes, without_barcodes
from priceblind.clauses import NEGATION, NEXT_CLAUSE
from priceblind.names import CITED, Names
from priceblind.visible import MISLEADING, SPACE, as_written, visible


def any_of(*phrases: str) -> re.Pattern[str]:
    """A pattern that finds one of these phrases, as whole words, whatever the capitals."""
    return re.compile(r"(?<![\w-])(?:" + "|".join(phrases) + r")(?!\w)", re.IGNORECASE)


NUMBER = rf"\d+(?:(?:[.,]|{SPACE})\d+)*"
CURRENCY = (
    r"(?:€|\$|£|(?<![^\W\d])"
    r"(?:euros?|eur|dollars?|usd|bucks|pence|quid|gbp|chf|cents|centimes?|francs|ttc)(?![^\W\d]))"
)
COST = (
    r"\b(?:costs?|costing|coût\w*|(?:sells?|sold|yours) (?:for|at)|priced? (?:at|is|was|of|will be)"
    r"|prix (?:est )?(?:de )?|prices?:|prix ?:)"
)
SMALL_NUMBER = (
    r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen"
    r"|une?|deux|trois|quatre|cinq|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize)"
)
SEVERAL = re.compile(rf"\b(?!one\b|une?\b){SMALL_NUMBER}\b", re.IGNORECASE)
BIG_NUMBER = (
    r"\b(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand"
    r"|vingt|trente|quarante|cinquante|soixante|(?<!pour )(?<!per )cent|mille)"
    rf"(?:-\w+| {SMALL_NUMBER})*\b"
)

# "15 km": the AI may repeat these figures of the customer. Not "79 today" or "79 each": it may be a price.
UNIT = (
    r"(?:[ckm]?m[²³23]?|met(?:er|re)s?|mètres?|inch(?:es)?|pouces?|feet|ft|k?g|grams?|grammes?|kilos?|lbs?|[cm]?l|lit(?:er|re)s?|k?wh?|watts?|v|volts?|bars?|°c?"
    r"|min|minutes?|h|hours?|heures?|days?|jours?|weeks?|semaines?|months?|mois|years?|ans|années?"
    r"|cups?|tasses?|people|persons?|personnes?|kids|children|enfants?)(?![\w'’])"
)

# Not from the middle of a number: a row of 10,000 digits, read again from each of them, takes seconds.
START = rf"(?<!\d)(?<!\d[.,])(?<!\d{SPACE})"
# One amount, to read it: "149 €", "€149", "149-199 €", "149,- €"
WITH_CURRENCY = (
    rf"{CURRENCY}\s*{NUMBER}"
    rf"|{START}(?:{NUMBER}(?:-|–| to | and | à | et ))?{NUMBER}(?:[.,][-–—]+)?\s*{CURRENCY}"
)
# To hide amounts, too much is the safe side: a currency hides the numbers on both its sides, because nothing tells
# which one is the price in "Pack of 5 € 149" and "149 € 99". Numbers that are joined go together: "99 / 149 - 199 €",
# "1'299 €", "149 ,99 €" (the cents had their own tag). Ten at most, so that a long row of them takes no time.
# After an amount, a number with a common unit stays: "149 € 18V", "£149 - 60 x 40 cm", "149 € 20 %". Not when it
# touches the currency, as in "5 €99 m": it is the price. The units of the second group are only for this: the
# measures of the customer (UNIT) do not change.
MORE_UNITS = r"(?:m?ah|rpm|nm|[kmgt]b|[kmg]o|(?-i:To)|[km]?hz|db)\b|%"
NOT_A_MEASURE = rf"(?!(?<=[\s|/–—-])\d+(?:[.,]\d+)*(?: ?[x×] ?\d+(?:[.,]\d+)*)*[ -]?(?:{UNIT}|{MORE_UNITS}))"
JOINED = rf"(?:['’]|(?:\s*[-–—/]\s*|\s+[.,]\s*| to | and | or | à | et | ou ){NOT_A_MEASURE})"
NUMBERS = rf"{START}(?>{NUMBER}(?:[.,][-–—]+)?(?:{JOINED}{NUMBER}(?:[.,][-–—]+)?){{0,9}})"
# "149, 99 €", "£149. 99": the cents had their own tag. Two digits alone, so "42, 149 €" keeps its 42.
CENTS = rf"(?:[.,]\s+{NOT_A_MEASURE}\d\d(?!(?:[.,]|{SPACE})?\d))?"
CELLS = r"[\s|]*"  # "149 | €"
NEXT = rf"{CELLS}{NOT_A_MEASURE}{NUMBERS}{CENTS}"
AMOUNT = re.compile(
    rf"{NUMBERS}{CENTS}\s*(?:{CURRENCY}|\(\s*{CURRENCY}\s*\)(?:\s*:)?)(?:{NEXT})?"  # "149 €", "149 (€)", "4 £12.99"
    # "149 | €", "149 US$". The unit does not help here: "5 | € 99 m" may be 99 € for a metre.
    rf"|{NUMBERS}{CENTS}{CELLS}(?:[a-z]{{1,2}}(?=\$))?{CURRENCY}(?:\s*{NUMBERS}{CENTS}|{NEXT})?"
    rf"|{CURRENCY}[\s|:)]*{NUMBERS}{CENTS}"  # "€149", "Price (€): 149"
    rf"|{COST}{CELLS}{NUMBERS}",  # "costs 149"
    re.IGNORECASE,
)
# "4006381333931 149 €": the whole is hidden, as a card would be, and the customer gave a price all the same.
HIDDEN_AMOUNT = re.compile(rf"\[number hidden\]\s*{CURRENCY}|{CURRENCY}\s*\[number hidden\]", re.IGNORECASE)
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

MEASURE = re.compile(rf"(?<![\d.,]){NUMBER}[ -]?{UNIT}", re.IGNORECASE)
# What makes an amount another one: "1'299 €", "US$99", "2 x 99 €", "99€50", "9 €/kg", "9 € a kg".
JOINED_BEFORE = re.compile(r"(?:[\w'’.,/+–-]|\d ?[x×*–-] ?)$", re.IGNORECASE)
JOINED_AFTER = re.compile(rf"\w| ?/| ?[–-]? ?\d| (?:an?|per|the|par|au|le|la) {UNIT}", re.IGNORECASE)

# The word lists catch the usual wordings, not all of them.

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
    # Not "a 500 € off-road bike" or "the 99 € off white one", nor "un vélo à 500 € de moins de 20 kg".
    rf"(?:\d+ ?)?(?:%|per ?cent|pour cent|{CURRENCY}(?: ?{NUMBER})?) ?"
    r"(?:off(?![-‑]| (?:white|road))|de moins(?! d(?:e\b|['’])))",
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
# "Ask the shop", "contact our sales team", "vous pouvez nous appeler". The shop is at most three words after the verb:
# "our customers ask for this one" and "ask three people in a store" send nobody there. Nor does "ask your staff".
THE_SHOP = (
    r"(?:us|shop|store|seller|team|staff|customer (?:service|support)"
    r"|nous|boutique|magasin|vendeurs?|équipes?|service clients?)"
)
SENDS_TO_THE_SHOP = any_of(
    r"(?:(?:contact|call|ask|reach)(?:ing)?|(?:write|speak|talk|touch|check(?:ing)?) (?:to|with)"
    r"|(?:contact|appel|demand|adress|téléphon)e[rz]|écri(?:re|vez)|joindre|auprès)"
    rf"[ -](?:(?!your|votre|vos\b)\w+[ '’-]){{0,3}}{THE_SHOP}",
    "nous (?:contacter|appeler|demander|téléphoner|écrire|joindre)",
)
# The same, when the whole text says nothing else. So no free word before the shop: "Demandez le remboursement au
# magasin.", "Adressez-le au magasin." and "Auprès du magasin." state a rule, like "It is included if you ask the shop."
ONLY_SENDS = re.compile(
    r"(?:please |you (?:can|may|should) )?"
    r"(?:contact|call|ask|reach|(?:write|speak|talk) to|check with|get in touch with) "
    rf"(?:(?:the|our) )?(?:sales )?{THE_SHOP}[ .!…]*"
    r"|(?:vous pouvez |veuillez |merci de )?(?:nous (?:contacter|appeler|demander|téléphoner|écrire|joindre)"
    r"|(?:contacte[rz]|appele[rz]|demande[rz]|téléphone[rz]|écri(?:re|vez)|joindre|vous adresser|adressez-vous)[ -]"
    rf"(?:à |au )?(?:la |le |l['’]|notre )?{THE_SHOP})[ .!…]*",
    re.IGNORECASE,
)
# "I can't help with that.", "La description ne le précise pas.": with IGNORANCE, what tells that the customer has no
# answer, to show the contact line. No check of a sentence reads it: there, a new wording would let a claim through.
# A device can fail to say or to help too ("the display does not indicate...", "la balance n'indique pas..."). So each
# line needs the person who speaks, a text of the shop, or words that are only said of a text.
CANNOT = r"(?:cannot|can['’]t|(?:not able|unable) to)"
NE_PEUX_PAS = r"(?:ne (?:peux|pouvons) (?:\w+ )?pas|ne (?:suis|sommes) pas en mesure de)"
NO_ANSWER = any_of(
    rf"(?:i|we)(?: am|['’]m| are|['’]re)? (?:\w+ )?{CANNOT} (?:answer|help (?:you )?with|help you(?=\W*$))",
    rf"{NE_PEUX_PAS} (?:vous )?(?:répondre|aider(?= (?:sur|avec|pour|à ce)\b|\W*$))",
    rf"{NE_PEUX_PAS} (?:(?:vous|le|la|les) ){{1,2}}(?:dire|préciser|confirmer)",
    r"(?:description|page|catalog(?:ue)?) (?:does not|doesn['’]t) (?:\w+ )?(?:specify|state|indicate|give)",
    r"(?:description|fiche|catalogue) (?:ne |n['’])(?:vous )?(?:(?:le|la|les|en) |l['’])?"
    r"(?:précise|mentionne|dit|indique|donne|parle) (?:pas|rien)",
    r"(?:not|\w+n['’]t) (?:specified|mentioned|stated)",
    r"(?:n['’](?:y )?est|ne sont) pas (?:précisé|mentionné"
    r"|indiqué(?=\w* (?:dans|sur) la (?:description|fiche|page)|\w*\W*$))e?s?",
    # "I give no safety advice.", which our rules ask of the AI. Not "do not ignore the safety advice of the maker".
    rf"(?:no|(?:not|don['’]t|{CANNOT}) (?:give|offer|provide)(?: you)?(?: any)?) (?:safety advice|advice on safety)",
    rf"(?:ne donne (?:pas|aucun)|{NE_PEUX_PAS} (?:vous )?donner) (?:de |d['’]|aucun )?conseils? (?:\w+ ){{1,3}}"
    r"sécurité",
)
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
# The program compared products of this shop only, and each one alone with the budget.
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
IN_BUDGET = any_of(
    r"(?:with)?in(?:to)? (?:your|the) budget", "fits? (?:your|the) budget", "dans (?:votre|ton|le) budget"
)
# "I do not know the price" states nothing. It excuses only its own clause: see `NEXT_CLAUSE`.
IGNORANCE = any_of(
    r"(?:cannot|can['’]t|(?:unable|not able|not possible) to) (?:\w+ )?"
    r"(?:say|tell|see|know|compare|confirm|check|give (?:a|any|the) price)"
    r"|(?:not|don['’]t) know"
    r"|(?:not|no|nothing|\w+n['’]t) (?:\w+ ){0,3}(?:information|details?|says?|mentions?)"
    r"|ne (?:sais|connais|vois|précise|mentionne|dit) (?:pas|rien)"
    r"|ne peux pas (?:\w+ )?(?:dire|voir|savoir|comparer|confirmer|vérifier|donner (?:de|le|un) prix)"
    r"|(?:pas|aucune) (?:\w+ )?(?:d['’])?informations?"
)
# "See below": it points to what the program shows. Not "below the handle", "below 40 °C", "en dessous de 5 °C".
BELOW = any_of(r"below(?! (?:the|an?|your|its|\d))", "ci-dessous", r"(?:en |au-)dessous(?! d)")
# At most two words before it: with more, the sentence says what is below.
ONLY_BELOW = re.compile(rf"\W*(?:[\w'’]+ ){{0,2}}{BELOW.pattern}\W*", re.IGNORECASE)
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
THERE_IS = re.compile(r"il\s+(?:n['’]\s*)?y\s", re.IGNORECASE)  # "Il y a", "Il n'y a": "il" is no product there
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


def hide_personal(text: str, barcodes: Container[str] = frozenset()) -> str:
    """Blank out e-mails, bank accounts, cards and phone numbers.

    barcodes: `Catalog.barcodes`, the normal forms (`barcode.normal_form`) of the `gtin` of the products. A number
    passes only when it is one of these, and not a part of a longer number (`barcode.find_barcodes`): an e-mail and
    an IBAN are hidden before, so a barcode never shields a part of them. Without a catalogue, no number passes.
    """
    for pattern, label in PERSONAL[:2]:
        text = pattern.sub(label, text)
    return hide_but_barcodes(text, barcodes, PERSONAL[2:])


def hide_amounts(text: str, *known_prices: Decimal | None) -> str:
    """Blank out amounts of money, and the prices given even when they stand without a currency."""
    # First with the known prices in the text: the currency of one also hides the number beside it, "99,00 - 149,00 €".
    # Not a whole number with only a space between them: it is a model or a size, "iPhone 15 149,00 €", "£149.00 18V".
    known = ["{}[.,]{}".format(*in_figures(price)) for price in known_prices if price]
    for price in known:
        text = re.sub(rf"(?<![\d.,'’])(?<!\d{SPACE})(\d+{SPACE}){price}(?!\d)", r"\1[price hidden]", text)
        text = re.sub(rf"(?<!\d{SPACE}){price}(?={SPACE}\d+(?!(?:[.,'’]|{SPACE})?\d))", "[price hidden]", text)
    text = AMOUNT.sub("[price hidden]", text)
    for price in known:
        text = re.sub(price, "[price hidden]", text)
    return AMOUNT.sub("[price hidden]", text)  # the numbers beside a word that was stuck to a known price


def in_figures(price: Decimal) -> tuple[str, str]:
    """A pattern for 1299, whatever stands between its thousands ("1 299", "1'299"), and the cents: "00"."""
    whole, cents = f"{price:,.2f}".split(".")
    return r"(?<!\d)" + rf"(?:[.,'’]|{SPACE})?".join(whole.split(",")), cents


def hide_told(question: str, prices: Set[Decimal]) -> str:
    """Blank out the prices that the customer read in an answer and repeats: "149.00 €", "149€", "still 149?".

    With a currency, the cents do not count: "189 €" repeats 189.37. A size stays ("149 cm"), and so does a small
    number alone ("5 of them").
    """
    for price in prices:
        whole, cents = in_figures(price)
        amount = rf"{whole}(?:[.,]\d\d?)?(?![.,]?\d)"
        paid = rf"{CURRENCY}\s*{amount}|{amount}\s*{CURRENCY}(?:\s*\d\d?(?!\d))?"
        if cents != "00":
            end = rf"[.,]{cents.rstrip('0')}0*"
        elif price < 10:
            end = r"[.,]0+"
        else:
            end = r"(?:[.,]0+)?"
        alone = rf"(?<!\w){whole}{end}(?![.,]?\d)(?![ -]?{UNIT})"
        question = re.sub(f"{paid}|{alone}", "[price hidden]", question, flags=re.IGNORECASE)
    return question


def only_amount(question: str, product: str) -> tuple[str, str] | None:
    """'Is it 99,00 € ?' -> ('99,00', 'it € ?'): the number, then its currency between the words around it.

    None when the customer wrote several amounts, or when it is not sure what the number is: "99 or 149 €", "99 €/kg",
    "300 € for 3 of them".

    product: its title and description. Their numbers are not amounts: "the City bike 400 à 1 200 €".
    """

    def in_product(words: str) -> bool:
        return re.search(rf"(?<!\w){re.escape(words)}(?!\w)", product, re.IGNORECASE) is not None

    question = " ".join(question.split())  # the spaces of any kind
    # Not in "City bike 400 200 €", which may be 400 200 €.
    named = re.compile(r"(\w+ )\d+(?!\w|[.,]\d| \d{3}(?!\d))")
    question = named.sub(lambda found: found[1] if in_product(found[0]) else found[0], question)
    found = list(re.finditer(WITH_CURRENCY, question, re.IGNORECASE))
    if len(found) != 1:
        return None
    written, before, after = found[0][0], question[: found[0].start()], question[found[0].end() :]
    rest = re.sub(r"\bttc\b", "", f"{before} {after}", flags=re.IGNORECASE)  # with VAT, as all prices of the shop
    if JOINED_BEFORE.search(before) or JOINED_AFTER.match(after) or MONEY.search(rest):
        return None
    # A small number may be a quantity, also when the description has the same one.
    others = numbers(MEASURE.sub("", rest)) - {number for number in numbers(product) if number >= 10}
    if others or SEVERAL.search(rest):
        return None
    last_word = " ".join(before.split()[-1:])
    if last_word and in_product(f"{last_word} {written.split()[0]}"):
        return None
    number = re.sub(CURRENCY, "", written, flags=re.IGNORECASE).strip()
    return number, " ".join([last_word, written.replace(number, " "), *after.split()[:1]])


def numbers(text: str) -> set[float]:
    """'2,50 kg, 18V and 1,500 rpm' -> {2.5, 18.0, 1500.0}"""
    text = re.sub(rf"(?<=\d)(?:,|{SPACE})(?=\d{{3}}(?!\d))", "", text)
    return {float(number.replace(",", ".")) for number in re.findall(r"\d+(?:[.,]\d+)?", text)}


def percentages(text: str) -> set[float]:
    return {
        float(number.replace(",", "."))
        for number in re.findall(r"(?<!\d)(\d+(?:[.,]\d+)?)\s*(?:%|percent|pour cent)", text)
    }


def split_sentences(text: str) -> list[str]:
    """The sentences, as a person reads them. A line break stays at the end of its sentence: a list remains a list."""
    parts = re.split(rf"(?<=[.!?…]){SPACE}+|(?<=\n)", visible(text))
    return [part.strip(" ") for part in parts if part.strip()]


def written_sentences(text: str) -> list[str]:
    """The same sentences, one for one, as they were written: with the characters that show nothing."""
    parts, copy, end = as_written(text), visible(text), 0
    written = []
    for sentence in split_sentences(text):
        start = copy.index(sentence, end)
        end = start + len(sentence)
        written.append("".join(parts[start:end]))
    return written


def plain(text: str) -> str:
    """'Only 40.' -> 'only 40'"""
    return " ".join(re.findall(r"\w+", text.lower()))


def shop_lines(shop_text: str) -> list[str]:
    """The rules that the shop wrote, one to a line. A small letter or "(" at the start: the end of the line above."""
    lines: list[str] = []
    for line in map(str.strip, shop_text.splitlines()):
        first = visible(line).strip()[:1]
        if lines and (first.islower() or first == "("):
            lines[-1] += f" {line}"
        elif first:
            lines.append(line)
    return lines


def with_and_without_accents(text: str) -> str:
    """Many people type without the accents: a pattern then finds a word in one of the two copies."""
    letters = unicodedata.normalize("NFD", text)
    return f"{text} {''.join(letter for letter in letters if not unicodedata.combining(letter))}"


def named_subjects(text: str) -> set[str]:
    """The rules of the shop that this text names: {"delivery", "returns"}. "Quel délai ?" names none."""
    text = with_and_without_accents(text)
    found = {subject for subject, words in SUBJECTS.items() if words.search(text)}
    if PARCEL.search(text) and not found & AFTER_THE_SALE:
        found.add("delivery")
    return found


def subjects(text: str, before: Set[str] = frozenset()) -> set[str]:
    """The rules of the shop that this text speaks of, also when it only names a period.

    before: what the talk was about, for a text that names a period and not its subject.
    """
    found = named_subjects(text)
    if not found and PERIOD.search(with_and_without_accents(text)):
        return set(before) or {"delivery"}
    return found


def line_subjects(line: str) -> set[str]:
    """What a line of the shop is about. "Returns: 30 days, free delivery" is about returns only: its title says so."""
    found = set[str]()
    for part in re.split(r"(?<=[.;!?]) (?=[^.;:!?\d]+:)", visible(line)):  # "Returns: 30 days. Warranty: 2 years."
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


def states_a_delivery(sentence: str) -> bool:
    """ "We deliver it in 10 days.", not "It is in stock and can be delivered." nor "The period is 15 days."."""
    is_for_a_place = PLACE_OR_PERSON.search(sentence) or re.search(POSTCODE, sentence, re.IGNORECASE)
    return bool(TIME.search(sentence) or is_for_a_place) and "delivery" in named_subjects(sentence)


def only_points_below(sentence: str) -> bool:
    """ "See below." or "Please see below.", which can point to any line. Not "Our drills are below.", nor a price.

    Not a proof that the sentence says nothing else: "It's covered below." is one too.
    """
    return bool(ONLY_BELOW.fullmatch(sentence)) and not PRICE.search(sentence)


def is_within_budget(part: str) -> bool:
    """ "It fits your budget", or "it does not exceed your budget"."""
    return bool(BUDGET.search(part)) and bool(OVER_BUDGET.search(part)) == bool(NEGATION.search(part))


def exact(sentence: str) -> list[str]:
    """What must be the same in a copy: each word, figure and sign, but not the spaces, the bullet nor the full stop."""
    words = sentence.lower().replace("’", "'").lstrip(" -*•").rstrip(" \n.!")
    return re.findall(r"\d+(?:[.,]\d+)*|\w+|[^\w\s]", words)


WRONG_PRODUCT = ("unknown product", "name of another product")


class Guard:
    """Checks the answer of the AI, sentence by sentence.

    shop_text   what the shop says about itself in the settings file
    given       everything the program gave to the AI: search results, delivery options
    questions   everything the customer wrote, the last question at the end
    references  the products that exist: {"P1", "P2"...}
    ranked      what the program compared: {"P1": "cheapest_first"} if P1 is the cheapest of a search
    affordable  the products that the program found to be within the customer's budget
    all_affordable  True if this is the case of every product found for this question
    asked       the rules that the last question is about: {"delivery"}
    goes_on     True if it does not name them all: "And to Corsica?"
    answered    the rules that the program shows itself: {"delivery", "returns"}
    readable    where an address of the answer may come from: the settings that a customer reads (`Shop.readable`) and
                the titles of the products that the AI got and of their versions
    titles      the title of each product that the AI got: {"P1": "Old drill"}
    barcodes    the normal form of the barcode of each product that the AI got and that has one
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
        readable: str,
        titles: dict[str, str],
        barcodes: dict[str, str],
    ) -> None:
        shop_text = visible(shop_text)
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
        self.readable = visible(readable)
        self.names, self.barcodes = Names(titles), barcodes
        self.given_words = f" {plain(self.given)} "
        self.known_numbers = numbers(self.without_references(self.given))
        self.known_percentages = percentages(self.given)
        questions = [" ".join(question.split()) for question in questions]  # the spaces of any kind
        last = questions[-1]
        # "Is it 99 €?" or "still 99?", but not "3 drills", "we are 6" or the barcode of a product.
        figures = without_barcodes(self.without_references(last), set(barcodes.values()))
        others = {n for n in numbers(MEASURE.sub("", figures)) if n >= 10 or n % 1}
        # When every product found was checked against a budget, the amount was that budget.
        self.price_to_confirm = not all_affordable and (
            AMOUNT.search(last) or HIDDEN_AMOUNT.search(last) or others - self.known_numbers
        )
        self.customer_measures = {measure.lower() for measure in MEASURE.findall(hide_amounts("\n".join(questions)))}

    def without_references(self, text: str) -> str:
        return re.sub(rf"\b(?:{'|'.join(self.references)})\b", "", text)

    def check(self, text: str) -> list[tuple[str, str | None]]:
        """Return [(sentence, None or the reason to remove it)], one for each of `split_sentences`, in order."""
        checked: list[tuple[str, str | None]] = []
        about: set[str] = set()
        ranked: set[str] = set()  # the same, but "Il y a" empties it: what comes after can be another product
        for sentence, written in zip(split_sentences(text), written_sentences(text), strict=True):
            cited = set(CITED.findall(sentence)) & self.references
            follows = bool(PRONOUN.match(sentence))  # "It is the cheapest": still about the previous product
            about = cited or (about if follows else set())
            ranked = cited or (ranked if follows and not THERE_IS.match(sentence) else set())
            reason: str | None
            if MISLEADING.search(written):
                reason = "not read as it is checked"
            elif follows and checked and checked[-1][1] in WRONG_PRODUCT:
                reason = checked[-1][1]  # nobody can tell what "it" is
            elif any(sentence == other for other, _ in checked):
                reason = "repeated"  # small models can loop
            else:
                reason = self.reason_to_remove(sentence, about, ranked)
            checked.append((sentence, reason))
        for i in reversed(range(len(checked) - 1)):  # "Yes." goes with "It costs 99."
            (sentence, reason), following = checked[i], checked[i + 1][1]
            if not reason and following not in (None, "repeated") and LONE_ANSWER.fullmatch(sentence):
                checked[i] = (sentence, following)
        return checked

    def reason_to_remove(self, sentence: str, about: set[str], ranked: set[str]) -> str | None:
        """about: the products of the sentence. ranked: those that "the cheapest" can be about."""
        sentence = " ".join(sentence.split())  # the spaces of any kind
        if unknown_in(sentence, self.readable):
            return "web address"
        if any(reference not in self.references for reference in re.findall(r"\[(P\d+)\]", sentence)):
            return "unknown product"
        if self.names.is_mixed_up(sentence, self.references):
            return "name of another product"
        if exact(sentence) in self.shop_sentences:
            return None
        if MONEY.search(sentence):
            return "amount of money"
        # A barcode has a source only for its own product.
        own = {code for reference, code in self.barcodes.items() if not about or reference in about}
        return self.wrong_figure(without_barcodes(sentence, own)) or self.wrong_claim(sentence, about, ranked)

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

    def wrong_claim(self, sentence: str, about: set[str], ranked: set[str]) -> str | None:
        if self.promises(sentence):
            return "promise with no source"
        # "What is your budget?" states nothing, "Do you want the Steel Mill, which is within your budget?" does.
        # "What is your postcode?" goes too: the customer need not give it, and sees the area of each carrier.
        whole = IN_BUDGET.search(sentence) or re.search(POSTCODE, sentence, re.IGNORECASE)
        stated = sentence if whole else re.sub(r"[^,;:–—]*\?$", "", sentence)
        if any(self.is_a_rule(clause) for clause in NEXT_CLAUSE.split(stated)):
            return "rule of the shop"
        if self.compares_prices(sentence, ranked):
            return "price comparison"
        if self.agrees_with_price(sentence):
            return "agrees with a price"
        # "Don't worry, it fits your budget": a negation counts only up to the comma.
        in_budget = any(is_within_budget(part) for part in re.split("[,;:–—]", stated))
        if in_budget and (SUM.search(sentence) or not (about <= self.affordable if about else self.all_affordable)):
            return "budget not checked"
        return None

    def promises(self, sentence: str) -> bool:
        """A discount, a gift or something free."""
        return bool(PROMISE.search(sentence))

    def compares_prices(self, sentence: str, about: set[str]) -> bool:
        """Or speaks of a price without sending the customer to the one that the shop displays."""
        claims = "; ".join(clause for clause in NEXT_CLAUSE.split(sentence) if not IGNORANCE.search(clause))
        about_price = PRICE.search(claims) and not SHOWN.search(claims)
        return bool(about_price or COMPARISON.search(claims)) and not self.is_ranked(sentence, about)

    def agrees_with_price(self, sentence: str) -> bool:
        """With the amount that the customer wrote."""
        agrees = AGREEMENT.match(sentence) or (PRICE.search(sentence) and SAME.search(sentence))
        return bool(self.price_to_confirm and agrees)

    def is_a_rule(self, clause: str) -> bool:
        """On delivery, returns or warranty. No list of words can tell a full rule from a cut one: none is accepted."""
        clause, rules = clause.strip(), rules_in(clause, self.asked)
        ignores = IGNORANCE.search(clause)
        only_sends = ONLY_SENDS.fullmatch(clause)  # "Please ask the shop." states nothing
        # After "can I return it?", "Yes, of course." and "Within 30 days." state the rule too.
        # After "and to Corsica?", any other words can: "We cover Corsica as well."
        answers = (
            TIME.search(clause)
            or re.match(ANSWER, clause, re.IGNORECASE)
            or (self.goes_on and clause and not (ignores or only_sends or BELOW.search(clause)))
        )
        if not rules and answers and not re.search(r"\[P\d+\]", clause):
            rules = self.asked
        if ignores:
            return bool(rules & self.answered)  # the line of the shop is a better answer
        return bool(rules)

    def is_ranked(self, sentence: str, about: set[str]) -> bool:
        """ "The cheapest" gets through for the first product of a comparison, and "cheaper than elsewhere" never does.

        A sentence that goes beyond the comparison ("the cheapest of the shop") gets through too: the label and the
        names in the card say what was compared. When the sentence names products, this one must be among them. A name
        in a clause that follows does not count: "It is the cheapest, but the Steel Mill hand grinder is finer."
        """
        order = self.ranked.get(*about) if len(about) == 1 else None
        claims = [*RANKING[order].finditer(sentence)] if order else []
        if not claims or ELSEWHERE.search(sentence):
            return False
        next_clause = NEXT_CLAUSE.search(sentence, claims[-1].end())
        named = self.names.named_in(sentence[: next_clause.start()] if next_clause else sentence)
        return not named or bool(about & named)
