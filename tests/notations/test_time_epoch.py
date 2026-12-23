"""Expected values: `date -u -d @1767225605 +'%F %T'` prints 2026-01-01 00:00:05."""

import pytest

from akagrep.kinds import Instant
from akagrep.notations.time_epoch import NOTATION

FIVE_PAST = "2026-01-01T00:00:05Z"
START = 1_767_225_605_000_000_000


@pytest.mark.parametrize(
    ("string", "after", "length", "label"),
    [
        ("1767225605", 0, 1_000_000_000, "Unix seconds"),
        ("1767225605.2", 200_000_000, 100_000_000, "Unix seconds"),
        ("1767225605214", 214_000_000, 1_000_000, "Unix milliseconds"),
        ("1767225605214.365", 214_365_000, 1_000, "Unix milliseconds"),
        ("1767225605214365", 214_365_000, 1_000, "Unix microseconds"),
        ("1767225605214365879", 214_365_879, 1, "Unix nanoseconds"),
        ("1767225605.21436587912345", 214_365_879, 1, "Unix seconds"),
    ],
)
def test_the_length_of_the_number_gives_the_precision(string, after, length, label):
    assert NOTATION.read(string) == [(Instant(START + after, START + after + length), label)]


def test_a_second_finds_the_milliseconds_in_it(labels):
    assert labels(FIVE_PAST, '{"ts":1767225605214}') == ["Unix milliseconds"]
    assert labels(FIVE_PAST, '{"ts":1767225605999}') == ["Unix milliseconds"]
    assert labels(FIVE_PAST, '{"ts":1767225606000}') == []


def test_a_millisecond_finds_the_second_it_belongs_to(labels):
    assert labels("2026-01-01T00:00:05.214Z", "t=1767225605") == ["Unix seconds"]
    assert labels("2026-01-01T00:00:05.214Z", "t=1767225605.21") == ["Unix seconds"]
    assert labels("2026-01-01T00:00:05.214Z", "t=1767225605.22 t=1767225605215") == []


def test_a_day_finds_every_time_in_it(labels):
    assert labels("2026-01-01", "from 1767225600 on") == ["Unix seconds"]
    assert labels("2026-01-01", "until 1767312000") == []


def test_times_before_2001_have_a_digit_less(labels):
    assert labels("1980-05-17T00:00:00Z", "327369600 327369600000") == [
        "Unix seconds",
        "Unix milliseconds",
    ]


def test_finds_the_time_in_a_dotted_name_or_a_csv_row(labels):
    assert labels(FIVE_PAST, "_ga=GA1.2.1234567890.1767225605") == ["Unix seconds"]
    assert labels(FIVE_PAST, "cid=1234567890.1767225605") == ["Unix seconds"]
    assert labels(FIVE_PAST, "_ga_7X=GS1.1.1767225605.1.0.1767225605.60") == ["Unix seconds"]
    assert labels(FIVE_PAST, "_fbp=fb.1.1767225605214.1234567890") == ["Unix milliseconds"]
    assert labels(FIVE_PAST, "1767225605,42,login") == ["Unix seconds"]


@pytest.mark.parametrize("line", ["41767225605", "17672256050", "0.1767225605", "id1767225605"])
def test_ignores_parts_of_longer_numbers(labels, line):
    assert labels(FIVE_PAST, line) == []


def test_ignores_counters_and_hex_numbers(labels):
    assert labels("1970-01-01", "order 000000042 shipped") == []
    assert labels("1987-08-10", "Breakpoint 1 at 0x555555555139") == []


@pytest.mark.parametrize("string", ["17672256052", "1767225605.", "-1767225605", "1e9", "86400"])
def test_rejects_other_numbers(string):
    assert NOTATION.read(string) == []
