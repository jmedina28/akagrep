"""Checks for every notation. A new file in akagrep/notations is tested here automatically."""

import inspect
import sys
import time
from collections import defaultdict
from ipaddress import IPv4Address, IPv6Address
from pathlib import Path
from uuid import UUID

import pytest

from akagrep.kinds import Instant
from akagrep.notations import load_notations
from akagrep.search import Query, Searcher, read_query

NOTATIONS = load_notations()

# The usual form of a value. Nobody may read it differently, and other kinds must not read it. Some
# of these kinds have no notation yet.
USUAL = [
    ("ipv4", "10.1.2.3", IPv4Address("10.1.2.3")),
    ("ipv6", "2001:db8::1", IPv6Address("2001:db8::1")),
    ("uuid", "c232ab00-9414-11ec-b3c8-9f6bdeced846", UUID("c232ab00-9414-11ec-b3c8-9f6bdeced846")),
    ("time", "2026-01-01T00:00:05Z", Instant.at(1_767_225_605)),
    ("time", "2026-01-01", Instant.at(1_767_225_600, seconds=86_400)),
    ("digest", "5e" * 32, b"\x5e" * 32),
    ("mac", "00:1a:2b:3c:4d:5e", bytes.fromhex("001a2b3c4d5e")),
    ("mail", "anna@example.org", "anna@example.org"),
    ("iban", "DE89370400440532013000", "de89370400440532013000"),
    ("phone", "+44 20 7946 0958", ("44", "20", "7946", "0958")),
    ("domain", "m\u00fcnchen.example", "m\u00fcnchen.example"),
    ("sid", "S-1-5-21-2354834273-1534127952-500", "S-1-5-21-2354834273-1534127952-500"),
]
# Unusual values. No notation may fail on them.
UNUSUAL = {
    "ipv4": [IPv4Address("0.0.0.0"), IPv4Address("255.255.255.255"), IPv4Address("127.0.0.1")],
    "ipv6": [IPv6Address("::"), IPv6Address("::ffff:10.1.2.3"), IPv6Address(2**128 - 1)],
    "mac": [bytes(6), b"\xff" * 6, bytes.fromhex("0a0b0c0d0e0f")],
    "uuid": [UUID(int=0), UUID(int=2**128 - 1)],
    "digest": [bytes(16), bytes(20), bytes(32), bytes(range(64))],
    "time": [
        Instant.at(0),
        Instant.at(-315_619_200),  # 1960
        Instant.at(253_402_300_799),  # the last second of the year 9999
        Instant.at(1_767_225_605, "214365879"),
        Instant.at(1_767_225_600, seconds=86_400),
    ],
}
WORDS = ["GET", "connected", "authentication", "beef", "facade", "0x0", "0x5", "0/5", "8:1", "99%"]
NUMBERS = ["0", "1", "-1", "42", "404", "65535", "123456", "1.0", "1.2.3", "12:34"]
JUNK = ["", " ", "-", ".", ":", "0x", "%", "\\", "\0", "\u0663\u0664", "9" * 300, "f" * 300]
REPEATED = ["0", "f", "=", "1.", "1,", "1-", "a:", "a.", "a-", "a@", "/a", " a", "+/", r"\x20"]


@pytest.fixture(params=NOTATIONS)
def name(request):
    return request.param


@pytest.fixture
def notation(name):
    return NOTATIONS[name]


def examples_of(notation):
    """Yield the queries for every example and a string that stands for it."""
    for value, strings in notation.examples.items():
        queries = read_query(value, NOTATIONS.values(), notation.kind.name)
        for string in strings:
            yield queries, string


def neighbours_of(notation):
    """Yield every example again, with the queries for a value that differs in one character."""
    for value, strings in notation.examples.items():
        queries = set(read_query(value, NOTATIONS.values(), notation.kind.name))
        for i, character in enumerate(value):
            if character.isalnum():
                other = value[:i] + ("1" if character == "0" else "0") + value[i + 1 :]
                try:
                    others = set(read_query(other, NOTATIONS.values(), notation.kind.name))
                except ValueError:
                    continue
                if not others & queries:
                    yield value, others, strings


def test_examples_are_found(notation):
    assert notation.examples
    for queries, string in examples_of(notation):
        assert len(string) >= 6, f"{string} is so short that it would match everywhere"
        assert Searcher(queries, [notation]).search(f'id="{string}", ok'), f"{string} is not found"


def test_other_values_are_not_found(notation):
    results = defaultdict(list)
    for value, others, strings in neighbours_of(notation):
        searcher = Searcher(others, [notation])
        results[value].append(all(searcher.search(f"x {string} y") for string in strings))
    for value, found in results.items():
        # A kind with its own `same` can ignore a part, such as the end of a long git ID.
        share = sum(found) / len(found)
        passes = share < 0.9 if notation.kind.same else share == 0
        assert passes, f"the examples of {value} also match other values"


def test_what_a_query_accepts_is_also_found(notation):
    if not notation.reads_queries:
        return
    for string in [*notation.examples, *(string for _, string in examples_of(notation))]:
        try:
            queries = read_query(string, [notation])
        except ValueError:  # it is only a value because of what stands next to it
            continue
        assert Searcher(queries, [notation]).search(f"x {string} y"), f"{string} is not found"


def test_rendered_strings_can_be_read_back(notation):
    queries = [query for some, _ in examples_of(notation) for query in some]
    queries += [query for _, others, _ in neighbours_of(notation) for query in others]
    values = [query.value for query in queries]
    for value in values + UNUSUAL.get(notation.kind.name, []):
        for string in notation.render(value) if notation.render else []:
            assert len(string) >= 6, f"{string} is so short that it would match everywhere"
            back = [found for found, _ in notation.read(string)]
            assert any(notation.kind.matches(value, found) for found in back), f"{string}: {back}"


def test_words_and_small_numbers_are_not_values(notation):
    for word in WORDS + NUMBERS:
        assert notation.read(word) == [], f"{word} is too common to be a value"


@pytest.mark.parametrize(("kind", "string", "value"), USUAL)
def test_nobody_misreads_a_usual_form(notation, kind, string, value):
    if not notation.reads_queries:
        return
    found = {found for found, _ in notation.read(string)}
    if notation.kind.name == kind:
        assert found <= {value}, f"{string} stands for {value}"
    elif kind != "digest":  # the IDs of containers and git commits look the same
        assert not found, f"{string} is the usual form of the kind {kind}"


def test_damaged_strings_do_not_raise(notation):
    for string in JUNK:
        notation.read(string)
    for _, string in examples_of(notation):
        for i in range(len(string)):
            for damaged in (
                string[:i],
                string[:i] + string[i + 1 :],
                string[:i] + "z" + string[i:],
                string[:i] + "z" + string[i + 1 :],
                string[:i] + "9" + string[i + 1 :],
            ):
                notation.read(damaged)


def test_long_lines_do_not_take_long(notation):
    queries = [
        Query(notation.kind, query.value) for some, _ in examples_of(notation) for query in some
    ]
    searcher = Searcher(queries, [notation])
    for part in REPEATED:
        line = (part * 60_000)[:60_000]
        start = time.process_time()
        searcher.search(line)
        seconds = time.process_time() - start
        assert seconds < 1.5, f"{line[:6]}... is slow, a repeat needs a limit such as {{1,20}}"


def test_files_are_complete(name):
    description = inspect.getdoc(sys.modules[f"akagrep.notations.{name}"])
    assert description, "write a docstring, users see its first line"
    test_file = Path(__file__).parent / "notations" / f"test_{name}.py"
    assert test_file.is_file(), f"write tests in tests/notations/test_{name}.py"
    imports_it = f"from akagrep.notations.{name} import" in test_file.read_text(encoding="utf-8")
    assert imports_it, f"{test_file.name} tests another notation"
