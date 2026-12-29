import pytest

from priceblind.barcode import normal_form
from priceblind.catalog import Catalog
from priceblind.guard import hide_personal

EAN = "4006381333931"
UPC = "036000291452"
SHORT = "96385074"
KNOWN = {EAN, UPC.lstrip("0"), SHORT.lstrip("0")}


@pytest.mark.parametrize(
    ("written", "key"),
    [
        (EAN, EAN),
        ("4 006381 333931", EAN),
        ("400-6381-333931", EAN),
        ("04006381333931", EAN),
        (UPC, "36000291452"),
        ("0036000291452", "36000291452"),
        (SHORT, SHORT),
        ("", ""),
        ("n/a", ""),
        ("4006381333932", ""),
        ("0612345678", ""),
        ("0000000000000", ""),
        ("40063813339310", ""),
        ("٤٠٠٦٣٨١٣٣٣٩٣١", ""),
    ],
    ids=[
        "plain",
        "spaces",
        "hyphens",
        "one zero more",
        "UPC-A",
        "UPC-A as an EAN-13",
        "GTIN-8",
        "empty",
        "not a number",
        "wrong check digit",
        "a length that no GTIN has, a phone number",
        "zeros only",
        "fourteen digits, with a zero after the barcode",
        "Arabic digits",
    ],
)
def test_a_feed_barcode_has_one_normal_form_and_what_is_no_barcode_has_none(written, key):
    assert normal_form(written) == key


@pytest.mark.parametrize(
    "written",
    [
        EAN,
        "4 006381 333931",
        "400-6381-333931",
        "04006381333931",
        "0036000291452",
        UPC,
        SHORT,
        "0000" + SHORT,
        "\u202f".join(["4", "006381", "333931"]),
        f"the EAN 13 {EAN} 2",
        f"{EAN},{UPC}",
    ],
    ids=[
        "plain",
        "spaces",
        "hyphens",
        "zero more",
        "UPC-A with a zero more",
        "UPC-A",
        "GTIN-8",
        "GTIN-8 padded to twelve",
        "narrow no-break spaces",
        "a small number before and after",
        "a list with commas",
    ],
)
def test_a_barcode_of_the_catalogue_reaches_the_model_in_each_way_of_writing_it(written):
    assert hide_personal(f"Do you have {written} in stock?", KNOWN) == f"Do you have {written} in stock?"


def test_two_barcodes_in_one_message_both_pass_next_to_a_card_that_is_hidden():
    text = f"{EAN} {UPC} or {EAN}, 4111 1111 1111 1111"
    assert hide_personal(text, KNOWN) == f"{EAN} {UPC} or {EAN}, [number hidden]"


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("9780306406157", "[number hidden]"),
        (f"9{EAN}", "[number hidden]"),
        (f"{EAN} 400", "[number hidden]"),
        ("411111111111 11 11", "[number hidden]"),
        ("06 411111111111", "[number hidden]"),
        (f"{SHORT} {SHORT}", "[number hidden]"),
        (f"{EAN}1", "[number hidden]"),
        ("4111 1111 1111 1111,12/27", "[number hidden],12/27"),
        ("1,9999 4111 1111 1111", "1,[number hidden]"),
        ("Visa4111 411111111111 1", "Visa4111 [number hidden]"),
        (f"+45 {SHORT}", "[phone hidden]"),
        ("0033612345678", "[number hidden]"),
        (f"jo@example.com {EAN}", f"[e-mail hidden] {EAN}"),
    ],
    ids=[
        "a barcode that is not in the catalogue",
        "a barcode inside a longer number",
        "a barcode and a number of three digits",
        "a barcode and two small numbers",
        "a barcode after a number that starts with a zero",
        "two GTIN-8, sixteen digits as a card",
        "a barcode and one more digit",
        "a card and its date, though twelve of its digits are a barcode of the catalogue",
        "a card after a digit and a comma",
        "a card that touches a word",
        "a phone number with its country code, though its last digits are a GTIN-8 of the catalogue",
        "a phone number with its country code, thirteen digits",
        "an e-mail next to a barcode",
    ],
)
def test_a_number_that_is_not_a_barcode_of_the_catalogue_stays_hidden(text, shown):
    assert hide_personal(text, KNOWN | {"411111111111"}) == shown


def test_without_any_barcode_in_the_catalogue_each_number_stays_hidden():
    assert hide_personal(f"Do you have {EAN}?") == "Do you have [number hidden]?"


def test_a_phone_number_is_not_a_barcode_when_the_feed_writes_it_as_a_gtin(tmp_path):
    path = tmp_path / "feed.csv"
    path.write_text("id,title,gtin\nA1,Drill,0612345678\nA2,Saw,0033612345678\n", encoding="utf-8")
    barcodes = Catalog(str(path)).barcodes
    assert barcodes == {}
    assert hide_personal("Call me on 0612345678 or 0033612345678", barcodes) == (
        "Call me on [phone hidden] or [number hidden]"
    )


FEED = f"""id,title,item_group_id,gtin
A1,Red glove S,gloves,{EAN}
A2,Red glove M,gloves,9780306406157
A3,Blue mitten,,{UPC}
A4,Blue mitten in a box,,0{UPC}
A5,Plain cap,,
A6,Odd cap,,4006381333932
"""


@pytest.fixture
def shelf(tmp_path):
    path = tmp_path / "feed.csv"
    path.write_text(FEED, encoding="utf-8")
    return Catalog(str(path))


@pytest.mark.parametrize(
    ("question", "ids"),
    [
        (f"is {EAN} red?", ["A1"]),
        ("9 780306 406157", ["A2"]),
        ("97-8030-6406157 please", ["A2"]),
        (f"{UPC}", ["A3", "A4"]),
        (f"{EAN} and 9780306406157", ["A1", "A2"]),
        ("36000291452", ["A3", "A4"]),
        ("4006381333932", []),
        ("9780306406158", []),
        ("my number is 0000000000000", []),
        ("a plain cap", []),
    ],
    ids=[
        "one version, not the first of its group",
        "spaces",
        "hyphens",
        "two products with one barcode, whatever the zeros",
        "two barcodes",
        "a UPC-A without its first zero",
        "a gtin of the feed with a wrong check digit",
        "a barcode that is not in the feed",
        "zeros, as the empty gtin of a feed would be",
        "no number",
    ],
)
def test_the_search_by_barcode_gives_the_products_that_carry_it(shelf, question, ids):
    assert [product.id for product in shelf.with_barcode(question)] == ids
