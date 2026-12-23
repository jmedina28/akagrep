"""Expected values: the lines follow the manual page of tcpdump(1) and RFC 1035, section 3.5."""

import pytest

from akagrep.notations.ipv4_dotted import NOTATION


@pytest.mark.parametrize(
    "line",
    [
        "10.1.2.3",
        "http://10.1.2.3:8080/",
        "Bye 10.1.2.3.",
        "IP 10.1.2.3.51817 > 10.9.0.2.53: UDP",
        "/backup/10.1.2.3.20260101.log",
    ],
)
def test_finds_the_address_and_what_can_follow_it(labels, line):
    assert labels("10.1.2.3", line) == ["dotted decimal"]


@pytest.mark.parametrize(
    "line",
    [
        "110.1.2.3",
        "10.1.2.30",
        "1.10.1.2.3",
        "10.1.2.3.4.5",
        "v10.1.2.3",
        "10.1.2.3.in-addr.arpa",
        "10.1.2.3.zen.spamhaus.org",
        "10.1.2.3.bl.spamcop.net",
    ],
)
def test_ignores_other_numbers_with_the_same_digits(labels, line):
    assert labels("10.1.2.3", line) == []


@pytest.mark.parametrize(
    "string", ["10.1.2", "256.1.2.3", "10.1.2.3.4.5", "010.1.2.3", "10.1.2.3.example"]
)
def test_rejects_other_strings(string):
    assert NOTATION.read(string) == []
