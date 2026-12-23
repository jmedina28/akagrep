"""Expected values: the digests of an empty file, as printed by md5sum, sha1sum and sha256sum."""

import pytest

from akagrep.notations.digest_hex import NOTATION

MD5 = "d41d8cd98f00b204e9800998ecf8427e"
SHA1 = "da39a3ee5e6b4b0d3255bfef95601890afd80709"
SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"


@pytest.mark.parametrize(
    ("digest", "label"), [(MD5, "MD5 hex"), (SHA1, "SHA-1 hex"), (SHA256, "SHA-256 hex")]
)
def test_finds_a_digest_in_any_case(labels, digest, label):
    assert labels(digest, f"{digest}  empty.txt") == [label]
    assert labels(digest, f"sha:{digest.upper()}") == [label]


def test_finds_a_digest_with_the_prefix_of_a_database(labels):
    assert labels(SHA1, f"0x{SHA1.upper()}") == ["SHA-1 hex"]
    assert labels(SHA1, f"\\x{SHA1}") == ["SHA-1 hex"]


def test_a_digest_inside_a_longer_one_does_not_count(labels):
    assert labels(MD5, MD5 + "00") == []
    assert labels(MD5, "0" * 32 + MD5) == []


@pytest.mark.parametrize("string", [MD5[:-1], "g" * 40, " " * 32, "ab\t" * 10 + "ab"])
def test_rejects_other_strings(string):
    assert NOTATION.read(string) == []
