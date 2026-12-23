"""An IPv6 address in any of its forms: compressed, with leading zeros, in uppercase."""

import re
from collections.abc import Iterator
from ipaddress import IPv6Address

from akagrep.kinds import IPV6
from akagrep.notation import Notation


def parse(string: str) -> Iterator[tuple[IPv6Address, str]]:
    """Read an address without a zone, and with or without a port after it.

    Some programs print a port without brackets. In 2001:db8::1:443, the 443 can be a port or the
    last group of the address, so both count.
    """
    if "%" in string:
        return
    address, _, port = string.rpartition(":")
    if re.fullmatch(r"[1-9]\d{1,4}", port) and ("::" in address or string.count(":") == 8):
        yield IPv6Address(address), "text with port"
    yield IPv6Address(string), "text"


NOTATION = Notation(
    kind=IPV6,
    parse=parse,
    pattern=r"(?:[0-9a-f]{0,4}:){2,8}(?:\d{1,3}(?:\.\d{1,3}){3}|[0-9a-f]{1,4}|(?<=::)(?<!:::))",
    examples={
        "2001:db8::1": [
            "2001:db8::1",
            "2001:DB8:0:0:0:0:0:1",
            "2001:0db8:0000:0000:0000:0000:0000:0001",
        ],
        "64:ff9b::a01:203": ["64:ff9b::10.1.2.3"],
    },
)
