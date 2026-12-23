"""The kinds of values that can have more than one notation, even if they have only one so far.

Every other kind is defined next to its notation.
"""

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from ipaddress import IPv4Address, IPv6Address
from uuid import UUID

from akagrep.notation import Kind

SECOND = 1_000_000_000
DAY = 86_400 * SECOND
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
CALENDAR = 146_097 * 86_400  # seconds in 400 years, after which the dates repeat
DIGEST_NAMES = {16: "MD5", 20: "SHA-1", 28: "SHA-224", 32: "SHA-256", 48: "SHA-384", 64: "SHA-512"}


@dataclass(frozen=True)
class Instant:
    """A time with the precision it was written with, in nanoseconds since 1970 UTC.

    It lasts from `start` up to but not including `end`: "12:00:05" is one second long and
    "12:00:05.250" one millisecond. A number of milliseconds is
    `Instant(number * 1_000_000, (number + 1) * 1_000_000)`.

    Set `every_year` for a string that has no year, such as "Feb 29 12:00:05", and use the year
    2000, which has all days. `offset` is what the clock was ahead of UTC where it was written.
    """

    start: int
    end: int
    every_year: bool = False
    offset: int = field(default=0, compare=False)

    def __post_init__(self) -> None:
        if self.start >= self.end:
            raise TypeError("an instant has to end after it starts")

    @classmethod
    def at(
        cls, moment: datetime | int, fraction: str = "", seconds: int = 1, every_year: bool = False
    ) -> "Instant":
        """Return the time that starts at a date or at a number of seconds since 1970.

        The digits after the decimal point go into `fraction` and make it shorter than a second.
        `seconds` makes it longer, for a string that only has the minute or the day. A date
        without a time zone is in UTC.
        """
        offset = 0
        if isinstance(moment, datetime):
            if moment.microsecond:
                raise TypeError("the digits after the decimal point have to be in fraction")
            local = moment.replace(tzinfo=UTC)
            aware = moment if moment.tzinfo else local
            offset = (local - aware) // timedelta(seconds=1) * SECOND
            moment = (aware - EPOCH) // timedelta(seconds=1)
        digits = fraction[:9]
        length = seconds * SECOND // 10 ** len(digits)
        start = moment * SECOND + int(digits or "0") * length
        return cls(start, start + length, every_year, offset)

    def is_mentioned_by(self, found: "Instant") -> bool:
        """Tell whether a time that was found is this one, as far as its precision goes.

        A second is mentioned by every millisecond in it, and a millisecond by the second that it
        belongs to. A minute or a day is too vague to mention a second. A day is mentioned by the
        times that belong to it in UTC, and also by those that have its date in their own time zone.
        """
        wanted = self
        if wanted.every_year or found.every_year:
            wanted, found = wanted._in_2000(), found._in_2000()
        length = wanted.end - wanted.start
        if found.end - found.start > max(SECOND, length):
            return False
        in_utc = wanted.start < found.end and found.start < wanted.end
        return in_utc or (length == DAY and wanted.start <= found.start + found.offset < wanted.end)

    def _in_2000(self) -> "Instant":
        """Return the same day and clock in the year 2000."""
        seconds = self.start // SECOND
        moment = (EPOCH + timedelta(seconds=seconds % CALENDAR)).replace(year=2000)
        shift = ((moment - EPOCH) // timedelta(seconds=1) - seconds) * SECOND
        return replace(self, start=self.start + shift, end=self.end + shift)


IPV4 = Kind[IPv4Address]("ipv4")
IPV6 = Kind[IPv6Address]("ipv6")
MAC = Kind[bytes]("mac")
UUIDS = Kind[UUID]("uuid")
DIGEST = Kind[bytes]("digest")
TIME = Kind[Instant]("time", same=Instant.is_mentioned_by)
