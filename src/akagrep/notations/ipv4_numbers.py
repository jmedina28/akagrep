"""An IPv4 address as a single number: in decimal, in hex or as /proc/net/tcp prints it."""

from collections.abc import Iterator
from ipaddress import IPv4Address

from akagrep.kinds import IPV4
from akagrep.notation import Notation

# Logs are full of small numbers. This leaves out 0.0.0.0/8, which no host can have.
SMALLEST = 2**24


def parse(string: str) -> Iterator[tuple[IPv4Address, str]]:
    """Read a decimal number or hex digits.

    The kernel prints an address the way it is stored in memory, so on most machines the bytes
    are reversed. The digits do not tell which order they have, and both are possible.
    """
    if string.isdecimal() and string[0] != "0" and int(string) >= SMALLEST:
        yield IPv4Address(int(string)), "decimal number"
    if len(string) in (7, 8):  # hex() and %x leave out a zero at the start
        packed = bytes.fromhex(string.zfill(8))
        yield IPv4Address(packed), "hex"
        yield IPv4Address(packed[::-1]), "little-endian hex"


def render(address: IPv4Address) -> Iterator[str]:
    """List the ways to write the address as a number."""
    if int(address) >= SMALLEST:
        yield str(int(address))
        for packed in (address.packed, address.packed[::-1]):
            yield packed.hex()
            yield packed.hex().removeprefix("0")


NOTATION = Notation(
    kind=IPV4,
    parse=parse,
    render=render,
    examples={"10.1.2.3": ["167838211", "0x0a010203", "0xa010203", "0302010A"]},
)
