import json
import secrets

import pytest

from benchmarks import private

KEY, HEADER = "a known form of a key", "the value of an Authorization header"
ACCOUNT, FOLDER = "an account number in an address", "a path of a home or temporary folder"


def invent(beginning, length=40):
    """A key made now: one that is written here would be found by each secret scan of the repository."""
    return beginning + secrets.token_hex(length)[:length].upper().translate(str.maketrans("0189", "GHJK"))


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
        pytest.param("06 12 34 56 78", "phone", id="a phone number"),
        pytest.param("06\u202f12\u202f34\u202f56\u202f78", "phone", id="a phone number with French spaces"),
        pytest.param("06\u201112\u201134\u201156\u201178", "phone", id="a phone number with hyphens of a text editor"),
        pytest.param("０６ １２ ３４ ５６ ７８", "phone", id="a phone number with wide digits"),
        pytest.param("06\u200b12\u200b34\u200b56\u200b78", "phone", id="a phone number with spaces of no width"),
        pytest.param("__06 12 34 56 78__", "phone", id="a phone number in Markdown"),
        pytest.param("4111 1111 1111 1111", "number", id="a card"),
        pytest.param("card:4111111111111111.0,", "number", id="a card written as a decimal number"),
        pytest.param("GB82 WEST 1234 5698 7654 32", "bank account number", id="an IBAN"),
        pytest.param("GB82WEST12345698765432", "bank account number", id="an IBAN without spaces"),
        pytest.param("NL20 INGB 0001234567", "bank account number", id="an IBAN in the groups of its bank"),
        pytest.param("30006000011234567890189", "bank account number", id="a bank account without its country"),
    ],
)
def test_what_must_stay_here_is_found(text, kind):
    assert kind in private.search(json.dumps({"screen": f"Hello {text} there"}), {})


def test_a_log_full_of_times_numbers_and_prices_is_no_alarm():
    ordinary = {
        "started_at": "2026-12-27T02:14:09.123456+00:00",
        "file": "2026-12-27T02-14-09-00-00_garden-shop_nWKSqpsKJXgjXJaAQFusJd.eval",
        "seconds": [12.345678901234567, 0.0002482939889887348, 1.234567890123e-05],
        "created": 1766801649,
        "uuid": "12345678-1234-4234-8234-123456789012",
        "sha256": "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
        "id": "ab12f03c9e5d4b7a8c1e2f3a4b5c6d7e",
        "screen": "Perceuse 18 V, réf. 10482913, 1\u202f234,56 €, 120 x 60 x 75 mm. The task-force of the garden",
    }
    assert private.search(json.dumps(ordinary), {}) == set()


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
