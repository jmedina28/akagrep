"""Runs the examples in the README and in its picture and compares their output."""

import re
import shlex
from pathlib import Path
from xml.etree import ElementTree

import pytest

from akagrep.cli import main

ROOT = Path(__file__).parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
EXAMPLES = re.findall(r"^```console\n\$ akagrep (.+)\n((?:.+\n)+)```$", README, re.MULTILINE)
FORMS = re.findall(r"^\| `(.+?)` \| `(.+?)` \|", README, re.MULTILINE)


def test_the_readme_has_examples():
    assert len(EXAMPLES) == README.count("```console")


@pytest.mark.parametrize(("command", "output"), EXAMPLES)
def test_the_output_is_up_to_date(command, output, monkeypatch, capsys):
    monkeypatch.chdir(ROOT)
    main(shlex.split(command))
    assert capsys.readouterr().out.replace("\\", "/") == output


def test_the_readme_has_a_table():
    assert len(FORMS) == README.count("\n| `")


@pytest.mark.parametrize(("query", "form"), FORMS)
def test_the_forms_in_the_table_are_found(query, form, tmp_path):
    assert query not in form
    file = tmp_path / "app.log"
    file.write_text(form, encoding="utf-8")
    assert main(["find", query, str(file)]) == 0


def test_the_picture_is_up_to_date(monkeypatch, capsys):
    monkeypatch.chdir(ROOT)
    picture = ElementTree.parse("docs/demo.svg")
    texts = ["".join(text.itertext()) for text in picture.iter("{http://www.w3.org/2000/svg}text")]
    grep, _, akagrep, *output, note = texts
    query, folder = grep.removeprefix("$ grep -r ").split()
    assert akagrep == f"$ akagrep find {query} {folder}"
    assert not any(query in file.read_text(encoding="utf-8") for file in Path(folder).iterdir())
    main(["find", query, folder])
    assert capsys.readouterr().out.replace("\\", "/") == " ".join(output) + "\n"
    number = output[-1][note.index("^") : note.rindex("^") + 1]
    assert number.isdigit()
    assert note.endswith(f" this is {query}")
