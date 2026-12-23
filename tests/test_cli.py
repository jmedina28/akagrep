import gzip
import os
import subprocess
import sys
from pathlib import Path

import pytest

from akagrep import cli
from akagrep.cli import main


@pytest.fixture
def logs(tmp_path):
    folder = tmp_path / "logs"
    folder.mkdir()
    (folder / "app.log").write_text("start\npeer 167838211 up\n", encoding="utf-8")
    (folder / "win.log").write_text("peer 10.1.2.3 up\n", encoding="utf-16")
    return folder


@pytest.fixture
def values(tmp_path):
    path = tmp_path / "values.txt"
    path.write_text("# customers\n\n192.168.7.7\n10.1.2.3\n", encoding="utf-8")
    return path


def test_find_prints_the_place_the_notation_and_the_line(logs, capsys):
    assert main(["find", "10.1.2.3", str(logs)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        f"{logs / 'app.log'}:2: [ipv4 decimal number] peer 167838211 up",
        f"{logs / 'win.log'}:1: [ipv4 dotted decimal] peer 10.1.2.3 up",
    ]


def test_find_returns_1_if_nothing_matches(logs, capsys):
    assert main(["find", "10.1.2.4", str(logs / "app.log"), str(logs / "win.log")]) == 1
    assert capsys.readouterr() == ("", "")


def test_find_reads_standard_input(tmp_path, monkeypatch, capsys):
    (tmp_path / "input").write_text("0302010A", encoding="utf-8")
    for arguments in (["find", "10.1.2.3"], ["find", "10.1.2.3", "-"]):
        with (tmp_path / "input").open(encoding="utf-8") as stdin:
            monkeypatch.setattr("sys.stdin", stdin)
            assert main(arguments) == 0
        expected = "(standard input):1: [ipv4 little-endian hex] 0302010A\n"
        assert capsys.readouterr().out == expected


def test_find_says_when_a_value_has_several_meanings(logs, capsys):
    main(["find", "1767225605", str(logs)])
    message = capsys.readouterr().err
    assert "1767225605 can be" in message
    assert "ipv4" in message
    assert "time" in message
    main(["find", "1767225605", "--kind", "ipv4", str(logs)])
    assert capsys.readouterr().err == ""
    main(["find", "0302010A", "--kind", "ipv4", str(logs)])  # the bytes can have two orders
    assert "0302010A can be 2 different ipv4 values" in capsys.readouterr().err


def test_control_characters_are_not_sent_to_the_terminal(tmp_path, capsys):
    path = tmp_path / "evil.log"
    path.write_bytes(b"\x1b[31m10.1.2.3\x1b[0m \x1b]0;title\x07 \ttab")
    assert main(["find", "10.1.2.3", str(path)]) == 0
    assert capsys.readouterr().out.endswith("] 10.1.2.3 \\x1b]0;title\\x07 \ttab\n")


def test_absent_names_the_line_of_the_list_and_not_the_value(logs, values, capsys):
    assert main(["absent", str(values), str(logs)]) == 1
    output = capsys.readouterr()
    assert output.out.splitlines() == [
        f"{logs / 'app.log'}:2: mentions values.txt:4 as ipv4 decimal number",
        f"{logs / 'win.log'}:1: mentions values.txt:4 as ipv4 dotted decimal",
    ]
    assert "10.1.2.3" not in output.out + output.err


def test_absent_looks_at_names_and_does_not_print_them(tmp_path, values, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "hosts" / "10.1.2.3"
    (folder / "192.168.7.7").mkdir(parents=True)
    (folder / "app.log").write_text("peer 167838211 up\n", encoding="utf-8")
    assert main(["absent", str(values), "hosts"]) == 1
    assert capsys.readouterr().out.replace("\\", "/").splitlines() == [
        "hosts/***: the name mentions values.txt:4 as ipv4 dotted decimal",
        "hosts/***/***: the name mentions values.txt:3 as ipv4 dotted decimal",
        "hosts/***/app.log:1: mentions values.txt:4 as ipv4 decimal number",
    ]


def test_a_folder_and_a_file_do_not_make_an_escape_together(tmp_path, values, capsys):
    (tmp_path / "logs" / "v10.1.2.3").mkdir(parents=True)  # \v10.1.2.3 on Windows
    (tmp_path / "logs" / "v10.1.2.3" / "app.log").write_text("ok\n", encoding="utf-8")
    assert main(["absent", str(values), str(tmp_path / "logs")]) == 0
    assert capsys.readouterr() == ("", "")


def test_values_with_a_slash_are_hidden_too():
    class Slash:
        def search(self, text):
            return "a/b" in text

    assert cli.hide_values(Path("logs/a/b.log"), Slash()) == "***"
    assert cli.hide_values(Path("logs/a.log"), Slash()) == str(Path("logs/a.log"))


def test_paths_can_stand_on_both_sides_of_an_option(tmp_path, logs, values, capsys):
    clean = tmp_path / "clean.log"
    clean.write_text("ok\n", encoding="utf-8")
    assert main(["absent", str(values), str(clean), "--kind", "ipv4", str(logs / "app.log")]) == 1
    assert "app.log:2" in capsys.readouterr().out


def test_absent_returns_0_if_no_value_is_left(tmp_path, values, capsys):
    clean = tmp_path / "clean.log"
    clean.write_text("peer IP_1 up\n", encoding="utf-8")
    assert main(["absent", str(values), str(clean)]) == 0
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize("content", ["", "# only a comment\n", "10.1.2.3\nsecret-host\n"])
def test_absent_does_not_pass_with_a_list_it_cannot_use(tmp_path, logs, content, capsys):
    path = tmp_path / "list.txt"
    path.write_text(content, encoding="utf-8")
    assert main(["absent", str(path), str(logs)]) == 2
    error = capsys.readouterr().err
    assert "list.txt" in error
    assert "secret-host" not in error


def test_absent_refuses_a_value_that_it_would_not_find(tmp_path, logs, monkeypatch, capsys):
    path = tmp_path / "list.txt"
    path.write_text("10.1.2.3\n", encoding="utf-8")
    monkeypatch.setattr("akagrep.cli.Searcher.search", lambda self, line: [])
    assert main(["absent", str(path), str(logs)]) == 2
    assert "list.txt:1 would not be found" in capsys.readouterr().err


def test_files_that_cannot_be_read_are_reported_and_the_rest_is_searched(logs, values, capsys):
    missing = logs / "missing.log"
    assert main(["find", "10.1.2.3", str(missing), str(logs)]) == 2
    output = capsys.readouterr()
    assert len(output.out.splitlines()) == 2
    assert "missing.log" in output.err
    assert main(["absent", str(missing), str(logs)]) == 2
    assert main(["absent", str(values), str(missing)]) == 2


def test_errors_do_not_show_a_value_either(tmp_path, values, capsys):
    (tmp_path / "logs").mkdir()
    (tmp_path / "logs" / "10.1.2.3.log.gz").write_bytes(gzip.compress(b"peer 10.1.2.3 up"))
    assert main(["absent", str(values), str(tmp_path / "logs")]) == 2
    assert main(["absent", str(values), str(tmp_path / "10.1.2.3")]) == 2
    output = capsys.readouterr()
    assert "***: not searched, because it is compressed" in output.err
    assert "10.1.2.3" not in output.out + output.err


def test_an_error_in_the_middle_of_a_file_is_reported(logs, monkeypatch, capsys):
    def fail(file, size):
        yield "10.1.2.3"
        raise OSError(5, "Input/output error")

    monkeypatch.setattr(cli, "read_lines", fail)
    assert main(["find", "10.1.2.3", str(logs / "app.log")]) == 2
    output = capsys.readouterr()
    assert output.err == f"akagrep: {logs / 'app.log'}: Input/output error\n"
    assert len(output.out.splitlines()) == 1


def test_searching_nothing_is_an_error(tmp_path, values, monkeypatch, capsys):
    (tmp_path / "empty").mkdir()
    assert main(["absent", str(values), str(tmp_path / "empty")]) == 2
    assert "nothing to search" in capsys.readouterr().err
    # A script whose variable with the path is empty reads standard input by mistake.
    with Path(os.devnull).open(encoding="utf-8") as stdin:
        monkeypatch.setattr("sys.stdin", stdin)
        assert main(["absent", str(values)]) == 2
    assert "nothing to search" in capsys.readouterr().err


@pytest.mark.parametrize(
    "arguments",
    [
        ["absent", "values.txt", ""],
        ["find", "10.1.2.3", "--unknown", "logs"],
        ["notations", "logs"],
        ["find"],
        [],
    ],
)
def test_wrong_usage_is_an_error(arguments, capsys):
    with pytest.raises(SystemExit) as stop:
        main(arguments)
    assert stop.value.code == 2
    assert "usage: akagrep" in capsys.readouterr().err


def test_a_value_that_nobody_can_read_is_an_error(logs, capsys):
    assert main(["find", "hello", str(logs)]) == 2
    assert capsys.readouterr().err == "akagrep: hello cannot be read as any known value\n"


def test_notations_shows_examples(capsys):
    assert main(["notations"]) == 0
    output = capsys.readouterr().out
    assert "An IPv4 address as a single number" in output
    assert "167838211" in output


def akagrep(*arguments, **options):
    command = [sys.executable, "-m", "akagrep", *arguments]
    return subprocess.run(command, text=True, stderr=subprocess.PIPE, check=False, **options)


def test_the_output_file_is_not_searched(logs):
    results = logs / "aaa.txt"
    with results.open("w") as file:
        first = akagrep("find", "10.1.2.3", str(logs), stdout=file)
    assert (first.returncode, first.stderr) == (0, "")
    with results.open("a") as file:
        second = akagrep("find", "10.1.2.3", str(logs), stdout=file)
    assert second.returncode == 2  # it had content that nobody looked at
    assert "aaa.txt: not searched, because the results go there" in second.stderr
    assert len(results.read_text().splitlines()) == 4


def test_results_that_another_program_writes_do_not_go_round_in_circles(logs):
    """PowerShell does this with "> results.txt"."""
    (logs / "app.log").write_text("peer 10.1.2.3 up\n" * 20_000, encoding="utf-8")
    command = [sys.executable, "-m", "akagrep", "find", "10.1.2.3", str(logs)]
    with (
        (logs / "results.txt").open("wb") as results,
        subprocess.Popen(command, stdout=subprocess.PIPE) as process,
    ):
        while block := process.stdout.read1():
            results.write(block)
            results.flush()
            assert results.tell() < 50_000_000
    assert process.returncode == 0


def test_the_output_file_can_be_the_input_by_mistake(logs):
    log = logs / "app.log"
    with log.open() as stdin, log.open("a") as stdout:
        assert akagrep("find", "10.1.2.3", stdin=stdin, stdout=stdout).returncode == 2
    assert len(log.read_text().splitlines()) == 2


def test_nobody_has_to_read_the_whole_output(tmp_path):
    log = tmp_path / "big.log"
    log.write_text("peer 10.1.2.3 up\n" * 20_000, encoding="utf-8")
    command = [sys.executable, "-m", "akagrep", "find", "10.1.2.3", str(log)]
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
        assert process.stdout.readline().endswith(b"peer 10.1.2.3 up" + os.linesep.encode())
        process.stdout.close()  # what "| head -1" does
        assert process.stderr.read() == b""
    assert process.returncode == 2


def run_with(main):
    script = f"import akagrep.cli as cli\n{main}\ncli.main = main\ncli.run()"
    command = [sys.executable, "-c", script]
    return subprocess.run(command, capture_output=True, text=True, check=False)


def test_a_crash_does_not_look_like_a_clean_result():
    result = run_with("def main(): return 1 / 0")
    assert result.returncode == 2
    assert "ZeroDivisionError" in result.stderr


def test_an_interruption_does_not_look_like_a_clean_result():
    result = run_with("def main(): raise KeyboardInterrupt")
    assert (result.returncode, result.stderr) == (130, "")
