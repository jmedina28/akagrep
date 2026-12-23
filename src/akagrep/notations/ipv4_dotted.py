"""An IPv4 address in the usual dotted form."""

from collections.abc import Iterator
from ipaddress import IPv4Address

from akagrep.kinds import IPV4
from akagrep.notation import Notation


def parse(string: str) -> Iterator[tuple[IPv4Address, str]]:
    """Read an address. A fifth number can be a port from tcpdump or a date in a file name."""
    numbers = string.split(".")
    if len(numbers) == 5 and numbers[4].isdecimal():
        numbers.pop()
    yield IPv4Address(".".join(numbers)), "dotted decimal"


NOTATION = Notation(
    kind=IPV4,
    parse=parse,
    # In 10.1.2.3.in-addr.arpa and in queries for blocklists of mail servers, the numbers are in
    # reverse. Such a name belongs to 3.2.1.10.
    pattern=r"\d{1,3}(?:\.\d{1,3}){3}(?:\.\d{1,20})?"
    r"(?!\.in-addr\.arpa|\.zen\.spamhaus\.org|\.bl\.spamcop\.net)",
    examples={"10.1.2.3": ["10.1.2.3", "10.1.2.3.443"]},
)
