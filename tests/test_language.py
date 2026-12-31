import pytest
from conftest import SETTINGS, ScriptedModel, shop_in

from priceblind.assistant import Conversation
from priceblind.language import language_of
from priceblind.shop import Shop


@pytest.mark.parametrize(
    "question, language",
    [
        ("Is the kettle on sale?", "en"),
        ("Est-ce que la bouilloire est en promotion ?", "fr"),
        ("J’adore !", "fr"),
        ("OK ?", None),
        ("Price ? Prix ?", None),
        ("Avete le tazze blu? M'interessa quel modello.", None),
        ("Un PC i5 made in France ?", None),
        ("Un mug to go ?", None),
        ("Quel siège auto i-Size ?", None),
        ("Un siège i\u2011Size ?", None),
        ("Boite a the ?", None),
        ("Sous vide cooker, aux cable?", None),
        ("Le Creuset ou S'well ?", None),
    ],
    ids=[
        "English",
        "French",
        "only an elision",
        "no usual word",
        "as many of each",
        "words that French and Italian share",
        "English words in a French phrase",
        "a borrowed phrase",
        "an English word with a hyphen",
        "a hyphen that does not break the line",
        "a word of French without its accent",
        "French words in English product names",
        "brands with French words",
    ],
)
def test_the_language_of_a_question_is_the_one_with_the_most_usual_words(question, language):
    assert language_of(question) == language


@pytest.fixture
def kettles(tmp_path):
    """The same shop in either language: the words of the merchant do not change, only `language`."""

    def open_in(language):
        shop_in(
            tmp_path,
            """id,title,product_type,price,availability,item_group_id,consumer_notice
1,Bouilloire des Alpes et du Jura,Kettles,29.90,out_of_stock,kettle,safety_warning:Surface chaude
2,Bouilloire bleue,Kettles,34.90,in_stock,kettle,
3,Kettle for the road,Kettles,49.90,in_stock,,
""",
        )
        head = f'language = "{language}"\ndelivers_to = "France métropolitaine"\ncontact = "Appelez-nous."\n'
        (tmp_path / "shop.toml").write_text(head + SETTINGS, encoding="utf-8")
        return Shop(tmp_path / "shop.toml")

    return open_in


RANKED = ("search_products", {"words": "kettle", "max_price": 60, "order": "cheapest_first"})
IN_ENGLISH = {
    "text": "I have no information from the shop on this point.",
    "note": "Cheapest of the 2 products compared (up to 60,00\u00a0€)",
    "availability": "Out of stock",
    "versions_in_stock": "In stock in another version: “Bouilloire bleue”",
    "compared_with": "Compared with: “Kettle for the road”",
    "kind": "Safety warning",
    "heading": "Delivery (France métropolitaine)",
    "safety": "Warnings and safety information",
    "carrier": "Courier (postcodes that start with 75)",
    "days": "1 day",
}
IN_FRENCH = {
    "text": "Je n’ai pas d’information de la boutique sur ce point.",
    "note": "Le moins cher des 2 produits comparés (jusqu’à 60,00\u00a0€)",
    "availability": "Épuisé",
    "versions_in_stock": "En stock dans une autre version\u00a0: «\u00a0Bouilloire bleue\u00a0»",
    "compared_with": "Comparé avec\u00a0: «\u00a0Kettle for the road\u00a0»",
    "kind": "Avertissement de sécurité",
    "heading": "Livraison (France métropolitaine)",
    "safety": "Avertissements et informations de sécurité",
    "carrier": "Courier (codes postaux qui commencent par 75)",
    "days": "1 jour",
}


@pytest.mark.parametrize(
    "shop_language, question, language, lines, days_for_the_ai",
    [
        ("fr", "What is the warranty, and the delivery of the cheapest kettle under 60 €?", "en", IN_ENGLISH, "1 jour"),
        ("en", "La garantie, et la livraison de la bouilloire la moins chère sous 60 € ?", "fr", IN_FRENCH, "1 day"),
    ],
    ids=["English in a French shop", "French in an English shop"],
)
def test_the_program_writes_in_the_language_of_the_question_and_the_merchant_keeps_his_words(
    kettles, shop_language, question, language, lines, days_for_the_ai
):
    model = ScriptedModel(RANKED, ("get_delivery", {}), "The warranty lasts 10 years.")
    answer = Conversation(kettles(shop_language), model).ask(question)
    card, courier = answer["products"][0], answer["delivery"][0]
    assert {
        "text": answer["text"],
        **{name: card[name] for name in ("note", "availability", "versions_in_stock", "compared_with")},
        "kind": card["safety_texts"][0]["kind"],
        "heading": answer["headings"]["delivery"],
        "safety": answer["headings"]["safety"],
        "carrier": courier["carrier"],
        "days": courier["days"],
    } == lines
    assert (card["title"], card["safety_texts"][0]["text"]) == ("Bouilloire des Alpes et du Jura", "Surface chaude")
    assert (answer["contact"], courier["name"], answer["language"]) == ("Appelez-nous.", "Courier", language)
    # The chat box takes any other kind for a word of the merchant, in the language of the shop.
    assert card["safety_texts"][0]["kind"] in answer["headings"].values()
    assert (card["price"], courier["cost"]) == ("29,90\u00a0€", "14,90\u00a0€")  # the price example of the shop
    assert days_for_the_ai in model.sent[-1]


@pytest.mark.parametrize(
    "questions, language",
    [
        (["OK ?"], "fr"),
        (["Is it quiet?", "OK ?"], "en"),
        (["Is it quiet?", "OK ?", "Elle est à vous ?"], "fr"),
        (["Is it quiet?", "Bouilloire des Alpes et du Jura ?"], "en"),
        (["Does the Bouilloire des Alpes et du Jura whistle?"], "en"),
    ],
    ids=[
        "the shop at the first question",
        "the question before",
        "a customer who changes",
        "the name of a product",
        "a question with the name of a product",
    ],
)
def test_a_question_that_is_not_clear_goes_on_in_the_language_before(kettles, questions, language):
    conversation = Conversation(kettles("fr"), ScriptedModel(*["See below."] * len(questions)))
    assert [conversation.ask(question) for question in questions][-1]["language"] == language


def test_a_question_that_fails_does_not_change_the_language_of_the_talk(kettles):
    conversation = Conversation(kettles("fr"), ScriptedModel("See below.", TimeoutError(), "See below."))
    before = conversation.ask("Is it quiet?")
    with pytest.raises(TimeoutError):
        conversation.ask("Est-elle silencieuse ?")
    assert (before["language"], conversation.ask("OK ?")["language"]) == ("en", "en")


def test_two_talks_at_the_same_time_keep_their_languages(kettles):
    """The French customer asks and is answered while the model works for the English one."""
    shop, french = kettles("fr"), []

    def model(settings, messages, tools):
        if not french:
            french.append(
                Conversation(shop, ScriptedModel(RANKED, "Voir ci-dessous.")).ask("La moins chère sous 60 € ?")
            )
        return english(settings, messages, tools)

    english = ScriptedModel(RANKED, "See below.")
    answers = [Conversation(shop, model).ask("Which one is the cheapest under 60 €?"), *french]
    assert [answer["products"][0]["note"] for answer in answers] == [IN_ENGLISH["note"], IN_FRENCH["note"]]
