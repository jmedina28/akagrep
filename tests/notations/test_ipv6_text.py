"""Expected values: the ways to write 2001:db8::1 in section 2 of RFC 5952."""

import pytest

from akagrep.notations.ipv6_text import NOTATION


@pytest.mark.parametrize(
    "string",
    ["2001:db8::1", "2001:db8:0:0:0:0:0:1", "2001:0db8::0001", "2001:DB8::1", "2001:db8:0:0::1"],
)
def test_finds_every_form(labels, string):
    assert labels("2001:db8::1", f"peer [{string}]:443") == ["text"]
    assert labels("2001:db8::1", f"addr:{string}/64") == ["text"]


@pytest.mark.parametrize(
    "line",
    [
        "64 bytes from 2001:db8::1: icmp_seq=1 ttl=64",
        "access.log:12:2001:db8::1 - - GET /",
        "GET /?ip=2001%3Adb8%3A%3A1",
        "via 2001:db8::1%eth0 dev eth0",
    ],
)
def test_finds_it_next_to_other_colons(labels, line):
    assert labels("2001:db8::1", line) == ["text"]


def test_finds_it_before_a_port_without_brackets(labels):
    assert labels("2001:db8::1", "/2001:db8:0:0:0:0:0:1:8080 connected") == ["text with port"]
    line = "tcp6  0  0 2001:db8::1:443  2001:db8::2:51817  ESTABLISHED"
    assert labels("2001:db8::1", line) == ["text with port"]
    assert labels("2001:db8::2", line) == ["text"]
    # It can also be the last group of an address.
    assert labels("2001:db8::1:443", line) == ["text with port", "text"]


def test_an_address_that_ends_with_two_colons(labels):
    assert labels("2001:db8::", "route to 2001:db8::: unreachable") == ["text"]
    assert labels("::", "listening on [::]:80") == ["text"]


@pytest.mark.parametrize("line", ["2001:db8::10", "2001:db8::1:1", "12:34:56", "std::vector", "::"])
def test_ignores_other_strings(labels, line):
    assert labels("2001:db8::1", line) == []


@pytest.mark.parametrize("string", ["::g", "1:2:3", "1::2::3", "fe80::1%eth0"])
def test_rejects_other_strings(string):
    assert NOTATION.read(string) == []
