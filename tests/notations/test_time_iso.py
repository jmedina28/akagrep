"""Expected values: the examples in section 5.8 of RFC 3339, the PostgreSQL manual (8.5.2), and
counting by hand.
"""

import pytest

from akagrep.kinds import Instant
from akagrep.notations.time_iso import NOTATION


@pytest.mark.parametrize(
    "line",
    ["1996-12-19T16:39:57-08:00", "1996-12-19 16:39:57-08", "1996-12-20 00:39:57 +0000 UTC"],
)
def test_offsets_are_taken_into_account(labels, line):
    assert labels("1996-12-20T00:39:57Z", line) == ["ISO 8601"]
    assert labels("1996-12-19T16:39:57Z", line) == []


@pytest.mark.parametrize(
    "string",
    [
        "1985-04-12T23:20:50.52Z",
        "1985-04-12 23:20:50",
        "1985-04-12 23:20:50,520",
        "1985-04-12t23:20:50z",
        "1985-04-13T01:20:50+0200",
        "1985-04-12\t23:20:50",
        "backup_1985-04-12_23:20:50.tar",
        "1985-04-12T23%3A20%3A50%2B00%3A00",
    ],
)
def test_finds_the_same_time(labels, string):
    assert labels("1985-04-12T23:20:50.52Z", f"[{string}] ok") == ["ISO 8601"]


@pytest.mark.parametrize("line", ["1985-04-12T23:20:50.53Z", "1985-04-12T23:20:51Z", "1985-04-12"])
def test_ignores_other_times_and_vague_ones(labels, line):
    assert labels("1985-04-12T23:20:50.52Z", line) == []


def test_a_day_is_found_as_a_date_and_as_any_time_in_it(labels):
    for line in (
        "born 1985-04-12",
        "1985-04-12 09:30",
        "1985-04-12T23:59:59Z",
        "<b>1985-04-12Z</b>",
    ):
        assert labels("1985-04-12", line) == ["ISO 8601"]
    assert labels("1985-04-12", "1985-04-13T00:00:00Z") == []
    assert labels("1985-04-12", '{"birthDate": "1985-04-12T00:00:00+02:00"}') == ["ISO 8601"]


def test_columns_of_a_csv_file_stay_apart(labels):
    row = "1,2026-01-01 08:15:00,2026-01-01 09:30:00"
    assert labels("2026-01-01T08:15:00Z", row) == ["ISO 8601"]
    assert labels("2026-01-01T09:30:00Z", row) == ["ISO 8601"]
    assert labels("2026-01-01T00:00:05Z", "2026-01-01 00:00:05-2026-01-01 00:00:09") == ["ISO 8601"]
    assert labels("2026-01-01T00:00:05Z", "2026-01-01_00:00:05-10.1.2.3.log") == ["ISO 8601"]


@pytest.mark.parametrize(
    ("string", "expected"),
    [
        ("2026-01-01", Instant.at(1_767_225_600, seconds=86_400)),
        ("2026-01-01T00:00Z", Instant.at(1_767_225_600, seconds=60)),
        ("2026-01-01T00:00:00.5Z", Instant.at(1_767_225_600, "5")),
        ("2025-12-31T23:59:60Z", Instant.at(1_767_225_600)),  # a leap second, as Unix counts it
        ("2025-12-31T24:00:00Z", Instant.at(1_767_225_600)),
    ],
)
def test_reads_the_precision_and_unusual_clocks(string, expected):
    assert NOTATION.read(string) == [(expected, "ISO 8601")]


@pytest.mark.parametrize(
    "string", ["2026-02-30", "2026-01-01T25:00:00Z", "2026-01-01T", "20260101"]
)
def test_rejects_other_strings(string):
    assert NOTATION.read(string) == []
