"""Expected values: the forms in section 4 of RFC 9562, written by hand."""

from uuid import UUID

import pytest

from akagrep.notations.uuid_text import NOTATION

TEXT = "c232ab00-9414-11ec-b3c8-9f6bdeced846"


@pytest.mark.parametrize("line", [TEXT, TEXT.upper(), f"/run/{TEXT}.1.log", f"urn:uuid:{TEXT}"])
def test_finds_the_usual_form(labels, line):
    assert labels(TEXT, line) == ["with hyphens"]


def test_finds_it_without_hyphens(labels):
    assert labels(TEXT, f"id={TEXT.replace('-', '')};") == ["without hyphens"]


@pytest.mark.parametrize("line", [f"0{TEXT}", f"{TEXT}0", TEXT.replace("-", "_")])
def test_ignores_other_strings(labels, line):
    assert labels(TEXT, line) == []


def test_queries_can_have_other_forms():
    for string in (f"{{{TEXT}}}", f"urn:uuid:{TEXT}"):
        assert NOTATION.read(string) == [(UUID(TEXT), "with hyphens")]


@pytest.mark.parametrize("string", ["c232ab00-941411ec-b3c89f6b-deced846", TEXT[:-1], "z" * 32])
def test_rejects_other_strings(string):
    assert NOTATION.read(string) == []
