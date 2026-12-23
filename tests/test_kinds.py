from datetime import UTC, datetime, timedelta, timezone

import pytest

from akagrep.kinds import SECOND, Instant


def test_an_instant_is_as_long_as_it_is_precise():
    assert Instant.at(5) == Instant(5 * SECOND, 6 * SECOND)
    assert Instant.at(5, "25") == Instant(5_250_000_000, 5_260_000_000)
    assert Instant.at(5, "1234567891") == Instant(5_123_456_789, 5_123_456_790)
    assert Instant.at(60, seconds=60) == Instant(60 * SECOND, 120 * SECOND)


def test_dates_are_utc_unless_they_say_otherwise():
    two_hours_east = timezone(timedelta(hours=2))
    assert Instant.at(datetime(1970, 1, 1, 0, 1)) == Instant.at(60)
    assert Instant.at(datetime(1970, 1, 1, 0, 1, tzinfo=UTC)) == Instant.at(60)
    assert Instant.at(datetime(1970, 1, 1, 2, 1, tzinfo=two_hours_east)) == Instant.at(60)


def test_mistakes_that_would_lose_precision_are_errors():
    with pytest.raises(TypeError, match="fraction"):
        Instant.at(datetime(2026, 1, 1, microsecond=250_000))
    with pytest.raises(TypeError, match="end after it starts"):
        Instant(5, 5)


@pytest.mark.parametrize(
    ("wanted", "found", "expected"),
    [
        (Instant.at(5), Instant.at(5, "999"), True),
        (Instant.at(5), Instant.at(6), False),
        (Instant.at(5, "999"), Instant.at(5), True),
        (Instant.at(5, "999"), Instant.at(5, "998"), False),
        (Instant.at(5), Instant.at(0, seconds=60), False),
        (Instant.at(0, seconds=60), Instant.at(5), True),
        (Instant.at(0, seconds=60), Instant.at(0, seconds=60), True),
    ],
)
def test_a_time_is_mentioned_by_others_that_are_precise_enough(wanted, found, expected):
    assert wanted.is_mentioned_by(found) is expected


def test_a_day_is_mentioned_by_times_with_its_date_in_any_time_zone():
    day = Instant.at(datetime(1985, 4, 12), seconds=86_400)
    east, west = timezone(timedelta(hours=2)), timezone(timedelta(hours=-5))
    assert day.is_mentioned_by(Instant.at(datetime(1985, 4, 12, tzinfo=east)))  # 22:00 in UTC
    assert day.is_mentioned_by(Instant.at(datetime(1985, 4, 12, 23, 30, tzinfo=west)))
    assert day.is_mentioned_by(Instant.at(datetime(1985, 4, 11, 23, 30, tzinfo=west)))
    assert not day.is_mentioned_by(Instant.at(datetime(1985, 4, 13, 2, tzinfo=east)))
    midnight = Instant.at(datetime(1985, 4, 12))
    assert not midnight.is_mentioned_by(Instant.at(datetime(1985, 4, 12, tzinfo=east)))


@pytest.mark.parametrize(
    ("wanted", "expected"),
    [
        (Instant.at(datetime(2024, 2, 29, 12, 0, 5)), True),
        (Instant.at(datetime(1996, 2, 29, 12, 0, 5), "250"), True),
        (Instant.at(datetime(2024, 2, 29), seconds=86_400), True),
        (Instant.at(datetime(2000, 2, 29, 12, 0, 5), every_year=True), True),
        (Instant.at(datetime(1604, 2, 29, 12, 0, 5)), True),
        (Instant.at(281_474_976_710, "655"), False),  # the year 10889, the last one of a ULID
        (Instant.at(datetime(2024, 2, 29, 12, 0, 6)), False),
        (Instant.at(datetime(2025, 3, 1, 12, 0, 5)), False),
    ],
)
def test_a_time_without_a_year_is_mentioned_by_every_year(wanted, expected):
    noon = Instant.at(datetime(2000, 2, 29, 12, 0, 5), every_year=True)
    assert wanted.is_mentioned_by(noon) is expected
    assert noon.is_mentioned_by(wanted) is (expected and wanted.end - wanted.start < 10**10)
