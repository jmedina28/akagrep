"""Finds values in lines of text, in whatever form they are written."""

import re
from collections import defaultdict
from collections.abc import Hashable, Iterable, Iterator
from dataclasses import dataclass
from itertools import groupby, takewhile
from typing import Any

from akagrep.decoding import readings
from akagrep.notation import Kind, Notation

# A value does not start after a letter or a digit. The exceptions are the prefix of a hex number,
# which some events of Windows have twice, and the second half of a Japanese character that could
# not be decoded.
VALUE_CAN_START = re.compile(r"(?:\A|[^0-9a-z]|(?:\A|[^0-9a-z])(?:0x){1,2}|\\x|\ufffd[a-z])\Z")


@dataclass(frozen=True)
class Query:
    """A value to look for. `source` says where the user gave it."""

    kind: Kind[Any]
    value: Hashable
    source: str = ""


@dataclass(frozen=True)
class Hit:
    """A query that a line mentions, and how it is written there."""

    query: Query
    label: str

    def __str__(self) -> str:
        return f"{self.query.kind.name} {self.label}"


def read_query(
    string: str, notations: Iterable[Notation[Any]], kind: str | None = None, source: str = ""
) -> list[Query]:
    """Return everything a string can mean. Raise ValueError if no notation can read it."""
    string = string.strip()
    queries: dict[Query, None] = {}
    for notation in notations:
        if notation.reads_queries and kind in (None, notation.kind.name):
            for value, _ in notation.read(string) or notation.read(without_hex_prefix(string)):
                queries[Query(notation.kind, value, source)] = None
    if not queries:
        raise ValueError(f"cannot be read as {kind or 'any known value'}")
    return list(queries)


def without_hex_prefix(string: str) -> str:
    """Remove the 0x of C or the \\x of PostgreSQL."""
    return re.sub(r"\A(?:0x|\\x)", "", string, flags=re.IGNORECASE)


class Searcher:
    """Looks for a list of values in one line at a time."""

    def __init__(self, queries: Iterable[Query], notations: Iterable[Notation[Any]]) -> None:
        self._by_kind: dict[str, list[Query]] = defaultdict(list)
        self._by_value: dict[tuple[str, Hashable], list[Query]] = defaultdict(list)
        for query in queries:
            self._by_kind[query.kind.name].append(query)
            self._by_value[query.kind.name, query.value].append(query)

        self._rendered: dict[str, list[Notation[Any]]] = defaultdict(list)
        self._patterns: list[tuple[re.Pattern[str], Notation[Any]]] = []
        for notation in notations:
            wanted = self._by_kind.get(notation.kind.name)
            if not wanted:
                continue
            if notation.render:
                for query in wanted:
                    for string in notation.render(query.value):
                        self._rendered[string.lower()].append(notation)
            else:
                self._patterns.append((compile_value(notation.pattern), notation))
        self._any_rendered = compile_value(any_of(self._rendered)) if self._rendered else None

    def search(self, line: str) -> list[Hit]:
        """Return the queries that a line mentions, with or without escapes."""
        return list(dict.fromkeys(hit for text in readings(line) for hit in self._search(text)))

    def _search(self, text: str) -> Iterator[Hit]:
        lowercase = to_lowercase(text)
        if self._any_rendered:
            for start, end in find_values(self._any_rendered, lowercase):
                for notation in self._rendered[lowercase[start:end]]:
                    yield from self._check(notation, text[start:end])
        for pattern, notation in self._patterns:
            for start, end in find_values(pattern, lowercase):
                yield from self._check(notation, text[start:end])

    def _check(self, notation: Notation[Any], string: str) -> Iterator[Hit]:
        """Yield the queries that a string stands for in a notation."""
        kind = notation.kind
        for value, label in notation.read(string):
            if kind.same is None:
                queries = self._by_value.get((kind.name, value), [])
            else:
                queries = [q for q in self._by_kind[kind.name] if kind.matches(q.value, value)]
            for query in queries:
                yield Hit(query, label)


def to_lowercase(text: str) -> str:
    """Return a text in lowercase and with the same length."""
    lowercase = text.lower()
    if len(lowercase) != len(text):  # a few letters, such as the Turkish \u0130, become two
        lowercase = "".join(c.lower() if len(c.lower()) == 1 else c for c in text)
    return lowercase


def compile_value(pattern: str) -> re.Pattern[str]:
    """Compile a pattern so that a match does not end before a letter or digit.

    It does not start after two of them either, unless the second is the x of a hex number. That
    is only a part of what VALUE_CAN_START says, but it is much faster on long digests.
    """
    return re.compile(f"(?<![0-9a-z][0-9a-wyz])(?:{pattern})(?![0-9a-z])", re.ASCII)


def find_values(pattern: re.Pattern[str], line: str) -> Iterator[tuple[int, int]]:
    """Yield where a line in lowercase has matches that are not part of a longer word or number.

    A match can start inside another one. In the CSV line "00:00:05,2026-01-01" the year looks
    like the decimals of the first time.
    """
    position = 0
    while position <= len(line) and (match := pattern.search(line, position)):
        start, end = match.span()
        if start < end and _stands_alone(line, start, end):
            yield start, end
        position = start + 1


def _stands_alone(line: str, start: int, end: int) -> bool:
    if not VALUE_CAN_START.search(line[max(0, start - 5) : start]):
        return False
    number = line[start:end]
    dots = number.count(".")
    if not number.replace(".", "").isdecimal() or line[start - 1 : start] == "x" or dots == 1:
        return True
    before, after = line[max(0, start - 20) : start], line[end : end + 20]
    if dots:
        # A longer row of numbers is something else. But the 1 of app1 and the 7 of 7z are names.
        in_row = re.search(r"(?<![0-9a-z])\d+\.\Z", before) or re.match(r"\.\d+(?![0-9a-z])", after)
        return not in_row
    # The digits of 3.14 are not a value. But 3.0 is 3, and names have numbers and dots too, such as
    # app.3.14.log, 3.14.log, 3.2026-01-01.log, v1.2.4-0.20260101000005 or a cookie with
    # 1234567890.1767225605.
    whole = r"(?<![0-9a-z.])(?<![0-9a-z]-)\d{1,8}\.\Z"
    is_fraction = re.search(whole, before) and not re.match(r"\.[0-9a-z]", after)
    fraction = r"\.(?!0+(?!\d))\d+(?![0-9a-z]|\.[0-9a-z]|-\d\d-)"
    has_fraction = not before.endswith(".") and re.match(fraction, after)
    return not (is_fraction or has_fraction)


def any_of(strings: Iterable[str]) -> str:
    """Return a pattern that matches any of the strings and prefers the longest.

    What the strings have in common is tried only once, so that a search for a thousand values
    takes about twice as long as a search for one and not a thousand times as long.
    """
    ordered = sorted(strings)
    # What the first and the last string share, all of them share.
    pairs = takewhile(lambda pair: pair[0] == pair[1], zip(ordered[0], ordered[-1], strict=False))
    prefix = "".join(letter for letter, _ in pairs)
    rests = [string[len(prefix) :] for string in ordered]
    branches = [
        any_of(group) for _, group in groupby(filter(None, rests), key=lambda rest: rest[0])
    ]
    if not branches:
        return re.escape(prefix)
    optional = "?" if "" in rests else ""
    return f"{re.escape(prefix)}(?:{'|'.join(branches)}){optional}"
