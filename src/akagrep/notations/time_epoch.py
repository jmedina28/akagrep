"""Unix time: the seconds, milliseconds, microseconds or nanoseconds since 1970."""

import re
from collections.abc import Iterator

from akagrep.kinds import TIME, Instant
from akagrep.notation import Notation

# Nine digits of seconds start in 1973 and ten end in 2286. The digits after 0x are hex.
PATTERN = r"(?<!0x)[1-9](?:\d{8,9}|\d{11,12}|\d{14,15}|\d{17,18})(?:\.\d{1,20})?"
UNITS = {0: "seconds", 3: "milliseconds", 6: "microseconds", 9: "nanoseconds"}


def parse(string: str) -> Iterator[tuple[Instant, str]]:
    """Read a number by its length.

    The first nine or ten digits are always the seconds, and the rest are decimals with or
    without a point. More decimals make the time more precise.
    """
    if not re.fullmatch(PATTERN, string, re.ASCII):
        return
    whole, _, decimals = string.partition(".")
    seconds = whole[: 10 if len(whole) % 3 == 1 else 9]
    decimals = whole[len(seconds) :] + decimals
    yield Instant.at(int(seconds), decimals), f"Unix {UNITS[len(whole) - len(seconds)]}"


NOTATION = Notation(
    kind=TIME,
    parse=parse,
    pattern=PATTERN,
    examples={
        "2026-01-01T00:00:05Z": [
            "1767225605",
            "1767225605.214",
            "1767225605214",
            "1767225605214365",
            "1767225605214365879",
        ],
        "2026-01-01T00:00:05.214Z": ["1767225605"],
        "1980-05-17T00:00:00Z": ["327369600", "327369600000"],
    },
)
