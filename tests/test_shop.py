import os
import re
import tomllib
from functools import partial
from pathlib import Path

import pytest
from conftest import CATALOG, SETTINGS, ScriptedModel

from priceblind.assistant import Conversation
from priceblind.shop import KNOWN_SETTINGS, LABELS, Shop

REPOSITORY = Path(__file__).resolve().parents[1]
GUIDE = REPOSITORY / "docs/setup.md"
BACK_END = REPOSITORY / "docs/back-end.md"
CLAUDE = '[model]\napi = "anthropic"\nurl = "http://localhost:1/v1"\nname = "test"'


@pytest.mark.parametrize(
    "right, wrong, message",
    [
        ('postcodes = ["75"]', 'postcodes = "75"', "postcodes must be a list of texts"),
        ('postcodes = ["75"]', "postcodes = [75]", "postcodes must be a list of texts"),
        ('postcodes = ["75"]', "postcodes = []", "postcodes must be a list of texts"),
        ("cost = 14.90", 'cost = "14.90"', "cost must be a number"),
        ("cost = 14.90", "cost = true", "cost must be a number"),
        ("cost = 14.90", "cost = -5", "cost must be a number"),
        ("cost = 14.90", "cost = nan", "cost must be a number"),
        ("cost = 14.90", "cost = inf", "cost must be a number"),
        ("cost = 14.90", 'cost = "free"', "0 for a free delivery"),
        ("cost = 14.90", "cost = 14,90", "shop.toml: .* line 8, .* a number with a point"),
        ("cost = 14.90", "", "'cost' is missing in .delivery"),
        ("days = 3", "days = 2.5", "days must be a whole number, like 3, or two between quotes"),
        ("days = 3", 'days = "3"', "days must be a whole number"),
        ("days = 3", 'days = "3-3"', "days must be a whole number"),
        ('name = "Test shop"', "", "'name' is missing at the top"),
        ('name = "Test shop"', 'name = "Test shop"\nmax_age_hours = "48"', "max_age_hours must be a number"),
        ("days = 3", 'days = 3\n[model]\nurl = "http://localhost:1/v1"', "'name' is missing in .model"),
        ("days = 3", 'days = 3\n[model]\nurl = "localhost:1/v1"', "url must be an address"),
        ("days = 3", 'days = 3\n[model]\ntimeout = "60"', "timeout must be a number"),
        ("days = 3", "days = 3\n[model]\ntimeout = 0", "timeout must be a number"),
        ("days = 3", 'days = 3\n[model]\napi = "claude"', "api must be one of openai, anthropic"),
        ("days = 3", "days = 3\n[model]\noptions = { messages = [] }", "options must be names and values"),
        ("days = 3", f"days = 3\n{CLAUDE}\noptions = {{ max_tokens = 0 }}", "must hold max_tokens"),
        ('name = "Test shop"', 'name = "Test shop"\nsite = "www.example.com"', "site must be like"),
        ('name = "Test shop"', 'name = "Test shop"\nsite = "https://example.com/shop"', "site must be like"),
        ('name = "Test shop"', 'name = "Test shop"\nsite = "https://example.com?x"', "site must be like"),
        ('name = "Test shop"', 'name = "Test shop"\nsite = "https://www.café.fr"', "its form in xn--"),
        ('name = "Test shop"', 'name = "Test shop"\ncontact = 199001234', "contact must be a text between quotes"),
        ('name = "Test shop"', 'name = "Test shop"\nlanguage = "de"', "language must be one of en, fr"),
        ('"catalog.csv"', r'"C:\boutique\flux.csv"', "catalog must be a path between quotes, written with /"),
        ('price_example = "1 234,56 €"', "price_example = 1234.56", "price_example must be a text"),
        ("1 234,56 €", "1 234,56 quid", "the currency must be"),
        ("1 234,56 €", "1 234,56 € HT", "a price with VAT included"),
        ("1 234,56 €", "1 234,56 € HTVA", "a price with VAT included"),
        ("1 234,56 €", "€1,234.56 exc. VAT", "a price with VAT included"),
        ("1 234,56 €", "€1,234.56 exclusive of VAT", "a price with VAT included"),
        ("1 234,56 €", "$1,234.56 ex GST", "a price with VAT included"),
        ("1 234,56 €", "€1,234.56 + 20% VAT", "a price with VAT included"),
        ("1 234,56 €", "€1,234.56 (VAT excluded)", "a price with VAT included"),
        ('name = "Test shop"', 'Name = "Test shop"', "unknown setting 'Name'. Accepted here: name, catalog"),
        (SETTINGS[SETTINGS.index("[[delivery]]") :], "[delivery]", "sections that start with \\[\\[delivery"),
        (SETTINGS[SETTINGS.index("[[delivery]]") :], "delivery = [4.90]", "sections that start with \\[\\[delivery"),
    ],
)
def test_a_setting_that_would_mislead_a_customer_is_refused_at_the_start(tmp_path, right, wrong, message):
    (tmp_path / "catalog.csv").write_text(CATALOG, encoding="utf-8")
    (tmp_path / "shop.toml").write_text(SETTINGS.replace(right, wrong), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        Shop(tmp_path / "shop.toml")


def test_the_table_of_the_guide_has_each_setting_of_the_program_and_no_other():
    table = GUIDE.read_text(encoding="utf-8").split("\n## All the settings\n")[1].split("\n## ")[0]
    in_guide = [re.sub(r"[`\[\]]", "", cell) for cell in re.findall(r"^\| (`[^|]+) \|", table, re.M)]
    in_program = [
        f"{section} {name}".strip()
        for section, names in KNOWN_SETTINGS.items()
        for name in names
        if name not in KNOWN_SETTINGS  # a section: the table has its settings
    ]
    assert sorted(in_guide) == sorted(in_program)


def test_the_model_of_the_starter_file_and_of_the_guide_has_the_options_of_the_benchmarks(tmp_path):
    """test_bench_run.py checks these options against what the provider accepts."""
    starter = (REPOSITORY / "priceblind/demo/shop.toml").read_text(encoding="utf-8")
    block = re.search(r"^# \[model\]\n(?:# .+\n)+", starter, re.M)[0]
    turned_on = starter.replace(block, re.sub(r"^# ", "", block, flags=re.M))
    (tmp_path / "shop.toml").write_text(turned_on, encoding="utf-8")
    (tmp_path / "catalog.csv").write_text(CATALOG, encoding="utf-8")
    in_guide = re.search(r"```toml\n(\[model\].+?)```", GUIDE.read_text(encoding="utf-8"), re.S)[1]
    benchmarks = tomllib.loads((REPOSITORY / "benchmarks/models.toml").read_text(encoding="utf-8"))["models"]
    tested = {name: benchmarks["mistral-small-4"][name] for name in ("url", "name", "key_env", "options")}
    assert Shop(tmp_path / "shop.toml").model == tomllib.loads(in_guide)["model"] == tested


@pytest.mark.parametrize(
    "steps, expected",
    [
        (
            [
                ("search_products", {"words": "drill", "order": "cheapest_first"}),
                ("add_up", {"references": "P1, P1"}),
                ("get_delivery", {}),
                ("get_contact", {}),
                "The Corded drill [P1] draws 600 W.",
            ],
            [
                "The Corded drill draws 600 W.",
                *("Cheapest of the 2 products compared", "Corded drill", "64,83\u00a0€"),
                *("Compared with: “Hammer drill”", "https://shop.example/a2", "Flammable dust."),
                "2 × Corded drill = 129,66\u00a0€",
                *("Delivery (France)", "Post: 4,35\u00a0€, 3 days"),
                "Delivery is free from 60 €.",
                "Call 01.",
            ],
        ),
        ([TimeoutError("too late")], [LABELS["en"]["error"], "Call 01."]),
    ],
    ids=["answer", "error"],
)
def test_the_example_for_a_back_end_shows_all_that_the_customer_must_read(
    tmp_path, monkeypatch, capsys, steps, expected
):
    (tmp_path / "shop.toml").write_text(
        """
name = "Test shop"
catalog = "catalog.csv"
price_example = "1 234,56 €"
info = "Delivery is free from 60 €."
contact = "Call 01."
delivers_to = "France"
[[delivery]]
carrier = "Post"
cost = 4.35
days = 3
""",
        encoding="utf-8",
    )
    catalog = """id,title,description,price,consumer_notice,link
A2,Corded drill,600 W,64.83,Flammable dust.,https://shop.example/a2
A3,Hammer drill,800 W,95.20,,
"""
    (tmp_path / "catalog.csv").write_text(catalog, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("priceblind.assistant.Conversation", partial(Conversation, ask=ScriptedModel(*steps)))
    exec(re.search(r"```python\n(.+?)```", BACK_END.read_text(encoding="utf-8"), re.S)[1], {})
    assert capsys.readouterr().out.splitlines() == expected


@pytest.mark.parametrize(
    "example, expected",
    [
        ("1 234,56 €", "1\u00a0290,50\u00a0€"),
        ("1\u202f234,56 €", "1\u00a0290,50\u00a0€"),
        ("€1,234.56", "€1,290.50"),
        ("CHF 1234.56", "CHF\u00a01290.50"),
        ("$1,234.56 CAD", "$1,290.50\u00a0CAD"),
        ("1.234,56 US$", "1.290,50\u00a0US$"),
        ("$1,234.56 + tax", "$1,290.50 + tax"),
        ("€1,234.56 incl. VAT, excl. shipping", "€1,290.50 incl. VAT, excl. shipping"),
    ],
)
def test_a_price_is_written_like_the_example_with_no_line_break_before_its_currency(tmp_path, example, expected):
    (tmp_path / "catalog.csv").write_text(CATALOG, encoding="utf-8")
    (tmp_path / "shop.toml").write_text(SETTINGS.replace("1 234,56 €", example), encoding="utf-8")
    assert Shop(tmp_path / "shop.toml").write_price(1290.5) == expected


@pytest.mark.parametrize("written", ["3-5", " 3 \u2013 5 ", "3 à 5", "3 to 5"])
def test_a_range_of_days_is_always_shown_with_a_hyphen(tmp_path, written):
    (tmp_path / "catalog.csv").write_text(CATALOG, encoding="utf-8")
    (tmp_path / "shop.toml").write_text(SETTINGS.replace("days = 3", f'days = "{written}"'), encoding="utf-8")
    assert [option["days"] for option in Shop(tmp_path / "shop.toml").delivery] == [1, "3-5"]


def test_the_settings_may_start_with_the_mark_of_notepad_but_must_be_in_utf_8(tmp_path):
    (tmp_path / "catalog.csv").write_text(CATALOG, encoding="utf-8")
    (tmp_path / "shop.toml").write_text(SETTINGS, encoding="utf-8-sig")
    assert Shop(tmp_path / "shop.toml").name == "Test shop"
    (tmp_path / "shop.toml").write_text(SETTINGS, encoding="cp1252")
    with pytest.raises(ValueError, match=r"shop\.toml, line 4: .* Save the file again as UTF-8"):
        Shop(tmp_path / "shop.toml")


def test_the_currency_of_the_shop_is_compared_with_the_file(tmp_path):
    (tmp_path / "catalog.csv").write_text("id,title,price\n1,Cup,10 USD\n", encoding="utf-8")
    (tmp_path / "shop.toml").write_text(SETTINGS, encoding="utf-8")
    with pytest.raises(ValueError, match="in USD, but price_example shows"):
        Shop(tmp_path / "shop.toml")


def test_an_old_file_hides_the_prices_but_a_quote_stays_a_quote(tmp_path):
    (tmp_path / "catalog.csv").write_text(CATALOG, encoding="utf-8")
    os.utime(tmp_path / "catalog.csv", (0, 0))
    (tmp_path / "shop.toml").write_text("max_age_hours = 24\n" + SETTINGS, encoding="utf-8")
    shop = Shop(tmp_path / "shop.toml")
    assert shop.price_label(shop.catalog.products["A1"]) == "See the price on the product page"
    assert shop.price_label(shop.catalog.products["A7"]) == "Price on request"


@pytest.mark.parametrize(
    "language, place, heading",
    [
        ("en", "France and Belgium", "Delivery (France and Belgium)"),
        ("fr", "France et Belgique", "Livraison (France et Belgique)"),
        ("en", " ", "Delivery (abroad: ask the shop first)"),
    ],
    ids=["said by the shop", "in French", "left blank"],
)
def test_the_heading_of_the_carriers_says_where_the_shop_delivers(tmp_path, language, place, heading):
    (tmp_path / "catalog.csv").write_text(CATALOG, encoding="utf-8")
    (tmp_path / "shop.toml").write_text(
        f'language = "{language}"\ndelivers_to = "{place}"\n{SETTINGS}', encoding="utf-8"
    )
    assert Shop(tmp_path / "shop.toml").labels["delivery"] == heading


def shop_with(tmp_path, line):
    (tmp_path / "catalog.csv").write_text(CATALOG, encoding="utf-8")
    (tmp_path / "shop.toml").write_text(line + "\n" + SETTINGS, encoding="utf-8")
    return Shop(tmp_path / "shop.toml")


EN = "You are talking to an AI. Do not write sensitive data, such as your health. "
FR = "Vous parlez à une IA. N’écrivez pas de données sensibles, comme votre santé. "


@pytest.mark.parametrize(
    "line, notice",
    [
        (
            "",
            EN + "The shop writes the prices, not the AI.",
        ),
        (
            'language = "fr"',
            FR + "C’est la boutique qui affiche les prix, pas l’IA.",
        ),
        (
            'language = "fr"\nnotice = "Elle lit notre catalogue."',
            FR + "Elle lit notre catalogue.",
        ),
        (
            'notice = "Say <b>hi</b>, \\"quoted\\"\\nsecond line"',
            EN + 'Say <b>hi</b>, "quoted" second line',
        ),
        (
            'notice = "You are talking to a person."',
            EN + "You are talking to a person.",
        ),
    ],
    ids=[
        "by default",
        "French by default",
        "set in French",
        "markup and line break as text",
        "cannot remove it",
    ],
)
def test_the_notice_always_says_that_it_is_an_ai_and_asks_for_no_sensitive_data(tmp_path, line, notice):
    assert shop_with(tmp_path, line).labels["notice"] == notice


@pytest.mark.parametrize("value", ['""', '"  "', "3"])
def test_an_empty_notice_or_not_a_text_stops_the_program(tmp_path, value):
    with pytest.raises(ValueError, match="notice must be a text between quotes, not empty"):
        shop_with(tmp_path, f"notice = {value}")


def test_each_language_has_the_same_labels():
    assert LABELS["fr"].keys() == LABELS["en"].keys()


def price_answer(folder, question, example="1 234,56 €", language="en", price="1449.00"):
    """What the program says of the price of its only product. The numbers in its name and description are no price."""
    (folder / "catalog.csv").write_text(
        f"id,title,description,price\n1,City bike 400,10 speeds and 2 lights,{price}\n", encoding="utf-8"
    )
    (folder / "shop.toml").write_text(
        f'language = "{language}"\n{SETTINGS.replace("1 234,56 €", example)}', encoding="utf-8"
    )
    shop = Shop(folder / "shop.toml")
    product = shop.catalog.products["1"]
    return shop.price_answer(product, product.price, question)


@pytest.mark.parametrize(
    "language, question, sentence",
    [
        (
            "en",
            "Is it 1 200 €?",
            "The price of “City bike 400” is 1\u00a0449,00\u00a0€,"
            " more than the 1\u00a0200,00\u00a0€ of your question.",
        ),
        (
            "fr",
            "Est-il à 1 200 € ?",
            "Le prix de «\u00a0City bike 400\u00a0» est de 1\u00a0449,00\u00a0€,"
            " soit plus que les 1\u00a0200,00\u00a0€ de votre question.",
        ),
        (
            "fr",
            "J’ai 2 000 €, est-ce un bon choix ?",
            "Le prix de «\u00a0City bike 400\u00a0» est de 1\u00a0449,00\u00a0€,"
            " soit moins que les 2\u00a0000,00\u00a0€ de votre question.",
        ),
        ("fr", "Il est à 1 449 € ?", "Le prix de «\u00a0City bike 400\u00a0» est de 1\u00a0449,00\u00a0€."),
    ],
    ids=["in English", "in French", "in French, a budget", "in French, the right price"],
)
def test_the_price_is_given_in_the_language_of_the_shop(tmp_path, language, question, sentence):
    assert price_answer(tmp_path, question, language=language) == sentence


@pytest.mark.parametrize(
    "question, compared",
    [
        ("1200€?", "more than the 1 200,00 € of"),
        ("€1200?", "more than the 1 200,00 € of"),
        ("Is it 1\u202f200,00 €?", "more than the 1 200,00 € of"),
        ("Does it cost 1200 euros?", "more than the 1 200,00 € of"),
        ("Is it 1 449,01 €?", "less than the 1 449,01 € of"),
        ("Is it 1449,00 €?", "is 1 449,00 €."),
        ("1 200 € TTC ?", "more than the 1 200,00 € of"),
        ("The City bike 400 à 1 200 €?", "more than the 1 200,00 € of"),
        ("With its 10 speeds, 1 200 €?", "more than the 1 200,00 € of"),
    ],
    ids=[
        "no space",
        "currency before",
        "a narrow space",
        "currency in words",
        "one cent more",
        "the right price",
        "with VAT",
        "after the number of the model",
        "beside a figure of the description",
    ],
)
def test_an_amount_is_read_in_each_usual_form(tmp_path, question, compared):
    assert compared in price_answer(tmp_path, question).replace("\u00a0", " ")


@pytest.mark.parametrize(
    "question",
    [
        "Is it 1200?",
        "Is it 1200 € or 1300 €?",
        "Is it 1200 or 1300 €?",
        "Is it 1200-1300 €?",
        "Is it 1200 € or two thousand euros?",
        "Is it 1200€50?",
        "Is it 99 €/kg?",
        "Is it 99 € a month?",
        "Il est à 99 € par mois ?",
        "3 City bike 400 for 1200 €?",
        "Is it 1200 € for 2 of them?",
        "Three of them for 1200 €?",
        "Is it 2 x 600 €?",
        "Is it 1'200 €?",
        "Is it 1,200 €?",
        "Is it 1200 € HT?",
        "Is it 1200 € before tax?",
        "Il est à 1200 € sans TVA ?",
        "Is it $1200?",
        "The City bike 400 200 €?",
    ],
    ids=[
        "no currency",
        "two amounts",
        "two numbers and one currency",
        "a range",
        "an amount in words",
        "cents after the currency",
        "a price for a unit",
        "a price for a unit in words",
        "a price for a unit in French words",
        "several items",
        "as many items as a figure of the description",
        "several items in words",
        "a number of times",
        "an unknown sign in the thousands",
        "a comma that may be a decimal one",
        "without VAT",
        "without VAT, in words",
        "without VAT, in French words",
        "another currency",
        "a model number that may be thousands",
    ],
)
def test_nothing_is_compared_when_the_amount_is_not_certain(tmp_path, question):
    assert price_answer(tmp_path, question) == ""


@pytest.mark.parametrize(
    "price, question, is_compared",
    [
        ("1449.00 CAD", "Is it $1,200.00?", True),
        ("1449.00 CAD", "Is it $1,200.00 US?", False),
        ("1449.00", "Is it 1200 USD?", False),
    ],
    ids=["the dollar of the shop", "another dollar", "a shop that does not say which dollar"],
)
def test_a_dollar_is_compared_only_with_the_same_dollar(tmp_path, price, question, is_compared):
    assert bool(price_answer(tmp_path, question, example="$1,234.56", price=price)) == is_compared


@pytest.mark.parametrize(
    "lines, line",
    [
        (["1,Gloves,out_of_stock,g,,S", "2,Gloves,in_stock,g,,L"], "In stock in another version: “L”"),
        (["1,Gloves,in_stock,g,,S", "2,Gloves,in_stock,g,,L"], ""),
        (["1,Gloves,preorder,g,,S", "2,Gloves,in_stock,g,,L"], ""),
        (["1,Gloves,out_of_stock,g,,S", "2,Gloves,,g,,L", "3,Gloves,2 weeks,g,,XL", "4,Gloves,out_of_stock,g,,M"], ""),
        (["1,Gloves,out_of_stock,,,S", "2,Gloves,in_stock,,,L"], ""),
        (["1,Gloves,out_of_stock,g,,", "2,Gloves,in_stock,g,,"], ""),
        (
            ["1,Mug,out_of_stock,g,slate blue,", "2,Mug,in_stock,g,light blue,"],
            "In stock in another version: “light blue”",
        ),
        (["1,Blue mug,out_of_stock,g,,", "2,Red mug,in_stock,g,,"], "In stock in another version: “Red mug”"),
        (["1,Mug,out_of_stock,g,red,", "2,Mug,in_stock,g,,"], "In stock in another version: “Mug”"),
        (['1,"Shoe, Red, 42",out_of_stock,g,,', '2,"Shoe, red, 42",in_stock,g,,'], ""),
        (
            ["1,Gloves,out_of_stock,g,red,S", "2,Gloves,in_stock,g,blue,L", "3,Gloves,in_stock,g,blue,S"],
            "In stock in another version: “blue, S”, “blue, L”",
        ),
    ],
    ids=[
        "sold out",
        "in stock",
        "can be ordered",
        "no other version is surely in stock",
        "not the same product",
        "a title that says no difference",
        "a colour of two words",
        "titles without a comma",
        "a title without the colour",
        "the same title in other capitals",
        "the same size first",
    ],
)
def test_only_a_version_that_is_sold_out_names_the_ones_in_stock(open_shop, lines, line):
    shop = open_shop("\n".join(["id,title,availability,item_group_id,color,size", *lines, ""]))
    assert shop.versions_in_stock(shop.catalog.products["1"]) == line


@pytest.mark.parametrize(
    "language, count, end",
    [
        ("en", 10, "“colour 009”, “colour 010”"),
        ("en", 11, "“colour 009”, “colour 010” and 1 more"),
        ("fr", 11, "«\u00a0colour 009\u00a0», «\u00a0colour 010\u00a0» et 1 autre"),
        ("fr", 30, "«\u00a0colour 009\u00a0», «\u00a0colour 010\u00a0» et 20 autres"),
    ],
)
def test_many_versions_in_stock_are_counted_when_the_room_is_full(open_shop, language, count, end):
    colours = [f"{number},Mug,in_stock,mug,colour {number:03}" for number in range(1, count + 1)]
    shop = open_shop(
        "\n".join(["id,title,availability,item_group_id,color", "0,Mug,out_of_stock,mug,red", *colours, ""])
    )
    shop.labels = LABELS[language]
    assert shop.versions_in_stock(shop.catalog.products["0"]).endswith(end)


@pytest.mark.parametrize(
    "names, line",
    [
        (["Mug", "Cup", "Mug"], "2 × “Mug”, “Cup”"),
        (["Mug " * 45, "Cup", "Cup", "Bowl"], f"“{('Mug ' * 45).strip()}” and 3 more"),
    ],
    ids=["the same name twice", "a name longer than the room"],
)
def test_each_product_compared_is_named_or_counted(open_shop, names, line):
    rows = [f"{number},{name}" for number, name in enumerate(names)]
    shop = open_shop("\n".join(["id,title", *rows, ""]))
    assert shop.compared_with(list(shop.catalog.products.values())) == f"Compared with: {line}"
