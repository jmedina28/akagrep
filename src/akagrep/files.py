"""Reads text files the way they come out of servers, consoles and Windows tools."""

import codecs
import errno
import io
import stat
from collections.abc import Callable, Iterator
from pathlib import Path

BYTE_ORDER_MARKS = [
    (codecs.BOM_UTF8, "utf-8-sig"),
    (codecs.BOM_UTF32_LE, "utf-32"),  # before UTF-16, whose mark is the start of this one
    (codecs.BOM_UTF32_BE, "utf-32"),
    (codecs.BOM_UTF16_LE, "utf-16"),
    (codecs.BOM_UTF16_BE, "utf-16"),
]
# How compressed files start if they are read as UTF-8.
COMPRESSED = (
    "\x1f\ufffd",  # gzip and compress
    "BZh",  # bzip2
    "PK\x03\x04",  # zip
    "\ufffd7zXZ",  # xz
    "]\0\0",  # lzma
    "(\ufffd/\ufffd",  # zstd
    '\x04"M\x18',  # lz4
    "7z\ufffd\ufffd",
)


def walk(top: Path, on_error: Callable[[OSError], None]) -> Iterator[tuple[Path, bool]]:
    """Yield a path and everything below it, and whether each one is a file to read.

    Links are followed, but the content of a folder comes only once. What cannot be read is
    reported, because something that nobody looked at must not count as clean. Pipes, sockets and
    broken links have a name but no content.
    """
    pending = [top]
    seen: set[str] = set()  # on Windows, equal paths can be two folders that differ in case
    while pending:
        path = pending.pop()
        is_file = False
        try:
            mode = path.stat().st_mode
            if stat.S_ISCHR(mode) and path != top:
                # Git Bash can create a file called nul. Windows takes it for the device.
                raise OSError(errno.EINVAL, "not searched, because it is a device", str(path))
            if not stat.S_ISDIR(mode):
                # A pipe is only read if the user names it, as the shell does for <(command).
                is_file = stat.S_ISREG(mode) or path == top
            elif (folder := str(path.resolve())) not in seen:
                seen.add(folder)
                pending += sorted(path.iterdir(), reverse=True)
        except OSError as error:
            is_broken_link = isinstance(error, FileNotFoundError) and path.is_symlink()
            if path == top or not is_broken_link:
                on_error(error)
        yield path, is_file


def read_lines(file: io.BufferedReader, size: int = 0) -> Iterator[str]:
    """Yield the lines of a file without their line endings. The caller closes the file.

    `size` is the size that the file had at the start, or 0 if that is not known. What is added
    later is left out. It can be the results of akagrep, which would find its own output forever.
    """
    start = file.peek(4)
    encoding = next((name for mark, name in BYTE_ORDER_MARKS if start.startswith(mark)), "utf-8")
    text = io.TextIOWrapper(file, encoding=encoding, errors="replace")
    try:
        for number, line in enumerate(text):
            if number == 0 and line.startswith(COMPRESSED):
                raise OSError(errno.EINVAL, "not searched, because it is compressed")
            # The text comes in blocks, so the last old line can be a block behind the position.
            if number % 1000 == 999 and 0 < size < file.tell() - io.DEFAULT_BUFFER_SIZE:
                break
            yield line.rstrip("\n")
    finally:
        if not file.closed:
            text.detach()  # or it would close the file
