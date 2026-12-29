import pytest
from conftest import ScriptedModel

from priceblind.assistant import Conversation
from priceblind.safety import read_safety_texts


@pytest.mark.parametrize(
    "value, texts",
    [
        ("Warning: hot surface", [("", "Warning: hot surface")]),
        ('Warning: "hot" surface', [("", 'Warning: "hot" surface')]),
        ('Prop_65: "WARNING: the 12"" pan, hot"', [("prop_65", 'WARNING: the 12" pan, hot')]),
        ("prop65:WARNING: lead", [("prop_65", "WARNING: lead")]),
        (
            'safety_warning:"Hot, very",legal_disclaimer:"Read it"',
            [("safety_warning", "Hot, very"), ("legal_disclaimer", "Read it")],
        ),
        (r"safety_warning:WARNING\: hot\, very", [("safety_warning", "WARNING: hot, very")]),
        ('Health_warning:"Keep away"', [("Health_warning", "Keep away")]),
        ("health_warning:Keep away", [("", "health_warning:Keep away")]),
        ("safety_warning:", [("safety_warning", "")]),
        ("", []),
        ("<p>&nbsp;</p>", []),
    ],
    ids=[
        "a text alone",
        "a text alone with quotes",
        "between quotes, as Google writes it",
        "without quotes",
        "several in one cell",
        "Google Sheets",
        "an unknown type",
        "an unknown type without quotes",
        "a type and no text",
        "nothing",
        "HTML without a word",
    ],
)
def test_each_form_of_a_safety_text_is_read(value, texts):
    assert read_safety_texts(value) == texts


@pytest.mark.parametrize(
    "value",
    ['safety_warning:"The "hot" pan"', 'Health_warning:"Keep away'],
    ids=["a quote written once", "no closing quote after an unknown type"],
)
def test_a_text_that_may_be_cut_is_refused(value):
    with pytest.raises(ValueError, match="may be cut"):
        read_safety_texts(value)


@pytest.mark.parametrize(
    "written, shown",
    [
        ("<b>WARNING</b>: hot &amp; <span class='x'>sharp</span>", "WARNING: hot & sharp"),
        ("<p>Hot.</p><p>Sharp.<br/>Heavy.</p>", "Hot.\nSharp.\nHeavy."),
        ('<a href="https://example.com/fire">Read this</a>', "Read this (https://example.com/fire)"),
        ('<a href="https://www.example.com/">www.example.com</a>', "www.example.com"),
        (
            """<a data-href="no" href="https://example.com/l'été 1.pdf">Read this</a>""",
            "Read this (https://example.com/l'été 1.pdf)",
        ),
        ('<a href="https://example.com/fire">Read this', '<a href="https://example.com/fire">Read this'),
        ("https://example.com/s?id=1&region=eu&copyright;", "https://example.com/s?id=1&region=eu&copyright;"),
        ("Never above 10<sup>3</sup> °C, <s>safe</s>", "Never above 10<sup>3</sup> °C, <s>safe</s>"),
        ("Keep a <b and c> d, &lt;60 °C", "Keep a <b and c> d, <60 °C"),
    ],
    ids=[
        "look",
        "lines",
        "link",
        "link that shows its address",
        "address with a space and an apostrophe",
        "link that never ends",
        "not an entity",
        "tags with a meaning",
        "not a tag",
    ],
)
def test_the_html_around_the_words_is_removed_and_no_word_is_lost(written, shown):
    [(_, text)] = read_safety_texts(written)
    assert text == shown


def test_a_text_longer_than_the_limit_of_google_is_read_to_its_end():
    text = "Keep away from fire. " * 100 + "Danger of death."
    assert read_safety_texts(f'safety_warning:"{text}"') == [("safety_warning", text)]


def test_the_customer_reads_the_safety_text_and_the_ai_only_that_there_is_one(open_shop):
    shop = open_shop("""id,title,description,price,item_group_id,consumer_notice
1,Contact glue,"Dries in 5 minutes",9.50,contact,safety_warning:Flammable vapours
2,Contact glue 1 L,"Dries in 5 minutes",29.50,contact,Flammable vapours
""")
    model = ScriptedModel(
        ("search_products", {"words": "glue"}),
        ("get_product", {"reference": "P1"}),
        ("add_up", {"references": "P1"}),
        "Take the Contact glue [P1].",
        "I do not know.",
    )
    conversation = Conversation(shop, model)
    [card] = conversation.ask("A glue?")["products"]
    conversation.ask("Is it dangerous?")
    assert card["safety_texts"] == [{"kind": "Safety warning", "text": "Flammable vapours"}]
    sent = "\n".join(model.sent)
    assert "Contact glue 1 L" in sent and "the website shows it under the product" in sent
    assert "Flammable" not in sent


def test_the_ai_is_not_told_that_a_product_has_no_safety_text(open_shop):
    shop = open_shop("id,title,price,consumer_notice\n1,Wood glue,5.00,\n")
    model = ScriptedModel(("search_products", {"words": "glue"}), "Take the Wood glue [P1].")
    conversation = Conversation(shop, model)
    answer = conversation.ask("A glue?")
    assert answer["text"] == "Take the Wood glue."
    assert answer["products"][0]["safety_texts"] == []
    given = str(conversation.messages[1:])  # without our rules, which name the subject
    assert "Wood glue" in given and "safety" not in given.lower()


def test_a_safety_text_has_the_heading_of_the_shop_for_a_known_type_and_of_the_merchant_for_another(open_shop):
    """The word "error" is also the name of another text of the shop."""
    shop = open_shop("""id,title,consumer_notice,consumer_notice,consumer_notice
1,Pan,prop_65:Lead,error:"Hot",Choking_hazard:"Small parts"
""")
    assert shop.safety_texts(shop.catalog.products["1"]) == [
        {"kind": "California Proposition 65 warning", "text": "Lead"},
        {"kind": "error", "text": "Hot"},
        {"kind": "Choking hazard", "text": "Small parts"},
    ]
