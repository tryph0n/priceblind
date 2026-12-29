"""A web or e-mail address comes from the shop, or does not reach the customer."""

import pytest

from priceblind.addresses import unknown_in, without_addresses

WITH_ADDRESSES = """id,title,description,product_type,price,availability
C1,Hammer drill,"Manual at https://maker.example/manual, or www.maker.example/doc, or MAKER.COM.
Mail help@maker.example. Part 1234567890 fits. Shop at maker.io/shop.
after use.Store upright, 6 W @ 4000 K.",Tools www.maker.com / Drills,189.37,in_stock
"""


@pytest.mark.parametrize(
    "text, left",
    [
        ("See http://maker.example/a", "See "),
        ("See https://maker.example/a?b=1.", "See ."),
        ("See www.maker.example", "See "),
        ("Mail help@maker.example now", "Mail now"),
        ("Visit maker.com/guide (maker.io)", "Visit ( )"),
        ("[www.maker.com](https://www.maker.com) and `maker.io`", "[ ]( ) and ` `"),
        ("www.maker.com|M8|12V, www.maker.com—ok… www.maker.com–ok", "|M8|12V, —ok… –ok"),
        ("_maker.com_ and _help@maker.com_", "_ and _"),
        ("See...maker.com or .maker.io", "See... or ."),
        ("Shop maker.co.uk/x", "Shop"),
        ("Part 1234567890 fits", "Part 1234567890 fits"),
        ("6W@4000K.Dimmable, 806lm@2700K.Bulb E27", "6W@4000K.Dimmable, 806lm@2700K.Bulb E27"),
        ("after use.Store upright", "after use.Store upright"),
        ("6 W @ 4000 K", "6 W @ 4000 K"),
        ("Node.js, 3.5mm, Dr.Martens, shop.de", "Node.js, 3.5mm, Dr.Martens, shop.de"),
    ],
    ids=[
        "http",
        "https with the full stop after it",
        "www with any ending",
        "e-mail",
        "a name with a known ending, in small letters, and its path",
        "a link of Markdown and a mark of code",
        "a bar, a dash and an ellipsis are no part of the address",
        "italics with one underscore",
        "a name after a full stop and no space",
        "an ending of two parts",
        "a part number",
        "an at sign for a figure, then a capital: a new sentence",
        "a capital after a missing space",
        "a power and a temperature",
        "names that are no address, and an ending that the filter does not know",
    ],
)
def test_a_description_loses_its_addresses_and_nothing_else(text, left):
    assert " ".join(without_addresses(text).split()) == " ".join(left.split())


@pytest.mark.parametrize(
    "sentence, written, stays",
    [
        ("Read www.my-shop.com/guide.", "www.my-shop.com/guide", True),
        ("Read (https://my-shop.com/guide), please", "www.my-shop.com/guide", True),
        ("Read “my-shop.com/guide”", "www.my-shop.com/guide", True),
        ("Read shop.com", "my-shop.com", False),
        ("Read WWW.MY-SHOP.COM", "my-shop.com/returns", True),
        ("Read https://my-shop.com/", "My-Shop.com", True),
        ("Read my-shop.com/other", "my-shop.com/returns", False),
        ("Write to help@my-shop.com", "help@my-shop.com", True),
        ("Write to other@my-shop.com", "help@my-shop.com", False),
        ("Write to help@gmail.com", "my-shop.com help@my-shop.com", False),
        ("Visit gmail.com", "help@gmail.com", False),
        ("Read maker.example", "", True),
        ("Our guides are on my-shop.co.uk.", "Guides: www.my-shop.co.uk/guides", True),
        ("Read https://my-shop.co.uk/guides.", "my-shop.co.uk/guides", True),
        ("Voyez https://jardin.be.", "Jardin.be", True),
        ("See [www.my-shop.com](https://www.my-shop.com)", "www.my-shop.com", True),
        ("See `www.my-shop.com` or *www.my-shop.com*—it helps…", "www.my-shop.com|04 65", True),
        ("Read _www.my-shop.com_ or _hi@my-shop.com_", "www.my-shop.com hi@my-shop.com", True),
        ("Read _evil.com_", "my-shop.com", False),
        ("Read my-shop.com, hi@my-shop.com.", "my-shop.com.Free coffee, hi@my-shop.com.Free tea", True),
        ("Read my.shop.app.", "my.shop.app", True),
        ("See...evil.com.", "my-shop.com", False),
        ("See evil.co.uk", "my-shop.co", False),
    ],
    ids=[
        "a full stop after the address",
        "a bracket and a comma after the address",
        "a quotation mark after the address",
        "a part of an address is another site",
        "the site alone, in capitals, with a page written",
        "the site with a scheme and a final slash",
        "another page of the site",
        "an e-mail address",
        "another mailbox",
        "an e-mail address of the shop does not bring a site, nor the reverse",
        "the site of a mail provider after its e-mail address",
        "an unusual ending is not an address",
        "the shop wrote an address with an ending of two parts",
        "the shop wrote one page of a site with an ending of two parts",
        "the shop wrote an address with an ending that the filter does not know",
        "a link of Markdown",
        "a mark of code, a star, a dash and an ellipsis",
        "italics with one underscore",
        "another site in italics",
        "a missing space after the address in the settings",
        "an ending that the filter knows, before one that it does not",
        "an address after a full stop with no space",
        "an ending of two parts is not the one of one part",
    ],
)
def test_an_address_of_the_answer_passes_only_when_it_is_the_whole_one_that_the_shop_wrote(sentence, written, stays):
    assert (unknown_in(sentence, written) == []) is stays


def test_no_message_holds_an_address_of_a_description_and_the_rest_reaches_the_model(open_shop, talk):
    _, sent = talk("A drill?", ("search_products", {"words": "drill"}), "Look.", shop=open_shop(WITH_ADDRESSES))
    for address in ("maker.example", "maker.io", "maker.com"):
        assert address not in sent
    assert "Part 1234567890 fits." in sent
    assert "after use.Store upright, 6 W @ 4000 K." in sent
    assert "Tools / Drills" in sent


def test_a_category_that_lost_an_address_finds_its_products_when_the_model_gives_it_back(open_shop, talk):
    shop = open_shop(WITH_ADDRESSES)
    assert shop.catalog.categories() == ["Tools / Drills"]
    answer, _ = talk("A drill?", ("search_products", {"category": "Tools / Drills"}), "Look.", shop=shop)
    assert [product["id"] for product in answer["products"]] == ["C1"]


@pytest.mark.parametrize(
    "said, removed",
    [
        ("Read www.my-shop.com/guide.", False),
        ("Read maker.io/shop.", True),
        ("Read MAKER.COM.", True),
        ("Write to hello@my-shop.com, please.", False),
        ("Pick it up at relay-point.com.", False),
        ("Visit Garden.com.", False),
        ("The Notebook sync.io [P1] has a battery.", False),
        ("It also exists as Notebook neo.io big.", False),
    ],
    ids=[
        "an address of the text of the shop, with a full stop",
        "an address that only a description held",
        "an address in capitals, which a description held",
        "the e-mail address of the contact line",
        "a carrier that is a domain",
        "the name of the shop",
        "the title of a product that the AI got",
        "the title of another version of this product",
    ],
)
def test_the_answer_keeps_an_address_that_a_customer_can_read_and_loses_another(open_shop, talk, said, removed):
    version = "C2,Notebook neo.io big,Box,Bits,20,in_stock,g\n"
    catalog = WITH_ADDRESSES.replace(",in_stock\n", ",in_stock,g\n").replace(
        "availability", "availability,item_group_id"
    )
    shop = open_shop(catalog.replace("Hammer drill", "Notebook sync.io") + version)
    shop.name, shop.contact = "Garden.com", "hello@my-shop.com"
    shop.info = "Guides: www.my-shop.com/guide"
    shop.delivery[0]["carrier"] = "relay-point.com"
    answer, _ = talk("A notebook?", ("search_products", {"words": "notebook"}), said, shop=shop)
    assert (said.replace(" [P1]", "") not in answer["text"]) is removed
