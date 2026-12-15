import json
from pathlib import Path

import pytest

from lector.core.session import (
    ChangeSpeed,
    Jump,
    NextParagraph,
    NextSentence,
    PreviousParagraph,
    PreviousSentence,
    Sentence,
    SetSpeed,
    SetVoice,
    Toggle,
)
from lector.safari.contract import (
    ContractError,
    InitAnswer,
    InitRequest,
    TickState,
    parse_commands,
    parse_init,
)

CONTRACT = Path(__file__).parents[1] / "contract"


def example(name: str) -> object:
    return json.loads((CONTRACT / f"{name}.json").read_text(encoding="utf-8"))


def sentences(text: str) -> tuple[Sentence, ...]:
    """The sentences in an init answer given only its sentences, with a title added."""
    return parse_init(json.dumps({"title": "A page", **json.loads(text)})).sentences


def test_init_request_matches_its_example() -> None:
    assert json.loads(InitRequest("3f9c2d71e8a64b05").to_json()) == example("init-request")


def test_tick_state_matches_its_example() -> None:
    assert json.loads(TickState(3).to_json()) == example("tick-state")


def test_init_answer_becomes_the_page_s_title_and_its_sentences() -> None:
    text = (
        '{"title": "The Quiet Orchard", "sentences":'
        ' [{"t": "A title", "p": 0}, {"t": "One.", "p": 2}, {"t": "Two.", "p": 2}]}'
    )
    assert parse_init(text) == InitAnswer(
        "The Quiet Orchard",
        (Sentence("A title", 0), Sentence("One.", 2), Sentence("Two.", 2)),
    )


def test_a_page_with_no_title_is_not_malformed() -> None:
    assert parse_init('{"title": "", "sentences": []}') == InitAnswer("", ())


def test_an_unplaced_sentence_becomes_a_sentence_like_any_other() -> None:
    """The page highlights nothing while it is read, and the session needn't know."""
    text = '{"sentences": [{"t": "Mina Okafor", "p": 0, "unplaced": true}, {"t": "One.", "p": 1}]}'
    assert sentences(text) == (Sentence("Mina Okafor", 0), Sentence("One.", 1))


def test_marks_and_breaks_become_offsets_in_the_sentence() -> None:
    text = (
        '{"sentences": [{"t": "A crate.1 Then nine.", "p": 0, "marks": [[8, 9]]},'
        ' {"t": "40trees bear.", "p": 1, "breaks": [2]}]}'
    )
    assert sentences(text) == (
        Sentence("A crate.1 Then nine.", 0, marks=((8, 9),)),
        Sentence("40trees bear.", 1, breaks=(2,)),
    )


def test_offsets_after_an_emoji_count_characters_not_utf16_units() -> None:
    """The page counts an emoji as two units; Python counts it as one character."""
    text = '{"sentences": [{"t": "🍎 crate.1 Now", "p": 0, "marks": [[9, 10]], "breaks": [11]}]}'
    assert sentences(text) == (Sentence("🍎 crate.1 Now", 0, marks=((8, 9),), breaks=(10,)),)


def test_an_article_with_no_sentences_is_not_malformed() -> None:
    assert sentences('{"sentences": []}') == ()


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        "[]",
        '{"sentences": []}',
        '{"title": "A page"}',
        '{"title": 1, "sentences": []}',
        '{"title": null, "sentences": []}',
        '{"title": "A page", "sentences": [], "lang": "en"}',
        '{"title": "A page", "sentences": {}}',
    ],
)
def test_malformed_init_answers_are_refused(text: str) -> None:
    with pytest.raises(ContractError):
        parse_init(text)


@pytest.mark.parametrize(
    "text",
    [
        '{"sentences": ["One."]}',
        '{"sentences": [{"t": "One."}]}',
        '{"sentences": [{"t": "", "p": 0}]}',
        '{"sentences": [{"t": 1, "p": 0}]}',
        '{"sentences": [{"t": "One.", "p": -1}]}',
        '{"sentences": [{"t": "One.", "p": 1.5}]}',
        '{"sentences": [{"t": "One.", "p": true}]}',
        '{"sentences": [{"t": "One.", "p": 0, "tag": "P"}]}',
        '{"sentences": [{"t": "One.", "p": 0, "unplaced": false}]}',
        '{"sentences": [{"t": "One.", "p": 0, "unplaced": 1}]}',
        '{"sentences": [{"t": "One.", "p": 0, "unplaced": true, "tag": "P"}]}',
        '{"sentences": [{"t": "One.1", "p": 0, "marks": [4, 5]}]}',
        '{"sentences": [{"t": "One.1", "p": 0, "marks": {"4": 5}}]}',
        '{"sentences": [{"t": "One.1", "p": 0, "marks": [[4]]}]}',
        '{"sentences": [{"t": "One.1", "p": 0, "marks": [[5, 4]]}]}',
        '{"sentences": [{"t": "One.1", "p": 0, "marks": [[4, 6]]}]}',
        '{"sentences": [{"t": "One.12", "p": 0, "marks": [[4, 6], [5, 6]]}]}',
        '{"sentences": [{"t": "One.12", "p": 0, "marks": [[5, 6], [4, 5]]}]}',
        '{"sentences": [{"t": "One.1", "p": 0, "marks": [[4.0, 5]]}]}',
        '{"sentences": [{"t": "One.1", "p": 0, "marks": [[true, 5]]}]}',
        '{"sentences": [{"t": "🍎1", "p": 0, "marks": [[1, 3]]}]}',
        '{"sentences": [{"t": "40trees", "p": 0, "breaks": 2}]}',
        '{"sentences": [{"t": "40trees", "p": 0, "breaks": [0]}]}',
        '{"sentences": [{"t": "40trees", "p": 0, "breaks": [7]}]}',
        '{"sentences": [{"t": "40trees", "p": 0, "breaks": [4, 2]}]}',
        '{"sentences": [{"t": "40trees", "p": 0, "breaks": [2, 2]}]}',
    ],
)
def test_malformed_sentences_are_refused(text: str) -> None:
    with pytest.raises(ContractError):
        sentences(text)


def test_a_paragraph_must_not_come_back_after_another() -> None:
    # The session finds a paragraph's sentences by looking at their neighbours.
    text = '{"sentences": [{"t": "One.", "p": 1}, {"t": "Two.", "p": 0}]}'
    with pytest.raises(ContractError, match="paragraph 0 follows paragraph 1"):
        sentences(text)


def test_every_command_becomes_a_session_command() -> None:
    text = json.dumps(
        [
            {"cmd": "toggle"},
            {"cmd": "next"},
            {"cmd": "prev"},
            {"cmd": "nextPara"},
            {"cmd": "prevPara"},
            {"cmd": "speed", "delta": -0.05},
            {"cmd": "jump", "i": 12},
            {"cmd": "setSpeed", "value": 1.25},
            {"cmd": "voice", "voice": "bf_emma"},
        ]
    )
    assert parse_commands(text) == (
        Toggle(),
        NextSentence(),
        PreviousSentence(),
        NextParagraph(),
        PreviousParagraph(),
        ChangeSpeed(-0.05),
        Jump(12),
        SetSpeed(1.25),
        SetVoice("bf_emma"),
    )


def test_no_commands_is_an_empty_answer() -> None:
    assert parse_commands("[]") == ()


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        "{}",
        '["toggle"]',
        "[{}]",
        '[{"cmd": "close"}]',
        '[{"cmd": "toggle", "extra": 1}]',
        '[{"cmd": "speed"}]',
        '[{"cmd": "speed", "delta": "0.05"}]',
        '[{"cmd": "speed", "delta": true}]',
        '[{"cmd": "speed", "delta": NaN}]',
        '[{"cmd": "speed", "delta": Infinity}]',
        '[{"cmd": "speed", "delta": 1.55}]',
        '[{"cmd": "setSpeed", "value": 0.45}]',
        '[{"cmd": "setSpeed", "value": 1e307}]',
        '[{"cmd": "jump", "i": -1}]',
        '[{"cmd": "jump", "i": 1.5}]',
        '[{"cmd": "jump", "i": false}]',
        '[{"cmd": "voice", "voice": ""}]',
        '[{"cmd": "voice", "voice": 3}]',
    ],
)
def test_malformed_commands_are_refused(text: str) -> None:
    with pytest.raises(ContractError):
        parse_commands(text)


def test_the_whole_answer_is_refused_when_one_command_is_malformed() -> None:
    with pytest.raises(ContractError, match="nan is outside"):
        parse_commands('[{"cmd": "toggle"}, {"cmd": "speed", "delta": NaN}]')
