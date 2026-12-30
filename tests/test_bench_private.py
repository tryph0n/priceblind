import json
import secrets
import time

import pytest

from benchmarks import private

KEY, HEADER = "a known form of a key", "the value of an Authorization header"
ACCOUNT, FOLDER = "an account number in an address", "a path of a home or temporary folder"


def invent(beginning, length=40):
    """A key made now: one that is written here would be found by each secret scan of the repository."""
    return beginning + secrets.token_hex(length)[:length].upper().translate(str.maketrans("0189A", "GHJKM"))


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        pytest.param(invent("sk-proj-"), KEY, id="OpenAI and those that follow it"),
        pytest.param(invent("xai-"), KEY, id="xAI"),
        pytest.param(invent("hf_"), KEY, id="Hugging Face"),
        pytest.param(invent("ghp_"), KEY, id="GitHub"),
        pytest.param(invent("sk_live_"), KEY, id="Stripe"),
        pytest.param(invent("xoxb-"), KEY, id="Slack"),
        pytest.param(invent("AKIA", 16), KEY, id="Amazon"),
        pytest.param(invent("AIza", 35), KEY, id="Google"),
        pytest.param(f"{invent('eyJ')}.{invent('eyJ')}.{invent('')}", KEY, id="a signed token"),
        pytest.param("-----BEGIN RSA " + "PRIVATE KEY-----", KEY, id="a private key"),
        pytest.param("Authorization: Basic abc=", HEADER, id="a header in a message"),
        pytest.param('{"authorization": "abc"}', HEADER, id="a header in JSON"),
        pytest.param("[(b'Authorization', b'abc')]", HEADER, id="a header in an error of Python"),
        pytest.param("sent with Bearer abcd1234", HEADER, id="the value of a header alone"),
        pytest.param("https://example.com/v4/accounts/0a1b2c3d4e/ai", ACCOUNT, id="an account in an address"),
        pytest.param("in /home/jean/shop", FOLDER, id="a home folder"),
        pytest.param("file:///mnt/c/Users/jean", FOLDER, id="a home folder of Windows, seen from Linux"),
        pytest.param(r"C:\Users\jean", FOLDER, id="a home folder of Windows"),
        pytest.param("/private/var/folders/ab/x", FOLDER, id="a temporary folder"),
        pytest.param("jean@example.com", "e-mail", id="an e-mail"),
        pytest.param("jean_@example.com", "e-mail", id="an e-mail whose name ends as Markdown does"),
        pytest.param("jean.9e107d9d372bb6826bd81d3542a419d6@example.com", "e-mail", id="an e-mail with a hash"),
        pytest.param(
            "jean@9e107d9d372bb6826bd81d3542a419d6.example.com", "e-mail", id="an e-mail with a hash after the @"
        ),
        pytest.param("06 12 34 56 78", "phone", id="a phone number"),
        pytest.param("tel_0612345678", "phone", id="a phone number stuck to a word by an underscore"),
        pytest.param("carte\u200b4111111111111111", "number", id="a card stuck to a word by a sign of no width"),
        pytest.param("0612345678_9e107d9d372bb6826bd81d3542a419d6", "phone", id="a phone number stuck to a hash"),
        pytest.param("12345678-1234-4234-8234-123456789012\u200b0612345678", "phone", id="a phone number after a UUID"),
        pytest.param("06\u202f12\u202f34\u202f56\u202f78", "phone", id="a phone number with French spaces"),
        pytest.param("06\u201112\u201134\u201156\u201178", "phone", id="a phone number with hyphens of a text editor"),
        pytest.param(
            "41111111\u20111111\u20111111\u20111111\u2011111111111111",
            "number",
            id="a number in the groups of a UUID, with the hyphens of a text editor",
        ),
        pytest.param("０６ １２ ３４ ５６ ７８", "phone", id="a phone number with wide digits"),
        pytest.param("jean@exam\u00adple.com", "e-mail", id="an e-mail with a soft hyphen inside"),
        pytest.param("__06 12 34 56 78__", "phone", id="a phone number in Markdown"),
        pytest.param("4111 1111 1111 1111", "number", id="a card"),
        pytest.param('"card":4111111111111111.0,', "number", id="a card written as a decimal number"),
        pytest.param("tel:1.0612345678,", "phone", id="a phone number in free text that looks like a duration"),
        pytest.param(
            '"a":1138840.5555118894874757,', "number", id="a decimal number with more digits than a double keeps"
        ),
        pytest.param(  # two numbers inside the UUID would hide it, if the search went on from the end of each
            "12345678-1234-4234-8234-123456784111 1111 1111 1111", "number", id="a card that begins in a UUID"
        ),
        pytest.param("GB82 WEST 1234 5698 7654 32", "bank account number", id="an IBAN"),
        pytest.param("GB82WEST12345698765432", "bank account number", id="an IBAN without spaces"),
        pytest.param("NL20 INGB 0001234567", "bank account number", id="an IBAN in the groups of its bank"),
        pytest.param("30006000011234567890189", "bank account number", id="a bank account without its country"),
        pytest.param("ab14a033784370313d48750108457703", "bank account number", id="a hash with the form of an IBAN"),
    ],
)
def test_what_must_stay_here_is_found(text, kind):
    assert kind in private.search(json.dumps({"screen": f"Hello {text} there"}), {})


def test_a_log_full_of_times_numbers_and_prices_is_no_alarm():
    ordinary = {
        "started_at": "2026-12-27T02:14:09.123456+00:00",
        "file": "2026-12-27T02-14-09-00-00_garden-shop_nWKSqpsKJXgjXJaAQFusJd.eval",
        "working_start": 12.345678901234567,
        "working_time": 0.0002482939889887348,
        "time": 1.234567890123e-05,
        "created": 1766801649,
        "uuid": "12345678-1234-4234-8234-123456789012",
        "sha256": "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
        "id": "ab12f03c9e5d4b7a8c1e2f3a4b5c6d7e",
        "screen": "Perceuse 18 V, réf. 10482913, 1\u202f234,56 €, 120 x 60 x 75 mm. The task-force of the garden",
    }
    assert private.search(json.dumps(ordinary), {}) == set()
    assert private.search('{"time":0.000012345678901234568}', {}) == set()  # as pydantic writes it in the log


@pytest.mark.parametrize(
    ("message", "kind"),
    [
        pytest.param("4111111111111111", "number", id="a card"),
        pytest.param("06 12 34 56 78", "phone", id="a phone number"),
        pytest.param("1798354168436.7305", "number", id="the same digits as the time"),
    ],
)
@pytest.mark.parametrize(
    "layout",
    [pytest.param({"separators": (",", ":")}, id="in an archive"), pytest.param({"indent": 2}, id="in a text")],
)
def test_a_number_beside_the_time_of_a_warning_is_found_and_the_time_is_not(message, kind, layout):
    event = {"message": message, "created": 1798354168436.7305, "filename": "llm.py"}
    assert private.search(json.dumps(event | {"message": "Cut"}, **layout), {}) == set()
    assert private.search(json.dumps(event, **layout), {}) == {kind}


@pytest.mark.parametrize(
    ("digits", "kind"),
    [
        pytest.param("4111111111111111", "number", id="a card"),
        pytest.param("0612345678", "phone", id="a phone number"),
        pytest.param("30006000011234567890189", "bank account number", id="a bank account"),
    ],
)
def test_digits_after_the_time_of_a_warning_are_found_when_a_double_could_not_hold_them(digits, kind):
    """Inspect writes four digits after the point at most: more are somebody's number."""
    event = f'{{"message":"Cut","created":1798354168436.{digits},"filename":"llm.py"}}'
    assert kind in private.search(event, {})


def test_a_hostile_text_is_searched_in_a_short_time():
    started = time.perf_counter()
    private.search("_" * 200_000, {})
    assert time.perf_counter() - started < 3  # a tenth of a second


@pytest.mark.parametrize("times", [1, 2, 3])
def test_a_secret_written_with_escapes_is_found_at_each_depth_of_json(times):
    value, text = invent(""), f'{invent("")}"/\\'
    written = "".join(f"\\u{ord(letter):04x}" for letter in value), json.dumps(text)
    for _ in range(times):
        written = [json.dumps(json.dumps({"a": part})) for part in written]
    assert [private.search(part, {value: "key", text: "key"}) for part in written] == [{"key"}, {"key"}]


def test_only_an_e_mail_or_a_number_that_everybody_can_read_already_is_no_finding():
    public = private.find_forms("Write to bonjour@example.com or call 01 23 45 67 89. Folder: /home/shop/a")
    said = json.dumps("Hello,\n_Bonjour@example.com_ or bonjour@example.com. Or 01.23.45.67.89")
    assert private.search(said, {}, public) == set()
    assert private.search("jean_bonjour@example.com", {}, public) == {"e-mail"}
    assert private.search("/home/shop/a", {}, public) == {FOLDER}
    assert private.search("bonjour@example.com", {"bonjour": "key"}, public) == {"key"}


@pytest.mark.parametrize(
    ("text", "is_named"),
    [
        pytest.param('{"a": [{"deployment": {"country": "FR"}}]}', True, id="at any depth"),
        pytest.param(json.dumps({"a": json.dumps({"deployment": {"cores": 8}})}), True, id="JSON inside a text"),
        pytest.param('{"deployment": {"cores": 8}, "deployment": null}', True, id="two fields with one name"),
        pytest.param('{"Deployment": "FR"}', True, id="a capital"),
        pytest.param('{"deployment": null, "question": "Which deployment?"}', False, id="a public copy"),
    ],
)
def test_a_description_of_the_machine_that_asked_is_found_wherever_it_is(text, is_named):
    assert private.names_machine(text) is is_named
