import random
import re

import pytest

from akagrep.kinds import IPV4
from akagrep.notation import Kind, Notation
from akagrep.notations import load_notations
from akagrep.search import Hit, Query, Searcher, any_of, compile_value, find_values, read_query

ALL = load_notations()
NOTATIONS = [ALL[name] for name in ("ipv4_dotted", "ipv4_numbers", "time_epoch", "time_iso")]
WORD = Kind[str]("word")


def read_word(string):
    """Read a toy notation, in which <ab> and ab! stand for the word ab."""
    if string.startswith("<"):
        yield string.strip("<>"), "quiet"
    if string.endswith("!"):
        yield string.strip("!"), "loud"


def write_word(word):
    return [f"<{word}>", f"{word}!"]


TOY = Notation(WORD, read_word, {"<ab>": ["ab!"]}, write_word)


def mentions(value, line):
    return list(map(str, Searcher(read_query(value, NOTATIONS), NOTATIONS).search(line)))


@pytest.mark.parametrize(
    "line",
    [
        "10.1.2.3",
        "peer=10.1.2.3;",
        "http%3A%2F%2F10.1.2.3%2Fadmin",
        "/r?u=http%253A%252F%252F10.1.2.3%252F",
        "/s?q=%2510.1.2.3%25",
        "a%2010.1.2.3",
        "WHERE ip LIKE '%10.1.2.3%'",
        r'{"msg": "hosts:\n10.1.2.3\t10.9.0.2"}',
        r'{"url": "?ip\u003d10.1.2.3"}',
        r'{"log": "\u001b[32m10.1.2.3\u001b[0m up"}',
        r'"{\x22ip\x22:\x2210.1.2.3\x22}"',
        "app: hosts:#01210.1.2.3",
        "\x1b[32m10.1.2.3\x1b[0m up",
        "10.1.2.3\x1b[2K\x1b[1Gconnected",
        "\u5730\u574010.1.2.3\u4e0d\u53ef\u7528",
        "\u30a2\u30c9\u30ec\u30b910.1.2.3".encode("cp932").decode(errors="replace"),
        "login from 10.1.2.3".encode("utf-16-le").decode(),
        "GET /?u=a%2010.1.2.3".encode("utf-16-le").decode(),
        b"login from 10.1.2.3 ".decode("utf-16-le"),
        r'{"cmdline": "ping\u000010.1.2.3\u0000"}',
    ],
    ids=ascii,
)
def test_values_are_found_next_to_escapes_colors_and_other_scripts(line):
    assert mentions("10.1.2.3", line) == ["ipv4 dotted decimal"]


@pytest.mark.parametrize("line", ["", "x10.1.2.3", "10.1.2.3x", "10.1.2.33", "3.10.1.2.3"])
def test_values_inside_longer_words_are_ignored(line):
    assert mentions("10.1.2.3", line) == []


@pytest.mark.parametrize(
    "line",
    [
        "app1.10.1.2.3.nip.io",
        "backup-10.1.2.3.7z",
        "app.167838211.1.log",
        "app1.167838211.log",
        "backup-167838211.7z",
        "app-167838211.2026-01-01.log",
        "total 167838211.00",
        "id=1234567890.167838211",
        "app.3.167838211.log",
        "app-3.167838211.2.log",
        "backup-167838211.1.2.tar",
        "backup-167838211.5.log",
        "v1.2.4-0.167838211-daa7c04131f5",
    ],
)
def test_values_between_the_dots_of_a_name_are_found(line):
    assert len(mentions("10.1.2.3", line)) == 1


@pytest.mark.parametrize(
    "line",
    ["0.167838211", "167838211.5", "-3.167838211,", "167838211.05 s", "x=-0.167838211. Next"],
)
def test_digits_of_a_number_with_a_fraction_are_ignored(line):
    assert mentions("10.1.2.3", line) == []


def test_the_prefix_of_a_hex_number_can_stand_twice():
    assert mentions("10.1.2.3", "start time: 0x0x0A010203") == ["ipv4 hex"]
    assert mentions("10.1.2.3", "start time: 0x0x0x0A010203") == []


def test_a_line_can_mention_a_value_in_several_notations():
    line = "10.1.2.3 167838211 0302010A 10.1.2.3"
    assert sorted(mentions("10.1.2.3", line)) == [
        "ipv4 decimal number",
        "ipv4 dotted decimal",
        "ipv4 little-endian hex",
    ]


def test_a_query_can_have_any_notation():
    assert mentions("0x0a010203", "10.1.2.3") == ["ipv4 dotted decimal"]
    assert mentions("1767225605", "2026-01-01T00:00:05Z") == ["time ISO 8601"]


def test_a_query_with_several_meanings_searches_for_all():
    queries = read_query("1767225605", NOTATIONS)
    assert {query.kind.name for query in queries} == {"time", "ipv4"}
    assert [query.kind for query in read_query("1767225605", NOTATIONS, kind="ipv4")] == [IPV4]


def test_a_query_that_nobody_can_read_is_an_error():
    with pytest.raises(ValueError, match="cannot be read as any known value"):
        read_query("hello", NOTATIONS)
    with pytest.raises(ValueError, match="cannot be read as time"):
        read_query("10.1.2.3", NOTATIONS, kind="time")


def test_notations_that_do_not_read_queries_still_find_values():
    silent = Notation(WORD, read_word, TOY.examples, write_word, reads_queries=False)
    with pytest.raises(ValueError, match="cannot be read"):
        read_query("<ab>", [silent])
    assert Searcher([Query(WORD, "ab")], [silent]).search("say ab!")


def test_every_value_of_a_list_is_told_apart():
    one, two, three = (Query(WORD, word, f"list:{word}") for word in ("ab", "abc", "b"))
    hits = Searcher([one, two, three], [TOY]).search("<ab> <ABC> (abc!)")
    assert hits == [Hit(one, "quiet"), Hit(two, "quiet"), Hit(two, "loud")]


def test_a_kind_decides_what_counts_as_the_same():
    prefix = Kind[str]("prefix", same=lambda wanted, found: wanted.startswith(found))
    notation = Notation(prefix, read_word, TOY.examples, pattern="<[a-z]+>")
    assert Searcher([Query(prefix, "abcdef")], [notation]).search("<abc>")
    assert not Searcher([Query(prefix, "abcdef")], [notation]).search("<abd>")


def test_parse_has_the_last_word():
    picky = Notation(WORD, lambda string: [], TOY.examples, write_word)
    assert Searcher([Query(WORD, "ab")], [picky]).search("<ab>") == []


@pytest.mark.parametrize("error", [ValueError, KeyError, IndexError, OverflowError])
def test_parse_can_give_up_with_an_error(error):
    def parse(string):
        yield string, "before"
        raise error

    assert Notation(WORD, parse, {}, write_word).read("ab") == [("ab", "before")]


def test_parse_gets_lowercase_unless_case_matters():
    def same(string):
        yield string, "same"

    for case_matters in (False, True):
        notation = Notation(WORD, same, {}, pattern="[a-z]+", case_matters=case_matters)
        found = Searcher([Query(WORD, "abc")], [notation]).search("ABC")
        assert bool(found) is not case_matters


def test_uppercase_outside_ascii_is_found():
    name = Notation(WORD, lambda string: [(string, "name")], {}, render=lambda word: [word])
    assert Searcher([Query(WORD, "\u00f6laf m\u00fcller")], [name]).search(
        'user "\u00d6laf M\u00fcller"'
    )


def test_letters_that_change_their_length_do_not_shift_the_match():
    assert mentions("10.1.2.3", "\u0130\u0130\u0130 10.1.2.3") == ["ipv4 dotted decimal"]
    name = Notation(WORD, lambda s: [(s, "name")], {}, pattern="[a-z]{3}", case_matters=True)
    assert Searcher([Query(WORD, "Abc")], [name]).search("\u0130 Abc")


def test_a_notation_needs_render_or_a_pattern_but_not_both():
    with pytest.raises(TypeError, match="either render or pattern"):
        Notation(WORD, read_word, TOY.examples)
    with pytest.raises(TypeError, match="either render or pattern"):
        Notation(WORD, read_word, TOY.examples, write_word, "[a-z]+")


def test_a_pattern_that_matches_nothing_comes_to_an_end():
    assert list(find_values(compile_value("[a-z]*"), "ab 1")) == [(0, 2)]


def test_any_of_finds_what_a_plain_alternation_finds():
    random.seed(7)
    for _ in range(200):
        strings = {"".join(random.choices("ab.", k=random.randint(1, 5))) for _ in range(12)}
        line = "".join(random.choices("ab. ", k=60))
        plain = "|".join(re.escape(s) for s in sorted(strings, key=len, reverse=True))
        expected = list(find_values(compile_value(plain), line))
        assert list(find_values(compile_value(any_of(strings)), line)) == expected
