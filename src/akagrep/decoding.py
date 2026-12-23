"""Undoes what logs, consoles and web servers do to the characters of a line."""

import re
import unicodedata

PERCENT = re.compile(r"(?:%[0-9A-Fa-f]{2})+")
# In mail: a few characters of ASCII, the space of Latin-1 that does not break, and all of UTF-8.
QUOTED_PRINTABLE = re.compile(r"=(?:1B|2[BE]|3[AD]|A0)|=[C-F][0-9A-F](?:=[89AB][0-9A-F])+")
ESCAPE = re.compile(
    r"\\u(?P<json>[0-9A-Fa-f]{4})"
    r"|\\u\{(?P<rust>[0-9A-Fa-f]{1,5})\}"  # also PHP, Swift and JavaScript
    r"|\\U000(?P<python>[0-9A-Fa-f]{5})"
    r"|[\\#]x(?P<byte>[0-9A-Fa-f]{2})"  # #x1B in the XML reports of pytest
    r"|\\(?P<octal>[0-3][0-7]{2}|[0-7]{1,2}(?![0-7]))"  # \033 and \33, or \303\251 in git
    r"|#(?P<rsyslog>0[0-3][0-7])"
    r"|&#(?P<html>[0-9]{1,6});"
    r"|&#[xX](?P<xml>[0-9A-Fa-f]{1,5});"
    r"|&(?P<space>nbsp);"
    r"|\^(?P<caret>[A-Z])"  # ^I and ^M in the output of cat -v
    r"|\\(?P<letter>[abeEfnrtv/:=.+ -])"
)
BASES = {"octal": 8, "rsyslog": 8, "html": 10}  # the others are in hex
TERMINAL_CODE = re.compile(r"(?:\x1b|\^\[)(?:\[[0-?]*[ -/]*([@-~])|\([0-9A-Z])")
# Text that was copied from a screen has lost the first character, or has the ESC that less shows.
# After any other letter or digit it is the rest of an escape, such as \u001b[32m.
COPIED_COLOR = re.compile(
    r"ESC\[[0-9;]{0,40}[mK]|(?<![0-9A-Za-z])(?:\[(?:[0-9;]{1,40}m|[mK](?![a-z])))+"
)
# UTF-8 looks like Chinese if it is read as UTF-16.
UTF8_IN_UTF16 = re.compile(r"[\u2000-\u7eff]{4}")

# A quick look, because most lines have nothing to decode.
NEEDS_DECODING = re.compile(
    r"[%\\\0\x1b]|&#|&nbsp;|#[0x]|=(?:1B|2[BE]|3[AD]|A0|[C-F][0-9A-F]=)|\^[A-Z\[]"
    r"|ESC\[|\[(?:[0-9;]{1,40}m|[mK](?![a-z]))|[\u2000-\u7eff]{4}"
)


def readings(line: str) -> list[str]:
    """Return a line as it is written, and what each way to decode it makes of it.

    The results are decoded again, because one escape can hide another: %252F is %2F and then /.
    All of them count, because it can also go wrong. After %2510.1.2.3 comes %10.1.2.3, where %10
    is not an escape any more, and the \\200 in C:\\2001%3Adb8%3A%3A1 never was one.
    """
    texts = [line]
    for text in texts:  # the list grows as long as there is something to decode
        if len(texts) < 16 and NEEDS_DECODING.search(text):
            for decoded in (
                PERCENT.sub(_decode_bytes, text),
                ESCAPE.sub(_unescape, text),
                QUOTED_PRINTABLE.sub(_decode_bytes, text),
                COPIED_COLOR.sub("", TERMINAL_CODE.sub(_remove_code, text)),
                text.replace("\0", ""),  # UTF-16 that was read as UTF-8
                _read_as_utf8(text),
            ):
                if decoded not in texts:
                    texts.append(decoded)
    return texts


def _unescape(escape: re.Match[str]) -> str:
    name = escape.lastgroup or ""
    text = escape[name]
    if name == "caret":
        return chr(ord(text) - 64)
    if name == "space":
        return "\u00a0"
    if name == "letter":
        others = "\n" if text.isalpha() else text
        return {"e": "\x1b", "E": "\x1b", "t": "\t"}.get(text, others)
    return chr(int(text, BASES.get(name, 16)))


def _decode_bytes(escape: re.Match[str]) -> str:
    return bytes.fromhex(re.sub("[%=]", "", escape[0])).decode(errors="replace")


def _remove_code(code: re.Match[str]) -> str:
    # Colors (m), the K that grep adds and a change of the alphabet can stand inside a word. The
    # others jump to another place on the screen.
    return "" if code[1] in ("m", "K", None) else " "


def _read_as_utf8(text: str) -> str:
    """Read a line again that was added to a UTF-16 file, as cmd does after PowerShell."""
    if not UTF8_IN_UTF16.search(text):
        return text
    return text.encode("utf-16-le", "surrogatepass").decode(errors="replace")


def printable(text: str) -> str:
    """Make a text safe to print. Control characters could change what a terminal shows."""
    if text.isprintable():
        return text
    return "".join(
        c.encode("unicode_escape").decode() if _is_control(c) and c != "\t" else c
        for c in TERMINAL_CODE.sub(_remove_code, text.replace("\0", ""))
    )


def _is_control(character: str) -> bool:
    return unicodedata.category(character) in {"Cc", "Cf", "Cn", "Co", "Cs", "Zl", "Zp"}
