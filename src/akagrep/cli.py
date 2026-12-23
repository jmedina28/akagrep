"""The command line."""

import argparse
import errno
import io
import os
import stat
import sys
import traceback
from collections.abc import Callable, Iterator, Sequence
from importlib.metadata import version
from pathlib import Path
from typing import Any, cast

from akagrep.decoding import printable
from akagrep.files import read_lines, walk
from akagrep.notation import Notation
from akagrep.notations import load_notations
from akagrep.search import Query, Searcher, read_query

Notations = dict[str, Notation[Any]]
STANDARD_INPUT = Path("(standard input)")


class UsageError(Exception):
    """A mistake that the user can correct."""


class Files:
    """The files to search. It reports the ones that it cannot read and goes on.

    `hide` returns a path as it can be shown to everybody.
    """

    def __init__(self, paths: Sequence[str], hide: Callable[[Path], str] = str) -> None:
        self.paths = paths or ["-"]
        self.hide = hide
        self.output = output_file()
        self.count = 0
        self.failed = False

    def read(self) -> Iterator[tuple[Path, Iterator[str]]]:
        """Yield every file with its lines, and every folder without any."""
        for name in self.paths:
            if name == "-":
                stdin = cast(io.BufferedReader, sys.stdin.buffer)
                yield STANDARD_INPUT, self._lines(STANDARD_INPUT, stdin)
                continue
            for path, is_file in walk(Path(name), self._report):
                if not is_file:
                    yield path, iter(())
                    continue
                try:
                    with path.open("rb") as file:
                        yield path, self._lines(path, file)
                except OSError as error:
                    self._report(error, path)
        if not self.count:
            complain("there is nothing to search")
            self.failed = True

    def show(self, path: Path) -> str:
        """Return a path as it can be printed."""
        return printable(self.hide(path))

    def _lines(self, path: Path, file: io.BufferedReader) -> Iterator[str]:
        try:
            is_empty = not file.peek(1)
            status = os.fstat(file.fileno())
            if self.output and os.path.samestat(self.output, status):
                if self.output.st_size:  # it had content before the first result
                    raise OSError(errno.EINVAL, "not searched, because the results go there")
                return
            if path is not STANDARD_INPUT or not is_empty:
                self.count += 1
            if not is_empty:
                # The size of a pipe can be what waits in it, and files in /proc have the size 0.
                yield from read_lines(file, status.st_size if stat.S_ISREG(status.st_mode) else 0)
        except OSError as error:
            self._report(error, path)

    def _report(self, error: OSError, path: Path | None = None) -> None:
        complain(f"{self.hide(path or Path(error.filename))}: {error.strerror}")
        self.failed = True


def main(arguments: Sequence[str] | None = None) -> int:
    """Run a command and return its exit code, which is 2 if something went wrong."""
    notations = load_notations()
    options = parse_arguments(notations, arguments)
    if options.command == "notations":
        return show_notations(notations)
    command = find if options.command == "find" else absent
    try:
        return command(options.value, options.paths, notations, options.kind)
    except UsageError as error:
        complain(str(error))
        return 2


def find(string: str, paths: Sequence[str], notations: Notations, kind: str | None) -> int:
    """Print the lines that mention a value. Return 0 if there are any and 1 if not."""
    try:
        queries = read_query(string, notations.values(), kind)
    except ValueError as error:
        raise UsageError(f"{string} {error}") from None
    kinds = sorted({query.kind.name for query in queries})
    if len(kinds) > 1:
        complain(f"{string} can be {' or '.join(kinds)}, looking for all. --kind picks one")
    elif len(queries) > 1:
        complain(f"{string} can be {len(queries)} different {kinds[0]} values, looking for all")
    searcher = Searcher(queries, notations.values())
    files = Files(paths)
    found = False
    for path, lines in files.read():
        for number, line in enumerate(lines, start=1):
            if hits := searcher.search(line):
                found = True
                labels = ", ".join(dict.fromkeys(map(str, hits)))
                print(f"{files.show(path)}:{number}: [{labels}] {printable(line)}")
    return 2 if files.failed else int(not found)


def absent(string: str, paths: Sequence[str], notations: Notations, kind: str | None) -> int:
    """Print where a value from a list is mentioned. Return 1 if one is and 0 if none is.

    The output names the line of the list and never the value, because it often ends up in a
    public build log.
    """
    searcher = Searcher(read_list(Path(string), notations, kind), notations.values())
    files = Files(paths, lambda path: hide_values(path, searcher))
    found = False
    for path, lines in files.read():
        for hit in searcher.search(path.name):
            found = True
            print(f"{files.show(path)}: the name mentions {hit.query.source} as {hit}")
        for number, line in enumerate(lines, start=1):
            for hit in searcher.search(line):
                found = True
                print(f"{files.show(path)}:{number}: mentions {hit.query.source} as {hit}")
    return 2 if files.failed else int(found)


def read_list(path: Path, notations: Notations, kind: str | None) -> list[Query]:
    """Read a file with one value per line. Lines that start with # are comments."""
    try:
        with path.open("rb") as file:
            lines = [line.strip() for line in read_lines(file)]
    except OSError as error:
        raise UsageError(f"{path}: {error.strerror}") from None
    queries: list[Query] = []
    for number, string in enumerate(lines, start=1):
        if string and not string.startswith("#"):
            source = f"{path.name}:{number}"
            try:
                values = read_query(string, notations.values(), kind, source)
            except ValueError as error:
                raise UsageError(f"{source} {error}") from None
            if not Searcher(values, notations.values()).search(string):
                raise UsageError(f"{source} would not be found in the form it has in the list")
            queries += values
    if not queries:
        raise UsageError(f"{path} has no values")
    return queries


def hide_values(path: Path, searcher: Searcher) -> str:
    """Replace the names of folders and files that mention a value."""
    hidden = Path(*("***" if searcher.search(part) else part for part in path.parts))
    # A digest in base64 can have a slash and look like two names.
    return "***" if searcher.search(hidden.as_posix()) else str(hidden)


def show_notations(notations: Notations) -> int:
    """Print what every notation is for, with examples."""
    width = max(len(notation.kind.name) for notation in notations.values()) + 2
    for name, notation in sorted(notations.items(), key=lambda item: (item[1].kind.name, item[0])):
        description = sys.modules[f"akagrep.notations.{name}"].__doc__ or name
        print(f"{notation.kind.name:<{width}}{description.strip().splitlines()[0]}")
        for string in next(iter(notation.examples.values())):
            print(f"{'':<{width}}  {string}")
    return 0


def parse_arguments(notations: Notations, arguments: Sequence[str] | None) -> argparse.Namespace:
    """Describe the commands and read what the user typed."""
    parser = argparse.ArgumentParser(
        prog="akagrep",
        description="Search files for a value in many notations.",
    )
    parser.add_argument("--version", action="version", version=version("akagrep"))
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")
    find_parser = commands.add_parser("find", help="print the lines that mention a value")
    find_parser.add_argument("value", help="in any notation, after -- if it starts with a hyphen")
    absent_parser = commands.add_parser("absent", help="fail if a value from a list is mentioned")
    absent_parser.add_argument("value", metavar="list", help="a file with one value per line")
    commands.add_parser("notations", help="show the notations with examples")
    kinds = sorted({notation.kind.name for notation in notations.values()})
    for command in (find_parser, absent_parser):
        command.add_argument(
            "paths", nargs="*", help="files and folders, or - for standard input (the default)"
        )
        command.add_argument("--kind", choices=kinds, help="read values only as this kind")

    # argparse does not accept paths before and after an option, as in "a.log --kind ipv4 b.log".
    options, rest = parser.parse_known_args(arguments)
    unknown = [argument for argument in rest if argument.startswith("-") and argument != "-"]
    if unknown or (rest and options.command == "notations"):
        parser.error(f"unrecognized arguments: {' '.join(unknown or rest)}")
    if options.command != "notations":
        options.paths += rest
        if "" in options.paths:
            parser.error("a path is empty")
    return options


def output_file() -> os.stat_result | None:
    """Describe the file that gets the results, as in "akagrep find ... . > results.txt".

    PowerShell writes that file itself, so there it is searched like the others.
    """
    try:
        output = os.fstat(sys.stdout.fileno())
    except (AttributeError, OSError, ValueError):
        return None
    return output if stat.S_ISREG(output.st_mode) else None


def complain(message: str) -> None:
    """Print a message that is not a result."""
    print(f"akagrep: {printable(message)}", file=sys.stderr)


def run() -> None:
    """Start from the console script. An exit code of 0 or 1 always means a complete search."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="backslashreplace")
    code = 2
    try:
        try:
            code = main()
        except KeyboardInterrupt:
            code = 130
        if sys.stdout:
            sys.stdout.flush()
    except OSError as error:
        # Windows reports a closed pipe as an invalid argument. It only means that nobody reads
        # the output any more, as in "akagrep find ... | head".
        code = max(code, 2)
        if error.errno not in (errno.EPIPE, errno.EINVAL):
            complain(f"cannot write the results: {error.strerror}")
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    except Exception:
        code = 2
        traceback.print_exc()
    sys.exit(code)
