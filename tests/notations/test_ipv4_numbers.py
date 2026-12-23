"""Expected values: plain arithmetic, and the connection from 172.16.3.1 that the kernel
documentation shows in Documentation/networking/proc_net_tcp.rst.
"""

from ipaddress import IPv4Address

import pytest

from akagrep.notations.ipv4_numbers import NOTATION, render


def test_reads_a_decimal_number():
    # 10 * 2**24 + 1 * 2**16 + 2 * 2**8 + 3
    assert NOTATION.read("167838211") == [(IPv4Address("10.1.2.3"), "decimal number")]
    assert NOTATION.read("4294967295") == [(IPv4Address("255.255.255.255"), "decimal number")]


def test_reads_hex_in_both_byte_orders():
    assert NOTATION.read("0302010A") == [
        (IPv4Address("3.2.1.10"), "hex"),
        (IPv4Address("10.1.2.3"), "little-endian hex"),
    ]


def test_eight_digits_can_be_decimal_or_hex():
    assert [str(address) for address, _ in NOTATION.read("20010101")] == [
        "1.49.84.117",
        "32.1.1.1",
        "1.1.1.32",
    ]


def test_finds_a_connection_in_proc_net_tcp(labels):
    line = "  46: 010310AC:9C4C 030310AC:1770 01 00000150:00000000 01:00000019 00000000"
    assert labels("172.16.3.1", line) == ["little-endian hex"]
    assert labels("172.16.3.3", line) == ["little-endian hex"]
    assert labels("172.16.3.2", line) == []


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ('{"client_ip": 167838211}', ["decimal number"]),
        ("1,167838211.0,ok", ["decimal number"]),
        ("saddr=0x0A010203 daddr=0x0A010204", ["hex"]),
        ("saddr=0xa010203", ["hex"]),
        ("1167838211 1678382110", []),
        ("0.167838211 167838211.5", []),
        ("0a0102030 y0a010203", []),
    ],
)
def test_finds_whole_numbers_only(labels, line, expected):
    assert labels("10.1.2.3", line) == expected


def test_hex_digits_can_look_like_a_decimal_number(labels):
    assert labels("1.2.3.4", "core.0x01020304.1") == ["hex"]


@pytest.mark.parametrize("string", ["42", "4294967296", "0167838211", "-167838211", "zzzzzzzz"])
def test_rejects_other_strings(string):
    assert NOTATION.read(string) == []


def test_addresses_that_would_match_every_small_number_are_left_out():
    assert list(render(IPv4Address("0.0.0.42"))) == []
