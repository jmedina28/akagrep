"""A UUID with or without hyphens."""

import re
from collections.abc import Iterator
from uuid import UUID

from akagrep.kinds import UUIDS
from akagrep.notation import Notation

PATTERN = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}|[0-9a-f]{32}"


def parse(string: str) -> Iterator[tuple[UUID, str]]:
    """Read a UUID. A query can also be in braces or start with urn:uuid."""
    digits = string.removeprefix("urn:uuid:").strip("{}")
    if re.fullmatch(PATTERN, digits):
        yield UUID(digits), "with hyphens" if "-" in digits else "without hyphens"


NOTATION = Notation(
    kind=UUIDS,
    parse=parse,
    pattern=PATTERN,
    examples={
        "c232ab00-9414-11ec-b3c8-9f6bdeced846": [
            "c232ab00-9414-11ec-b3c8-9f6bdeced846",
            "C232AB00-9414-11EC-B3C8-9F6BDECED846",
            "c232ab00941411ecb3c89f6bdeced846",
        ],
    },
)
