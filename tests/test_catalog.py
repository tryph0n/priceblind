import csv
import os
import threading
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


# --- Reading ---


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


def test_running_sale(tmp_path):
    text = "id;title;price;sale price;sale price effective date\n1;Cup;15,00;12,50;2020-01-01/2999-01-01\n"
    assert products(write(tmp_path, "a.csv", text))[0].price == Decimal("12.50")


def test_a_sale_lasts_until_the_end_of_its_last_day(tmp_path):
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
    assert shop.price_label(product) == "From 12,50 €"
    shop.catalog.products[product.id] = product
    conversation = Conversation(shop, None)
    assert "no single public price" in conversation.add_up(Turn(), conversation.reference(product))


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


def test_one_damaged_letter_does_not_garble_the_whole_shop(tmp_path):
    path = tmp_path / "a.csv"
    path.write_bytes("id,title,price\n1,Café,10\n2,Thé,10\n".encode()[:-7] + b"\xc3,10\n")
    with pytest.raises(ValueError, match="damaged"):
        load(str(path))
    path.write_bytes("id,title,price\n1,Café SÃO,10\n".encode("cp1252"))
    assert products(str(path))[0].title == "Café SÃO"


@pytest.mark.parametrize("unclear", ["1,299", "1.299", "from 12", "12 50", "-5"])
def test_an_unclear_price_is_refused(unclear):
    with pytest.raises(ValueError):
        to_price(unclear, "test")


@pytest.mark.parametrize("bad_line", ["20,Mug,oops", "0,Mug,10", "20,Mug", "20,Mug,with,commas,10"])
def test_a_few_bad_lines_are_left_out_and_reported(tmp_path, bad_line):
    good = [f"{i},Cup {i},10" for i in range(20)]
    kept, problems = load(write(tmp_path, "a.csv", "\n".join(["id,title,price", *good, bad_line, ""])))
    assert len(kept) == 20 and len(problems) == 1


def test_empty_spreadsheet_lines_are_ignored(tmp_path):
    assert load(write(tmp_path, "a.csv", "id,title,price\n1,Cup,10\n,,\n,,\n"))[1] == []


@pytest.mark.parametrize("name, separator", [("a.tsv", "\t"), ("a.csv", ","), ("a.txt", "\t")])
def test_an_interrupted_export_is_refused(tmp_path, name, separator):
    """2089.37 cut after two characters would be a perfectly valid price of 20."""
    with pytest.raises(ValueError, match="may be cut"):
        load(write(tmp_path, name, "id,title,price\n1,Cup,10\n2,Machine,20".replace(",", separator)))


@pytest.mark.parametrize(
    "text, message",
    [
        ("id,title,price\n1,Cup,10 EUR\n2,Mug,12 USD\n", "several currencies"),
        ('id\ttitle\tprice\n5\t"Retro mug\t12.00\n6\tMonitor 19"\t189.00\n', "quote|expected after"),
    ],
)
def test_a_file_that_would_give_wrong_prices_is_refused(tmp_path, text, message):
    with pytest.raises((ValueError, csv.Error), match=message):
        load(write(tmp_path, "a.csv", text))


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
    gloves = products(write(tmp_path, "a.csv", "id,title,price,size\n1,Leather gloves,12,S\n2,Leather gloves,16,L\n"))
    assert [p.title for p in gloves] == ["Leather gloves, S", "Leather gloves, L"]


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


def test_french_elisions(tmp_path):
    found, exact = Catalog(write(tmp_path, "a.csv", "id,title,price\n1,Aspirateur d'atelier,90\n")).search(
        "l'aspirateur"
    )
    assert exact and found


def test_a_file_with_many_bad_lines_is_refused(tmp_path):
    with pytest.raises(ValueError, match="1 bad lines out of 2"):
        load(write(tmp_path, "a.csv", "id,title,price\n1,Cup,10\n2,Mug,oops\n"))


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


# --- Searching ---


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


def test_colours_of_one_product_count_once(shop):
    assert titles(shop.catalog.search("gloves")) in (["Red gloves"], ["Blue gloves"])


def test_a_wrong_category_does_not_make_the_shop_look_empty(shop):
    assert titles(shop.catalog.search("corded drill", category="Gloves"))[0] == "Corded drill"
    assert titles(shop.catalog.search("perceuse", category="Drills")) == [
        "Cordless drill 18V",
        "Corded drill",
        "Old drill",
    ]
    assert shop.catalog.search(category="Perceuses")[1] is False


def test_the_category_counts_even_when_some_words_are_unknown(shop):
    result, exact = shop.catalog.search("quiet drill for beginners", category="Drills", order="cheapest_first")
    assert [p.category for p in result] == ["Drills"] * 3 and not exact


def test_products_named_in_a_sentence(shop):
    assert [p.id for p in shop.catalog.named_in("How much is the cordless 18v drill?")] == ["A1"]
    assert shop.catalog.named_in("Which drill do you suggest?") == []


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


def test_search_survives_strange_words(shop):
    for words in ('"', "drill* OR (", "NEAR", "l'été", "", "\u2603"):
        shop.catalog.search(words)
