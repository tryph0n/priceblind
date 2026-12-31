import os
import threading
import time
from decimal import Decimal

import pytest

from priceblind import catalog
from priceblind.assistant import Conversation, Turn
from priceblind.catalog import Catalog, load, to_price


def write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def products(path):
    return list(load(path)[0].values())


def titles(result):
    return [product.title for product in result[0]]


def test_google_xml_feed(tmp_path):
    [product] = products(
        write(
            tmp_path,
            "feed.xml",
            """<?xml version="1.0"?>
      <rss version="2.0" xmlns:g="http://base.google.com/ns/1.0"><channel><title>Shop</title><item>
        <g:id>12</g:id><title>Caf&#233; &amp;amp; cup</title><description>&lt;p&gt;Nice&lt;/p&gt;</description><g:mpn/>
        <g:price>15.00 EUR</g:price><g:sale_price>12.50 EUR</g:sale_price>
        <g:sale_price_effective_date>2020-01-01T00:00+0100/2020-02-01T00:00+0100</g:sale_price_effective_date>
        <g:availability>in stock</g:availability><g:color>red</g:color></item></channel></rss>""",
        )
    )
    assert (product.title, product.description, product.availability) == (
        "Café & cup, red",
        "Nice Color: red.",
        "in_stock",
    )
    assert product.price == Decimal("15.00")  # the sale ended in 2020


def test_an_xml_description_with_tags_that_are_not_escaped_is_read_to_its_end(tmp_path):
    text = """<rss><item><id>1</id><title>Hook</title>
        <description>Steel. <ul><li>Max load <b>100 kg</b></li><li>Bare: 80 kg</li></ul> Dry it.</description>
        </item></rss>"""
    [hook] = products(write(tmp_path, "a.xml", text))
    assert hook.description == "Steel. Max load 100 kg Bare: 80 kg Dry it."


def test_atom_feed_keeps_its_links(tmp_path):
    [product] = products(
        write(
            tmp_path,
            "feed.xml",
            """<feed xmlns="http://www.w3.org/2005/Atom"><entry>
      <id>1</id><title>Cup</title><link href="https://example.com/1"/></entry></feed>""",
        )
    )
    assert product.link == "https://example.com/1"


@pytest.mark.parametrize(
    "name, text",
    [
        (
            "a.csv",
            'id,title,consumer_notice,Consumer Notice\n1,Pan,"safety_warning:""Hot, very: 60 °C""",Contains nuts\n',
        ),
        (
            "a.txt",
            'id\ttitle\tconsumer_notice\tconsumer_notice\n1\tPan\t"safety_warning":"Hot, very: 60 °C"\tContains nuts\n',
        ),
        (
            "a.tsv",
            "id\ttitle\tconsumer_notice\tconsumer_notice\n1\tPan\tsafety_warning:Hot, very: 60 °C\tContains nuts\n",
        ),
        (
            "a.xml",
            """<rss xmlns:g="http://base.google.com/ns/1.0"><item><g:id>1</g:id><title>Pan</title>
            <g:consumer_notice>
              <g:notice_type>safety_warning</g:notice_type>
              <g:notice_message>&lt;b&gt;Hot&lt;/b&gt;, <i>very</i>: 60 °C</g:notice_message>
            </g:consumer_notice>
            <g:Consumer_Notice><![CDATA[Contains <b>nuts</b>]]></g:Consumer_Notice></item></rss>""",
        ),
    ],
    ids=["csv", "text file of Google", "mysql", "xml"],
)
def test_a_product_keeps_each_of_its_safety_texts(tmp_path, name, text):
    [pan] = products(write(tmp_path, name, text))
    assert pan.safety_texts == [("safety_warning", "Hot, very: 60 °C"), ("", "Contains nuts")]


@pytest.mark.parametrize(
    "name, text, texts",
    [
        (
            "a.csv",
            'id,title,consumer_notice,brand\n1,Pan,"safety_warning":"Hot, even after ""one"" hour",Acme\n',
            [("safety_warning", 'Hot, even after "one" hour')],
        ),
        (
            "a.csv",
            'id,title,consumer_notice\n1,Pan,"safety_warning:""Hot, very"",\nlegal_disclaimer:""Read it.\nTwice"""\n',
            [("safety_warning", "Hot, very"), ("legal_disclaimer", "Read it.\nTwice")],
        ),
        (
            "a.txt",
            'id\ttitle\tconsumer_notice\n1\tPan\t"safety_warning":"Hot","legal_disclaimer":"Read it"\n',
            [("safety_warning", "Hot"), ("legal_disclaimer", "Read it")],
        ),
        ("a.csv", 'id,title,consumer_notice\n1,Pan,"safety_warning":Hot\n', [("safety_warning", "Hot")]),
    ],
    ids=[
        "comma and quote",
        "several lines, from a spreadsheet",
        "several in one cell",
        "text without quotes",
    ],
)
def test_a_cell_in_the_form_of_google_is_read_whole(tmp_path, name, text, texts):
    [pan] = products(write(tmp_path, name, text))
    assert pan.safety_texts == texts


@pytest.mark.parametrize(
    "name, separator, line, problem",
    [
        ("a.tsv", "\t", '20\tPan\tsafety_warning:"Hot\tAcme', "product 21 (20): the safety text may be cut"),
        ("a.csv", ",", '20,Pan,safety_warning:"Hot, even after one hour"', "product 21: too many or too few columns"),
    ],
    ids=["no closing quote in a database", "comma in the text and a cell missing"],
)
def test_a_product_is_left_out_when_its_safety_text_may_be_cut(tmp_path, name, separator, line, problem):
    others = [separator.join([str(i), "Cup", "Fragile", "Acme"]) for i in range(20)]
    header = separator.join(["id", "title", "consumer_notice", "brand"])
    kept, problems, _ = load(write(tmp_path, name, "\n".join([header, *others, line, ""])))
    assert len(kept) == 20 and "20" not in kept
    assert [found[: len(problem)] for found in problems] == [problem]


@pytest.mark.parametrize(
    "rest, problem",
    [
        ("even one minute", "product 32: too many or too few columns"),
        ("milk, nuts, soy, wheat", "product 32 (milk): cannot read the price 'soy'"),
    ],
    ids=["another number of columns", "as many columns, and no price"],
)
def test_a_product_is_left_out_when_a_line_break_cuts_its_safety_text(tmp_path, rest, problem):
    good = [f"{i},Cup {i},10,Fragile" for i in range(30)]
    lines = ["id,title,price,consumer_notice", *good, "30,Pan,20,safety_warning:Never leave it on", rest, ""]
    kept, problems, _ = load(write(tmp_path, "a.csv", "\n".join(lines)))
    assert list(kept) == [str(i) for i in range(30)]
    assert problems[0].startswith("product 31 (30): a line break may cut the safety text")
    assert problems[1].startswith(problem)


def test_a_line_with_only_a_safety_text_is_a_faulty_line_and_not_an_empty_one(tmp_path):
    good = [f",{i},Cup {i}," for i in range(30)]
    lines = ["consumer_notice,id,title,consumer_notice", *good, ",30,Pan,Never leave it on", "even one minute", ""]
    kept, problems, _ = load(write(tmp_path, "a.csv", "\n".join(lines)))
    assert "30" not in kept and len(problems) == 2


def test_a_right_product_left_out_does_not_count_as_a_bad_line(tmp_path):
    lines = [f"{i},Cup {i},{'oops' if i in (5, 9) else 10},Fragile" for i in range(20)]
    kept, problems, _ = load(write(tmp_path, "a.csv", "\n".join(["id,title,price,consumer_notice", *lines, ""])))
    assert len(kept) == 16 and len(problems) == 4


def test_a_faulty_product_of_an_xml_feed_takes_no_other_one_with_it(tmp_path):
    item = "<item><id>{}</id><title>Cup</title><price>{}</price><consumer_notice>Fragile</consumer_notice></item>"
    items = [item.format(i, 10) for i in range(20)] + [item.format(20, "oops")]
    kept, problems, _ = load(write(tmp_path, "a.xml", f"<rss>{''.join(items)}</rss>"))
    assert len(kept) == 20 and len(problems) == 1


def test_an_xml_notice_keeps_its_signs_and_its_tags(tmp_path):
    text = """<rss><item><id>1</id><title>Marbles</title><consumer_notice>
        <Notice_Type>Age &lt; 3</Notice_Type>
        <notice_message>Small parts <img xml:lang="en" alt='Read "Choking"'/></notice_message>
        </consumer_notice></item></rss>"""
    [marbles] = products(write(tmp_path, "a.xml", text))
    assert marbles.safety_texts == [("Age < 3", """Small parts <img lang="en" alt='Read "Choking"'></img>""")]


@pytest.mark.parametrize(
    "start, price", [("2020-01-01", "12.50"), ("2998-01-01", "15.00")], ids=["running", "not started"]
)
def test_a_sale_gives_its_price_once_it_has_started(tmp_path, start, price):
    text = f"id;title;price;sale price;sale price effective date\n1;Cup;15,00;12,50;{start}/2999-01-01\n"
    assert products(write(tmp_path, "a.csv", text))[0].price == Decimal(price)


@pytest.fixture
def french_clock(monkeypatch):
    monkeypatch.setenv("TZ", "Europe/Paris")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


@pytest.mark.usefixtures("french_clock")
def test_a_sale_lasts_until_the_end_of_its_last_day_in_utc(tmp_path):
    [product] = products(
        write(
            tmp_path,
            "a.csv",
            "id,title,price,sale_price,sale_price_effective_date\n1,Cup,15,12,2026-01-01/2026-01-31\n",
        )
    )
    assert product.sale_dates[1].isoformat() == "2026-01-31T23:59:59+00:00"


def test_a_product_with_several_prices(tmp_path, shop):
    [product] = products(write(tmp_path, "b.csv", "id,title,price,price_is_from\n1,Cup,12.5,yes\n"))
    assert shop.price_label(product) == "From 12,50\u00a0€"
    shop.catalog.products[product.id] = product
    conversation = Conversation(shop, None)
    assert "no single public price" in conversation.add_up(Turn(end=0), conversation.reference(product))


@pytest.mark.parametrize(
    "price, sale, shown",
    [
        ("15", "99", "15,00\u00a0€"),
        ("", "8", "Price on request"),
    ],
    ids=["sale above", "sale alone"],
)
def test_only_a_sale_below_the_normal_price_is_shown(tmp_path, shop, price, sale, shown):
    [cup] = products(write(tmp_path, "b.csv", f"id,title,price,sale_price\n1,Cup,{price},{sale}\n"))
    assert shop.price_label(cup) == shown


def test_a_price_of_zero_is_shown_as_on_request(tmp_path, shop):
    [cup] = products(write(tmp_path, "b.csv", "id,title,price\n1,Cup,0.00\n"))
    assert shop.price_label(cup) == "Price on request"


def test_mysql_batch_export(tmp_path):
    cup, gate = products(
        write(
            tmp_path,
            "a.tsv",
            'id\ttitle\tdescription\tprice\n1\t"Big" cup\tline 1\\nline 2 \\\\ end\t12.5000\n2\tGate\t\tNULL\n',
        )
    )
    assert (cup.title, cup.description, cup.price) == ('"Big" cup', "line 1 line 2 \\ end", Decimal("12.50"))
    assert gate.price is None


def test_a_file_saved_by_a_french_spreadsheet(tmp_path):
    path = tmp_path / "a.csv"
    path.write_bytes("id;title;price;size\n1;Échelle à crinoline;1 299,00 €;3 m\n".encode("cp1252"))
    [ladder] = products(str(path))
    assert (ladder.title, ladder.price) == ("Échelle à crinoline, 3 m", Decimal("1299.00"))


@pytest.mark.parametrize(
    "name, encoding, text",
    [
        ("unicode_text.txt", "utf-16", "id\ttitle\tprice\n1\tÉchelle 3 m\t99,00\n"),
        ("quoted.tsv", "utf-8", '"id"\t"title"\t"price"\n"1"\t"Échelle 3 m"\t"99,00"\n'),
    ],
)
def test_other_files_of_spreadsheets_and_feed_modules(tmp_path, name, encoding, text):
    (tmp_path / name).write_text(text, encoding=encoding)
    [ladder] = products(str(tmp_path / name))
    assert (ladder.id, ladder.title, ladder.price) == ("1", "Échelle 3 m", Decimal("99.00"))


@pytest.mark.parametrize(
    "content",
    [
        "id,title,price\n1,Café,10\n2,Th".encode() + b"\xc3,10\n",
        "id,title,price\n1,Küche,10\n".encode("cp850"),
        b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1\0\0\n",
    ],
    ids=["a letter cut in two", "MS-DOS", "Excel"],
)
def test_a_file_with_letters_that_cannot_be_read_is_refused(tmp_path, content):
    (tmp_path / "a.csv").write_bytes(content)
    with pytest.raises(ValueError, match=r"a\.csv: damaged letters, .* CSV UTF-8"):
        load(str(tmp_path / "a.csv"))


def test_the_letters_of_a_windows_file_are_not_taken_for_damaged_ones(tmp_path):
    (tmp_path / "a.csv").write_bytes("id,title,price\n1,Café SÃO,10\n".encode("cp1252"))
    assert products(str(tmp_path / "a.csv"))[0].title == "Café SÃO"


@pytest.mark.parametrize(
    "text, price",
    [
        ("€15.00", "15.00"),
        ("EUR 15,00", "15.00"),
        ("£1,299.00", "1299.00"),
        ("1.234.567,8 €", "1234567.8"),
        ("15,00 TTC", "15.00"),
        ("15,00 € TTC", "15.00"),
    ],
)
def test_a_clear_price_is_read_whatever_the_country(text, price):
    assert to_price(text, "test") == Decimal(price)


@pytest.mark.parametrize(
    "unclear",
    [
        "1,299",
        "1.299",
        "€1,299",
        "12,99.00",
        "from 12",
        "DES 12",
        "15,00 NET",
        "15,00 € HT",
        "15,00 PLN",
        "12 50",
        "-5",
    ],
    ids=[
        "thousands or decimals",
        "dot thousands or decimals",
        "currency, thousands or decimals",
        "two separators",
        "word before",
        "other word before",
        "net",
        "excluding tax",
        "other currency",
        "space inside",
        "negative",
    ],
)
def test_an_unclear_price_is_refused(unclear):
    with pytest.raises(ValueError, match="cannot read the price"):
        to_price(unclear, "test")


@pytest.mark.parametrize("bad_line", ["20,Mug,oops", "0,Mug,10", "20,Mug", "20,Mug,with,commas,10"])
def test_a_few_bad_lines_are_left_out_and_reported(tmp_path, bad_line):
    good = [f"{i},Cup {i},10" for i in range(20)]
    kept, problems, _ = load(write(tmp_path, "a.csv", "\n".join(["id,title,price", *good, bad_line, ""])))
    assert len(kept) == 20 and len(problems) == 1


def test_a_title_that_shows_nothing_is_refused_as_a_missing_one(tmp_path):
    good = [f"{i},Cup {i},10" for i in range(20)]
    _, problems, _ = load(write(tmp_path, "a.csv", "\n".join(["id,title,price", *good, "20,<b>\u200b</b>,5", ""])))
    assert problems == ["product 21 (20): 'id' and 'title' are required"]


def test_a_cut_line_is_left_out_also_when_its_safety_text_is_missing(tmp_path):
    good = [f"{i},Cup {i},Hot," for i in range(20)]
    kept, problems, _ = load(
        write(tmp_path, "a.csv", "\n".join(["id,title,consumer_notice,consumer_notice", *good, "20,Mug,Hot", ""]))
    )
    assert "20" not in kept and len(problems) == 1


def test_empty_spreadsheet_lines_are_ignored(tmp_path):
    assert load(write(tmp_path, "a.csv", "id,title,price\n1,Cup,10\n,,\n,,\n"))[1] == []


@pytest.mark.parametrize("name, separator", [("a.tsv", "\t"), ("a.csv", ","), ("a.txt", "\t")])
def test_an_interrupted_export_is_refused(tmp_path, name, separator):
    """2089.37 cut after two characters would be a perfectly valid price of 20."""
    with pytest.raises(ValueError, match="may be cut"):
        load(write(tmp_path, name, "id,title,price\n1,Cup,10\n2,Machine,20".replace(",", separator)))


@pytest.mark.parametrize(
    "name, text, message",
    [
        ("a.csv", "id,title,price\n1,Cup,10 EUR\n2,Mug,12 USD\n", "several currencies"),
        ("a.csv", "id,title,price\n1,Cup,10 CAD\n2,Mug,12 USD\n", "several currencies"),
        ("a.csv", "id,title,price,Price\n1,Cup,10,8\n", "a.csv: 2 columns are called 'price'"),
        ("a.tsv", "id\ttitle\tprice\tprice\n1\tCup\t10\t8\n", "a.tsv: 2 columns are called 'price'"),
        ("a.csv", "", "a.csv: no product found"),
        ("a.xml", "<products><product><id>1</id></product></products>", "a.xml: no product found.* <item> or <entry>"),
        (
            "a.csv",
            'id\ttitle\tprice\n5\t"Retro mug\t12\n6\tMonitor 19"\t189\n',
            "a.csv: a tab inside a value, a quote may be missing",
        ),
        ("a.csv", 'id,title\n1,Cup\n2,"Mug\n3,Pot\n4,"Pan"\n', "a.csv, line 3: .* a quote is written twice"),
        (
            "a.csv",
            'id,title,consumer_notice,cost\n1,Cup,,7\n2,Pan,"safety_warning":"Hot, very,7\n3,Screen 19",Sharp,7\n',
            'a.csv, line 3: the text after "safety_warning": has no closing quote',
        ),
        (
            "a.txt",
            'id\ttitle\tconsumer_notice\n1\tPan\tsafety_warning:"Hot",prop_65:"Lead.\nNot for babies"\n',
            "a.txt, line 2: the text after prop_65: has no closing .* several lines, save the file from a spreadsheet",
        ),
        ("a.xml", "<rss>\n<item><title>Cup & mug</title></item></rss>", "a.xml: broken XML, .*line 2.* cut, .*&amp;"),
        ("a.csv", "sku,name\n1,Cup\n", "'id' and 'title' are required. Columns found: sku, name"),
    ],
)
def test_a_file_that_cannot_be_trusted_is_refused_with_the_reason(tmp_path, name, text, message):
    with pytest.raises(ValueError, match=message):
        load(write(tmp_path, name, text))


@pytest.mark.parametrize(
    "header, lines, column",
    [
        (
            "id,title,price,description,cost",
            ['1,Pan,10.00,"Nice, pan,7.77', '2,Pot,20.00,Lid 12",8.88'],
            "description",
        ),
        (
            "id,title,price,consumer_notice,cost",
            ['1,Pan,10 EUR,"prop65:Do not use,7.77', '2,Pot,20 EUR,Lid 12",8.88'],
            "consumer_notice",
        ),
        (
            "id,title,price,consumer_notice,cost",
            ['1,Pan,10.5,"hazard:""Do not use"",7.77', '2,Pot,20.5,Lid 12",8.88'],
            "consumer_notice",
        ),
        (
            "id;title;description;cost;sale price",
            ['1;Pan;"Nice pan;7;1 299,00', "2;Cup;Small;8;1 399,00", '3;Pot;Lid 12";9;'],
            "description",
        ),
        ("id,title,availability,description", ['1,Pan,In stock,"Nice pan', '2,Pot,In stock,Lid 12"'], "description"),
        ("id,title,description,link", ['1,Pan,"Nice pan,https://a.example/1', '2,Pot,Lid 12",'], "description"),
    ],
    ids=["description", "safety text", "unknown safety type", "price after the text", "stock", "address"],
)
def test_a_lost_closing_quote_that_joins_two_products_is_refused(tmp_path, header, lines, column):
    path = write(tmp_path, "a.csv", "\n".join([header, *lines, ""]))
    with pytest.raises(
        ValueError, match=f"a.csv, line 2: the value of '{column}' seems to hold the start of another product"
    ):
        load(path)


@pytest.mark.parametrize(
    "description",
    [
        "Steel, light.\nLid of 12 cm, glass.",
        "Size,S,M,L\nChest,90,95,100",
        "From 10.00 to 20.00, as you like\nBox, lid, 12.50, bag, spoon",
        "Ref,Size,Price\n7,30 cm,12.50,new\n",
    ],
    ids=[
        "words",
        "a table with as many commas as the columns",
        "a price with other commas",
        "a table of prices with a line break at its end",
    ],
)
def test_a_description_of_several_lines_is_kept_whole(tmp_path, description):
    text = f'id,title,price,description,cost\n1,Pan,10.00,"{description}",7.77\n2,Pot,20.00,Lid,8.88\n'
    pan, pot = products(write(tmp_path, "a.csv", text))
    assert (pan.description, pot.title) == (" ".join(description.split()), "Pot")


@pytest.mark.parametrize(
    "shown, written, accepted",
    [
        ("1 234,56 €", "10 EUR", True),
        ("1 234,56 euros", "10 USD", False),
        ("1 234,56 €", "10 USD", False),
        ("€1,234.56 per cup", "10 EUR", True),
        ("$1,234.56", "10 EUR", False),
        ("$1,234.56", "10 CAD", True),
        ("$1,234.56 CAD", "$10", True),
        ("$1,234.56 CAD", "10 CAD", True),
        ("$1,234.56 CAD", "10 USD", False),
        ("1 234,56 dollars", "10 EUR", False),
        ("US$1,234.56", "10 CAD", False),
        ("1 234,56 $ CA", "10 USD", False),
        ("C$1,234.56", "10 NIO", True),
        ("EC$1,234.56", "10 XCD", True),
    ],
)
def test_only_a_file_that_is_clearly_in_another_currency_is_refused(tmp_path, shown, written, accepted):
    path = write(tmp_path, "a.csv", f"id,title,price\n1,Cup,{written}\n")
    if accepted:
        assert Catalog(path, shown).products["1"].price == 10
    else:
        with pytest.raises(ValueError, match=r"the prices are in .* but price_example shows"):
            Catalog(path, shown)


@pytest.mark.parametrize("first, second", [("€10.00", "15.00 EUR"), ("$10", "15 CAD")])
def test_a_file_may_write_its_currency_in_two_ways(tmp_path, first, second):
    path = write(tmp_path, "a.csv", f"id,title,price\n1,Cup,{first}\n2,Mug,{second}\n")
    assert [product.price for product in products(path)] == [10, 15]


def test_an_unknown_stock_value_does_not_count_as_in_stock(tmp_path):
    text = "id,title,availability\n1,Small cup,2 weeks\n2,Large cup,\n3,Red cup,In stock\n"
    catalog = Catalog(write(tmp_path, "a.csv", text))
    assert sorted(titles(catalog.search("cup", in_stock=True))) == ["Large cup", "Red cup"]
    assert len(titles(catalog.search("cup"))) == 3


@pytest.mark.parametrize(
    "value, expected",
    [
        ("yes", True),
        ("oui", True),
        ("1", True),
        ("no", False),
        ("0", False),
        ("", False),
        ("non", False),
        ("faux", False),
        ("n", False),
    ],
)
def test_a_price_can_be_a_starting_price(tmp_path, value, expected):
    [window] = products(write(tmp_path, "a.csv", f"id,title,price,price_is_from\n1,Window,150,{value}\n"))
    assert window.price_is_from is expected


def test_sizes_are_told_apart_even_when_the_letter_is_in_the_name(tmp_path):
    text = (
        "id,title,size\n1,Leather gloves,S\n2,Leather gloves,L\n3,Men's gloves,S\n4,Polo L'Équipe,L\n"
        "5,Gants d'enfant,Enfant\n"
    )
    assert [p.title for p in products(write(tmp_path, "a.csv", text))] == [
        "Leather gloves, S",
        "Leather gloves, L",
        "Men's gloves, S",
        "Polo L'Équipe, L",
        "Gants d'enfant",
    ]


@pytest.mark.parametrize(
    "description, kept",
    [
        ("<style>.x{color:red}</style>Warm. <script>var a=1;</script>Soft.", "Warm. Soft."),
        ("<STYLE type='text/css'>.x{}", ""),
        ("[vc_row][vc_column_text]Sturdy boot[/vc_column_text][/vc_row]", "Sturdy boot"),
        ('[vc_btn title="Only 15 € &#91;today&#93;" link="a.html"]Buy[/vc_btn]', "Buy"),
        ("[vc_column width=”1/2″]Sturdy[/vc_column][vc_column width=”1/2″]Warm[/vc_column]", "Sturdy Warm"),
        ("[col span= »6″]Warm[/col]", "Warm"),
        ('[button link="a.html"]Buy[/button]', "Buy"),
        ("[et_pb_text /]Pack of [2 pieces] [optional]", "Pack of [2 pieces] [optional]"),
        ("[vc_row css=.a{margin:0}]Warm", "Warm"),
    ],
    ids=[
        "style and script",
        "style never closed",
        "nested codes",
        "attribute with a price and ]",
        "quotes changed by WordPress",
        "quotes changed by WordPress in French",
        "name without an underscore",
        "normal brackets",
        "bare value",
    ],
)
def test_page_builder_codes_and_code_blocks_are_not_words(tmp_path, description, kept):
    quoted = description.replace('"', '""')
    [thing] = products(write(tmp_path, "a.csv", f'id,title,description\n1,Thing,"{quoted}"\n'))
    assert thing.description == kept
    assert not Catalog(write(tmp_path, "b.csv", f'id,title,description\n1,Thing,"{quoted}"\n')).search("row today")[0]


def test_a_smaller_than_sign_is_not_a_web_page(tmp_path):
    [hook] = products(
        write(
            tmp_path, "a.csv", "id,title,price,description\n1,Hook,2,<b>Loads</b> < 5 kg. Not outside. Height > 2 m\n"
        )
    )
    assert hook.description == "Loads < 5 kg. Not outside. Height > 2 m"


@pytest.mark.parametrize("question", ["tamper 58mm", "tamper 58 mm", "58MM tampers"])
def test_a_size_is_found_with_or_without_a_space(tmp_path, question):
    for title in ("Oak tamper 58 mm", "Oak tamper 58mm"):
        found, exact = Catalog(
            write(tmp_path, "a.csv", f"id,title,price\n1,{title},30\n2,Oak tamper 51 mm,30\n")
        ).search(question)
        assert exact and found[0].id == "1"


@pytest.mark.parametrize(
    "title, category, question",
    [
        ("Gamelle pour animaux", "", "gamelle animal"),
        ("Gamelle pour animal", "", "gamelles animaux"),
        ("Couteau de cuisine", "", "couteaux"),
        ("Tuyaux de cuivre", "", "tuyau"),
        ("Jeux de clés", "", "jeu"),
        ("Collier", "Bijoux", "bijou"),
        ("Tool box", "", "boxes"),
    ],
)
def test_a_plural_finds_the_singular_in_both_languages(tmp_path, title, category, question):
    found, exact = Catalog(write(tmp_path, "a.csv", f"id,title,product_type\n1,{title},{category}\n")).search(question)
    assert exact and titles((found, exact)) == [title]


@pytest.mark.parametrize(
    "title, asked",
    [
        ("Aspirateur d'atelier", "l'aspirateur"),
        ("Aspirateur d'atelier", "l\u2019aspirateur"),
        ("Gloves for men", "men's gloves"),
    ],
    ids=["straight apostrophe", "typographic apostrophe", "English ending"],
)
def test_the_letter_next_to_an_apostrophe_is_not_a_word(tmp_path, title, asked):
    found, exact = Catalog(write(tmp_path, "a.csv", f"id,title,price\n1,{title},90\n")).search(asked)
    assert exact and found


def test_a_file_with_many_bad_lines_is_refused(tmp_path):
    with pytest.raises(ValueError, match="1 bad lines out of 3"):
        load(write(tmp_path, "a.csv", "id,title,price,consumer_notice\n1,Cup,10,\n2,Pan,10,Fragile\n3,Mug,oops,\n"))


def test_a_file_with_fewer_products_is_used_and_both_counts_are_logged(tmp_path, caplog):
    path = write(tmp_path, "a.csv", "id,title\n1,Cup\n2,Mug\n3,Plate\n")
    shop_catalog = Catalog(path)
    write(tmp_path, "a.csv", "id,title\n1,Cup\n")
    os.utime(path, (5, 5))
    shop_catalog.search("cup")
    assert titles(shop_catalog.search("mug")) == [] and len(shop_catalog.products) == 1
    assert "1 products, the previous file had 3" in caplog.text


def test_a_file_that_lost_safety_texts_is_logged_with_both_counts(tmp_path, caplog):
    path = write(tmp_path, "a.csv", "id,title,consumer_notice\n1,Cup,Hot\n2,Mug,Hot\n")
    shop_catalog = Catalog(path)
    write(tmp_path, "a.csv", "id,title,consumer_notice\n1,Cup,Hot\n2,Mug,\n")
    os.utime(path, (5, 5))
    shop_catalog.search("cup")
    assert "1 product(s) with a safety text, the previous file had 2" in caplog.text


def test_a_gtin_that_is_no_barcode_is_logged_with_the_first_value(tmp_path, caplog):
    rows = "1,Cup,4006381333931\n2,Mug,\n3,Pan,3.01762E+12\n4,Pot,4006381333932\n"
    Catalog(write(tmp_path, "a.csv", "id,title,gtin\n" + rows))
    assert "2 product(s) with a gtin that is no barcode, so it is ignored (first: 3, '3.01762E+12')" in caplog.text


def test_each_cause_of_left_out_lines_is_logged_with_its_count(tmp_path, caplog):
    good = [f"{i},Cup {i},10" for i in range(100)]
    bad = ["200,Mug,oops", "SKU(1),Mug,nope", "202,Mug", "1,Cup again,10"]
    Catalog(write(tmp_path, "a.csv", "\n".join(["id,title,price", *good, *bad, ""])))
    [line] = [r.getMessage() for r in caplog.records if "left out" in r.getMessage()]
    assert "2 x product 101 (200): cannot read the price 'oops'" in line
    assert "1 x product 103: too many or too few columns" in line
    assert "1 x product 104 (1): this id appears more than once" in line


def test_a_missing_file_is_reported_once(tmp_path, caplog):
    path = write(tmp_path, "a.csv", "id,title\n1,Cup\n")
    catalog = Catalog(path)
    os.remove(path)
    for _ in range(3):
        catalog.search("cup")
    assert caplog.text.count("ignored") == 1


def test_a_new_file_is_loaded_and_a_broken_one_ignored(tmp_path):
    path = write(tmp_path, "a.csv", "id,title,price\n1,Cup,10\n")
    catalog = Catalog(path)
    for change, (content, price) in enumerate(
        [("id,title,price\n1,Cup,11\n", 11), ("id,title,price\n1,Cup,oops\n", 11), ("", 11)]
    ):
        write(tmp_path, "a.csv", content)
        os.utime(path, (change, change))
        catalog.search("cup")
        assert catalog.products["1"].price == price
    os.remove(path)
    assert titles(catalog.search("cup")) == ["Cup"]


def test_a_new_file_with_too_many_tags_inside_each_other_is_ignored_with_its_reason(tmp_path, caplog):
    feed = "<rss><item><id>1</id><title>Cup</title><description>{}</description></item></rss>"
    path = write(tmp_path, "a.xml", feed.format("Steel"))
    catalog = Catalog(path)
    write(tmp_path, "a.xml", feed.format("<b>" * 2000 + "Glass" + "</b>" * 2000))
    os.utime(path, (1, 1))
    assert [cup.description for cup in catalog.search("cup")[0]] == ["Steel"]
    assert "New catalogue ignored, the previous one stays" in caplog.text and "too many tags" in caplog.text


def test_a_new_file_does_not_block_the_searches(tmp_path, monkeypatch):
    path = write(tmp_path, "a.csv", "id,title,price\n1,Cup,10\n")
    shop_catalog = Catalog(path)
    started, finish = threading.Event(), threading.Event()

    def slow_load(path):
        started.set()
        finish.wait(5)
        return load(path)

    monkeypatch.setattr(catalog, "load", slow_load)
    write(tmp_path, "a.csv", "id,title,price\n2,Mug,11\n")
    os.utime(path, (1, 1))
    first = threading.Thread(target=shop_catalog.search, args=["cup"])
    first.start()
    assert started.wait(5) and titles(shop_catalog.search("cup")) == ["Cup"]  # the previous products, at once
    finish.set()
    first.join()
    assert titles(shop_catalog.search("mug")) == ["Mug"]


def test_the_cheapest_drill_is_not_a_box_of_bits(shop):
    assert titles(shop.catalog.search("drill", order="cheapest_first")) == [
        "Old drill",
        "Corded drill",
        "Cordless drill 18V",
    ]
    assert titles(shop.catalog.search("drill", order="dearest_first")) == [
        "Cordless drill 18V",
        "Corded drill",
        "Old drill",
    ]
    assert titles(shop.catalog.search("drill", order="cheapest_first", in_stock=True))[0] == "Corded drill"
    assert titles(shop.catalog.search("drill", category="Bits", order="cheapest_first")) == ["Drill bits"]


def test_the_budget_uses_the_real_prices(shop):
    assert titles(shop.catalog.search("drill", category="Drills", max_price=64.83, order="dearest_first")) == [
        "Corded drill",
        "Old drill",
    ]
    assert titles(shop.catalog.search("gloves", max_price=20)) == ["Red gloves"]
    assert titles(shop.catalog.search("gate", max_price=100)) == []


def test_colours_of_one_product_count_once(shop):
    assert titles(shop.catalog.search("gloves")) in (["Red gloves"], ["Blue gloves"])


@pytest.mark.parametrize(
    "search, shown",
    [
        ({"order": "cheapest_first"}, ["Leather gloves, Navy blue", "Wool gloves, Blue"]),
        ({"max_price": 15}, ["Leather gloves, Navy blue"]),
    ],
    ids=["cheapest", "budget"],
)
def test_prices_are_compared_for_every_version_that_has_the_words(tmp_path, search, shown):
    text = (
        "id,title,color,price,availability,item_group_id\n"
        "1,Leather gloves,Blue,30,in_stock,g\n2,Leather gloves,Navy blue,12,out_of_stock,g\n"
        "3,Wool gloves,Blue,20,in_stock,\n"
    )
    assert titles(Catalog(write(tmp_path, "a.csv", text)).search("blue gloves", **search)) == shown


def test_a_wrong_category_does_not_make_the_shop_look_empty(shop):
    assert titles(shop.catalog.search("corded drill", category="Gloves"))[0] == "Corded drill"
    assert titles(shop.catalog.search("perceuse", category="Drills")) == [
        "Cordless drill 18V",
        "Corded drill",
        "Old drill",
    ]
    assert shop.catalog.search(category="Perceuses")[1] is False


GLOVES = (
    "id,title,product_type,price\n"
    "1,Plain gloves,Gloves,30\n"
    "2,Winter gloves,Gloves > Winter,20\n"
    "3,Kids gloves,Children's gloves,5\n"
    "4,Kids silk gloves,Children's gloves,3\n"
    "5,Deep winter gloves,gloves>winter>deep,25\n"
)


@pytest.mark.parametrize("words", ["gloves", ""], ids=["with words", "without words"])
@pytest.mark.parametrize(
    "wanted", ["Gloves", "GLOVES", "Gloves >", " > gloves "], ids=["exact", "capitals", "empty level", "spaces"]
)
def test_an_exact_category_takes_what_is_under_it_and_no_other_category_with_its_name(tmp_path, words, wanted):
    catalog = Catalog(write(tmp_path, "a.csv", GLOVES))
    for order in ("cheapest_first", "best_match"):
        result = catalog.search(words, category=wanted, order=order)
        assert {p.title for p in result[0]} == {"Plain gloves", "Winter gloves", "Deep winter gloves"}


def test_the_levels_of_a_path_match_with_or_without_spaces_around_the_sign(tmp_path):
    catalog = Catalog(write(tmp_path, "a.csv", GLOVES))
    assert {p.title for p in catalog.search("gloves", category="gloves>winter")[0]} == {
        "Winter gloves",
        "Deep winter gloves",
    }


def test_the_cheapest_of_a_category_is_one_of_its_sub_categories_and_never_of_another_category(tmp_path):
    catalog = Catalog(write(tmp_path, "a.csv", GLOVES))
    assert titles(catalog.search("gloves", category="Gloves", order="cheapest_first"))[0] == "Winter gloves"
    assert (
        titles(catalog.search("gloves", category="gloves > winter", order="dearest_first"))[0] == "Deep winter gloves"
    )


def test_a_category_that_only_has_sub_categories_exists(tmp_path):
    catalog = Catalog(
        write(
            tmp_path,
            "a.csv",
            "id,title,product_type\n1,Kids gloves,Children's gloves\n2,Coat,Wear > Coats\n3,Wear set,Wear sets\n",
        )
    )
    assert titles(catalog.search("", category="Wear")) == ["Coat"]


@pytest.mark.parametrize("order", ["cheapest_first", "best_match"])
def test_a_category_with_no_match_gives_the_nearest_products_and_never_an_exact_result(tmp_path, order):
    catalog = Catalog(write(tmp_path, "a.csv", GLOVES))
    result = catalog.search("silk gloves", category="Gloves", order=order)
    assert [p.title for p in result[0]] != [] and "Kids silk gloves" in titles(result) and result[1] is False


def test_a_part_of_a_name_that_is_no_category_is_looked_for_inside_the_names(tmp_path):
    catalog = Catalog(write(tmp_path, "a.csv", GLOVES))
    assert {p.title for p in catalog.search("gloves", category="Winter")[0]} == {"Winter gloves", "Deep winter gloves"}
    assert titles(catalog.search("gloves", category="Children", order="cheapest_first"))[0] == "Kids silk gloves"
    assert titles(catalog.search("gloves", category=">"))[0] == "Plain gloves"
    assert catalog.search("gloves", category="Nope")[1] is True


@pytest.mark.parametrize("order", ["cheapest_first", "best_match"])
def test_a_budget_still_removes_the_words_that_exist_beyond_it_when_the_category_has_no_match(tmp_path, order):
    text = (
        "id,title,product_type,price\n"
        "1,Plain gloves,Gloves,30\n2,Kids gloves,Children's gloves,5\n3,Silk gloves,Children's gloves,13\n"
    )
    result = Catalog(write(tmp_path, "a.csv", text)).search("silk gloves", category="Gloves", max_price=10, order=order)
    assert result == ([], False)


def test_the_category_counts_even_when_some_words_are_unknown(shop):
    result, exact = shop.catalog.search("quiet drill for beginners", category="Drills", order="cheapest_first")
    assert [p.category for p in result] == ["Drills"] * 3 and not exact


@pytest.mark.parametrize(
    "given, found",
    [("2", "2"), ("g", "3"), ("sold out", "4"), ("6", "6"), ("7", None), ("", None)],
    ids=[
        "an id",
        "a group: a version that can be bought",
        "a group that is sold out",
        "an id that is also a group",
        "unknown",
        "empty",
    ],
)
def test_the_product_of_a_page_is_found_by_its_id_or_its_group(tmp_path, given, found):
    text = (
        "id,title,availability,item_group_id\n"
        "1,Gloves S,out_of_stock,g\n2,Gloves M,out_of_stock,g\n3,Gloves L,in_stock,g\n"
        "4,Hat S,out_of_stock,sold out\n5,Hat M,out_of_stock,sold out\n"
        "8,Scarf S,in_stock,6\n6,Scarf M,out_of_stock,6\n"
    )
    product = Catalog(write(tmp_path, "a.csv", text)).on_page(given)
    assert (product and product.id) == found


def test_products_named_in_a_sentence(shop):
    assert [p.id for p in shop.catalog.named_in("How much is the cordless 18v drill?")] == ["A1"]
    assert shop.catalog.named_in("Which drill do you suggest?") == []


def test_the_m_of_a_contraction_is_not_the_size_of_a_named_product(tmp_path):
    sizes = "".join(f"{size},Alpina leather gloves,{size},gloves\n" for size in ("S", "L", "XL", "XXL", "M"))
    catalog = Catalog(write(tmp_path, "a.csv", f"id,title,size,item_group_id\n{sizes}"))
    assert [p.id for p in catalog.named_in("I'm looking for the Alpina leather gloves")] == ["S", "L", "XL"]


def test_a_kind_of_product_is_not_a_name(tmp_path):
    names = [
        "Dose 54 espresso grinder",
        "Hand grinder",
        "Steel grinder",
        "First espresso machine",
        "Double espresso machine",
    ]
    catalog = Catalog(write(tmp_path, "a.csv", "id,title\n" + "".join(f"{i},{name}\n" for i, name in enumerate(names))))
    assert catalog.named_in("Which grinder can do espresso?") == []
    assert [p.title for p in catalog.named_in("Is the dose 54 grinder loud?")] == ["Dose 54 espresso grinder"]


def test_words_that_match_nothing_are_reported(shop):
    assert shop.catalog.search("zebra") == ([], False)
    assert shop.catalog.search("leather drill")[1] is False


@pytest.mark.parametrize(
    "typed, understood", [("drill* OR (", "drill"), ('"', "")], ids=["around a word", "without a word"]
)
def test_the_signs_of_the_search_language_count_for_nothing(shop, typed, understood):
    assert shop.catalog.search(typed) == shop.catalog.search(understood)


@pytest.mark.parametrize(
    "question, found",
    [
        ("Is this one quiet?", []),
        ("Is this one electric?", []),
        ("Is the Quiet One loud?", ["Quiet One electric grinder"]),
        ("Is this one touch-sensitive?", []),
        ("Is the One Touch opener loud?", ["One Touch opener"]),
    ],
    ids=[
        "a pronoun",
        "a pronoun before a word of the title",
        "a name that ends with one",
        "a pronoun before the word of a title that starts with one",
        "a name that starts with one, by its other words",
    ],
)
def test_one_of_this_one_is_not_the_name_of_a_product(tmp_path, question, found):
    catalog = Catalog(write(tmp_path, "a.csv", "id,title\n1,Quiet One electric grinder\n2,One Touch opener\n"))
    assert [p.title for p in catalog.named_in(question)] == found
