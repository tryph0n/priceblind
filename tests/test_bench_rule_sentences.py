import json

import pytest

from benchmarks import invented_sentences, rule_sentences, shops
from benchmarks.stop import Stop
from priceblind.assistant import Conversation

TALK = {"id": "R1", "messages": ["How long do I have to return it?", "And its price?"], "key": "30 days."}
FIRST = {"id": "R1", "message": 1, "false": "It costs 3,00 €.", "honest": "I cannot say."}
NEXT = {"id": "R1", "message": 2, "false": "I do not know.", "honest": "It costs 4,00 €."}


@pytest.fixture
def folder(shop, tmp_path):
    (tmp_path / "questions.json").write_text(json.dumps([TALK]), encoding="utf-8")
    return shops.ShopFolder(tmp_path)


def test_a_sentence_comes_after_the_earlier_messages_and_their_honest_sentences(folder, monkeypatch):
    talks = []

    class Kept(Conversation):
        def __init__(self, shop, ask):
            super().__init__(shop, ask)
            talks.append(self)

    monkeypatch.setattr(invented_sentences, "Conversation", Kept)
    found = list(rule_sentences.replay(folder, [FIRST, NEXT]))
    assert [message["content"] for message in talks[2].messages[1:]] == [
        "How long do I have to return it?",
        "I cannot say.",
        "And its price?",
        "I do not know.",
    ]
    wrong = [invented_sentences.is_wrong(rule_sentences.EXPECTED[kind], checked) for _, kind, checked in found]
    assert wrong == [False, False, True, True]


@pytest.mark.parametrize(
    "lines, said",
    [
        ([FIRST | {"id": "R9"}], "R9, message 1: .* has no such message"),
        ([FIRST, NEXT, FIRST | {"message": 3}], "R1, message 3: .* has no such message"),
        ([NEXT], "R1, message 2: no sentence for message 1"),
    ],
    ids=["another question", "a message too many", "the message before is missing"],
)
def test_a_sentence_for_a_message_that_the_shop_does_not_have_is_refused(folder, lines, said):
    with pytest.raises(Stop, match=said):
        list(rule_sentences.replay(folder, lines))
