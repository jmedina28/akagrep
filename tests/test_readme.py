"""Runs the examples in the README and compares their output."""

import re
import shlex
from pathlib import Path

import pytest

from akagrep.cli import main

ROOT = Path(__file__).parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
EXAMPLES = re.findall(r"^```console\n\$ akagrep (.+)\n((?:.+\n)+)```$", README, re.MULTILINE)


def test_the_readme_has_examples():
    assert len(EXAMPLES) == README.count("```console")


@pytest.mark.parametrize(("command", "output"), EXAMPLES)
def test_the_output_is_up_to_date(command, output, monkeypatch, capsys):
    monkeypatch.chdir(ROOT)
    main(shlex.split(command))
    assert capsys.readouterr().out.replace("\\", "/") == output
