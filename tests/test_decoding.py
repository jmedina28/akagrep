import pytest

from akagrep.decoding import printable, readings


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("a%20b%2Fc", "a b/c"),
        ("http%253A%252F%252Fhost", "http://host"),
        ("caf%C3%A9", "caf\u00e9"),
        (r"a\nb\tc\/d\u003de", "a\nb\tc/d=e"),
        (r"{\x22id\x22: 1}", '{"id": 1}'),
        (r"10\.1\.2\.3 a\:b\=c\-d", "10.1.2.3 a:b=c-d"),
        (r"\u{1b}[32mok", "ok"),
        (r"\U0001f4cd10", "\U0001f4cd10"),
        (r"\033[32mok \33[0m\0", "ok \0"),
        (r"\e[1;32mok\e[0m \E[1mok", "ok ok"),
        (r"backup\ 2026-01-01\ 00:00", "backup 2026-01-01 00:00"),
        ("web1^I10.1.2.3^M", "web1\t10.1.2.3\r"),
        ("one#012two", "one\ntwo"),
        ("#x1B[32mok", "ok"),
        ("Tm5h&#43;&#x2B;", "Tm5h++"),
        ("DE89&nbsp;3704", "DE89\u00a03704"),
        ("?id=3Dabc", "?id=abc"),
        ("ip=C2=A010.1.2.3 =1B[32mok", "ip\u00a010.1.2.3 ok"),
        ("bei:=A010=2E1=2E2=2E3", "bei:\ufffd10.1.2.3"),
        ("\x1b[1;32mok\x1b[0m \x1b(B\x1b[mok ^[[32mok", "ok ok ok"),
        ("done\x1b[2K\x1b[1Gnext", "done next"),
        ("[0m[32mok ESC[1mok", "ok ok"),
        ("[32m+[m[32mok ESC[01;31mESC[Kok", "+ok ok"),
        ("_x001B_[38;2;255;100;100mok", "_x001B_ok"),
        ("1\x000\x00.\x001\x00", "10.1"),
        (r"ip\u000010.1.2.3\u0000", "ip\x0010.1.2.3\0"),
        (b"peer 10.1.2.3 up".decode("utf-16-le"), "peer 10.1.2.3 up"),
    ],
    ids=ascii,
)
def test_escapes_are_undone(line, expected):
    assert readings(line)[0] == line
    assert expected in readings(line)


@pytest.mark.parametrize(
    "line", ["", "plain 100% text = #1", "a[5]m port=80 &amp; [main] \u5730", "x^2 [2026-01-01]"]
)
def test_other_lines_stay_as_they_are(line):
    assert readings(line) == [line]


def test_every_step_counts():
    # The next step takes %10 for an escape.
    assert readings("%2510.1.2.3") == ["%2510.1.2.3", "%10.1.2.3", "\x10.1.2.3"]
    # And \\200 looks like an escape too.
    assert "C:\\2001:db8::1" in readings("C:\\2001%3Adb8%3A%3A1")


def test_half_of_an_emoji_is_no_problem():
    assert readings(r"\ud83d\u5730\u5740\u5730\u5740 10.1.2.3")[1].endswith(" 10.1.2.3")


def test_the_number_of_steps_is_limited():
    assert len(readings("%" + "25" * 1000)) < 25


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("tab\tcaf\u00e9 \u3000 \u5730", "tab\tcaf\u00e9 \u3000 \u5730"),
        ("\x1b[31mred\x1b[0m", "red"),
        ("\x1b]0;title\x07", "\\x1b]0;title\\x07"),
        ("a\nb\u202ec", "a\\nb\\u202ec"),
        ("rate(x[5m])\t", "rate(x[5m])\t"),
    ],
)
def test_printable(text, expected):
    assert printable(text) == expected
