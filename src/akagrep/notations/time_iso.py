"""A date, alone or with a time, in the form of ISO 8601 and RFC 3339."""

import re
from collections.abc import Iterator
from datetime import datetime, timedelta

from akagrep.kinds import TIME, Instant
from akagrep.notation import Notation

# After a comma or a sign can also come the next column of a CSV file. The decimals are not a
# year, and hours without minutes only count as an offset right after the time.
FRACTION = r"[.,](\d{1,20})(?!-\d\d-)"
OFFSET = r" ?z| ?[+-][01]\d:?[0-5]\d|[+-][01]\d(?![:.]?\d)"
CLOCK = rf"([01]\d|2[0-4]):([0-5]\d)(?::([0-5]\d|60)(?:{FRACTION})?)?({OFFSET})?"
PATTERN = rf"(\d{{4}}-\d\d-\d\d)(?:z|[t \t+_]{CLOCK})?"


def parse(string: str) -> Iterator[tuple[Instant, str]]:
    """Read a time. Without an offset it is in UTC."""
    match = re.fullmatch(PATTERN, string, re.ASCII)
    if not match:
        return
    date, hours, minutes, seconds, fraction, offset = match.groups()
    clock = timedelta(hours=int(hours or 0), minutes=int(minutes or 0), seconds=int(seconds or 0))
    moment = datetime.fromisoformat(date) + clock
    if offset:
        zone = datetime.fromisoformat(f"{date}T00:00{offset.strip().upper()}").tzinfo
        moment = moment.replace(tzinfo=zone)
    length = 1 if seconds else 60 if hours else 86_400
    yield Instant.at(moment, fraction or "", length), "ISO 8601"


NOTATION = Notation(
    kind=TIME,
    parse=parse,
    pattern=PATTERN,
    examples={
        "2026-01-01T00:00:05Z": [
            "2026-01-01T00:00:05Z",
            "2026-01-01 00:00:05,214",
            "2025-12-31T19:00:05.214-05:00",
            "2026-01-01 01:00:05+01",
        ],
        "2026-01-01": ["2026-01-01", "2026-01-01 09:30", "2026-01-01T23:59:59Z"],
    },
)
