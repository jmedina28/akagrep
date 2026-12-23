"""An MD5, SHA-1 or SHA-2 digest in hex."""

from collections.abc import Iterator

from akagrep.kinds import DIGEST, DIGEST_NAMES
from akagrep.notation import Notation


def parse(string: str) -> Iterator[tuple[bytes, str]]:
    """Read the bytes of a digest. Its length tells which one it is."""
    if len(string) / 2 in DIGEST_NAMES and string.isalnum():
        digest = bytes.fromhex(string)
        yield digest, f"{DIGEST_NAMES[len(digest)]} hex"


NOTATION = Notation(
    kind=DIGEST,
    parse=parse,
    pattern="|".join(f"[0-9a-f]{{{2 * length}}}" for length in DIGEST_NAMES),
    examples={
        "da39a3ee5e6b4b0d3255bfef95601890afd80709": [
            "da39a3ee5e6b4b0d3255bfef95601890afd80709",
            "0xDA39A3EE5E6B4B0D3255BFEF95601890AFD80709",
        ],
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855": [
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        ],
    },
)
