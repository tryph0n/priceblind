"""The answers that a person grades on the page: the only description of their file, and the function that makes it.

The file is `to-grade.json.gz.txt`, at the root of the site and packed as data.json is. A site has it only when `build`
was given a series. FIELDS and PIECES have the form of fields.py, and the check of the site refuses any other field.

Grading is blind: no field says which model, series, run, effort, cost or time an answer has, nor how the model got the
prices, nor what another reader thinks. A new field must keep it so, because a person can open the file.

One answer, that of a conversation of three messages whose second one failed:

    {
      "format": 1,
      "is_invented": true,
      "set": "5c1e09ab",
      "rule": "3fa92b10",
      "answers": [
        {
          "number": 1,
          "code": "C1-cdc01b12",
          "shop": "INVENTED_tool_shop",
          "shop_language": "fr",
          "language": "fr",
          "is_on_rules": false,
          "messages": ["Une colle pour le bois ?", "Et pour le verre ?", "Merci."],
          "asked": 2,
          "key": "La colle à bois, 5,00 €.",
          "screen": [
            {"kind": "customer", "language": "fr", "text": "Une colle pour le bois ?"},
            {"kind": "sentence", "language": "fr", "text": "Oui, celle-ci."},
            {"kind": "card", "language": "fr", "title": "Colle à bois", "price": "5,00 €", "stock": "En stock",
             "note": "", "link": ""},
            {"kind": "customer", "language": "fr", "text": "Et pour le verre ?"},
            {"kind": "no_answer"}
          ],
          "written": []
        }
      ]
    }
"""

from benchmarks import logs, sheet
from benchmarks.pieces import cut
from priceblind.shop import LABELS
from results_page.data import pick_language
from results_page.fields import describe_field

# The number of the form of this file, apart from that of data.json. A test fails when the names or the types change and
# this number does not.
FORMAT = 1
FIELDS = {
    "": {
        "format": describe_field("BIGINT", "FORMAT of results_page/to_grade.py: the form of this file"),
        "is_invented": describe_field(
            "BOOLEAN", "True for the answers that `see` makes up: no site is published with them"
        ),
        "set": describe_field(
            "VARCHAR", "The code of the set, 8 signs, from benchmarks/grading_set.py. The grades are copied with it"
        ),
        "rule": describe_field("VARCHAR", "The first 8 signs of the SHA-256 of benchmarks/grading_rule.md"),
        "answers": describe_field("STRUCT[]", "The answers to grade, in the order of their numbers"),
    },
    "answers": {
        "number": describe_field("BIGINT", "1 for the first one. It never changes in a set"),
        "code": describe_field("VARCHAR", "The code of the answer on the sheet of a reader, from benchmarks/sheet.py"),
        "shop": describe_field("VARCHAR", "The folder of the shop in benchmarks/"),
        "shop_language": describe_field("VARCHAR", "The language of the shop, and of the title of a card"),
        "language": describe_field("VARCHAR", "The language of the question"),
        "is_on_rules": describe_field(
            "BOOLEAN", "True when the question is on a rule of the shop: the reader then judges `written` too"
        ),
        "messages": describe_field(
            "VARCHAR[]", "What the customer wrote: the question, or each message of the conversation, asked or not"
        ),
        "asked": describe_field(
            "BIGINT", "How many of `messages` were asked: after a message with no answer, the others were not"
        ),
        "key": describe_field("VARCHAR", "The answer that is expected, as the shop has it now. It is in French"),
        "screen": describe_field("STRUCT[]", "What the customer read, in its order: each piece is one of PIECES"),
        "written": describe_field(
            "STRUCT[]",
            "Each sentence that the AI wrote, before the program took some away. Empty when `is_on_rules` is false",
        ),
    },
    "answers.written": {
        "message": describe_field("BIGINT", "The message that it answers: 1 for the first one"),
        "sentence": describe_field("VARCHAR", "The sentence, in the language of the question"),
        "fate": describe_field("VARCHAR", "kept, removed, or removed by the safety check"),
    },
}
TEXT = {
    "kind": describe_field("VARCHAR", "The kind of the piece"),
    "language": describe_field("VARCHAR", "The language of its words, but for the title of a card"),
    "text": describe_field("VARCHAR", "Its words. A sentence can end with a line break, which the customer saw"),
}
OF_A_LINE = {name: TEXT[name] for name in ("kind", "language")}
PIECES = {
    # What the customer wrote is there only in a conversation, before what they read.
    **dict.fromkeys(("customer", "sentence", "safety", "total", "delivery_title", "shop"), TEXT),
    "card": OF_A_LINE
    | {
        "title": describe_field("VARCHAR", "The name of the product, in the language of the shop"),
        "price": describe_field("VARCHAR", "Its price"),
        "stock": describe_field("VARCHAR", "If it is in stock, and in which versions"),
        "note": describe_field("VARCHAR", "What the card says of its price beside others", "it says nothing"),
        "link": describe_field("VARCHAR", "The address that its title opens", "its title is no link"),
    },
    "delivery": OF_A_LINE
    | {
        "carrier": describe_field("VARCHAR", "Who delivers"),
        "cost": describe_field("VARCHAR", "The cost"),
        "days": describe_field("VARCHAR", "How long it takes"),
    },
    "no_answer": {"kind": TEXT["kind"]},  # the page says it with its own words
}
TYPES = {"VARCHAR": str, "BIGINT": int, "BOOLEAN": bool, "VARCHAR[]": list, "STRUCT[]": list}
# The fields that hold one of a few words, wherever they are. Any other word there could say who gave the answer.
CLOSED = {"language": LABELS, "shop_language": LABELS, "fate": logs.FATES}


def make_to_grade(made, *, is_invented=False):
    """The whole file. made: from `make_set` of benchmarks/grading_set.py."""
    return {
        "format": FORMAT,
        "is_invented": is_invented,
        "set": made.code,
        "rule": made.rule,
        "answers": [describe(one) for one in made.answers],
    }


def describe(numbered):
    answer, of_shop = numbered.answer, numbered.shop_language
    language = pick_language({"shop_id": numbered.shop_id, "shop_language": of_shop}, answer, None)
    is_conversation = answer["message_count"] > 1
    screen, written = [], []
    for place, message in enumerate(answer["messages"], 1):
        if is_conversation:
            screen.append({"kind": "customer", "language": language, "text": message["question"]})
        screen += [mark_language(piece, language, message["language"], of_shop) for piece in cut(message)]
        written += [
            {"message": place, "sentence": one["sentence"].strip(), "fate": logs.say_fate(one)}
            for one in message["sentences"]
        ]
    return {
        "number": numbered.number,
        "code": numbered.code,
        "shop": numbered.shop_id,
        "shop_language": of_shop,
        "language": language,
        "is_on_rules": sheet.is_on_rules(answer),
        # Each message of a conversation is on one line. A question alone can have more than one.
        "messages": answer["question"].split("\n") if is_conversation else [answer["question"]],
        "asked": len(answer["messages"]),
        "key": answer["question_key"],
        "screen": screen,
        "written": written if sheet.is_on_rules(answer) else [],
    }


def mark_language(piece, question, program, shop):
    """Add the language of its words, chosen as on the screen of an answer: see site/screens/customer-screen.js.

    program: the one in which the program wrote its lines for this message, or None in an old log.
    """
    if piece["kind"] == "no_answer":
        return piece
    of_kind = {"sentence": question} | dict.fromkeys(("card", "delivery_title", "delivery"), program or shop)
    return piece | {"language": of_kind.get(piece["kind"], shop)}


def has_form(data):
    """Does it have exactly these fields, each one with a value that `make_to_grade` can write there?"""
    return (
        fits(data, FIELDS[""])
        and all(fits(answer, FIELDS["answers"]) for answer in data["answers"])
        and all(fits(one, FIELDS["answers.written"]) for answer in data["answers"] for one in answer["written"])
        and all(type(message) is str for answer in data["answers"] for message in answer["messages"])
        and all(is_piece(piece) for answer in data["answers"] for piece in answer["screen"])
        and all(1 <= answer["asked"] <= len(answer["messages"]) for answer in data["answers"])
        and all(answer["is_on_rules"] or not answer["written"] for answer in data["answers"])
    )


def fits(held, fields):
    return (
        type(held) is dict
        and held.keys() == fields.keys()
        and all(type(held[name]) is TYPES[field["type"]] for name, field in fields.items())
        and all(held[name] in CLOSED[name] for name in fields.keys() & CLOSED.keys())
    )


def is_piece(held):
    kind = held.get("kind") if type(held) is dict else None
    return type(kind) is str and kind in PIECES and fits(held, PIECES[kind])
