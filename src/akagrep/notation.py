"""What a notation is. Every file in `akagrep/notations` defines one."""

from collections.abc import Callable, Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Kind[V: Hashable]:
    """A type of value that can be written in more than one way, such as an IPv4 address.

    The name is what users type after --kind. `same(wanted, found)` tells whether a value that
    was found counts as the one that was asked for. Leave it out if the two have to be equal.
    """

    name: str
    same: Callable[[V, V], bool] | None = None

    def matches(self, wanted: V, found: V) -> bool:
        """Compare a value that was asked for with one that was found."""
        return self.same(wanted, found) if self.same else wanted == found


@dataclass(frozen=True)
class Notation[V: Hashable]:
    """One way to write the values of a kind, or a few ways that belong together.

    parse          Yields every value that a string can stand for, with a label for users:
                   `yield IPv4Address(number), "decimal number"`. For any other string it yields
                   nothing or raises ValueError, which ends the reading. It gets the string in
                   lowercase. Users can type the string too, so `parse` has to reject the usual
                   forms of other kinds.
    examples       Maps a value, as a user would type it, to strings that stand for it.
                   `akagrep notations` shows the strings of the first value.
    render         Yields the strings to look for, if you can list them all.
    pattern        A regular expression for the strings to look at, if there are too many to list
                   or if it matters what stands next to them. It looks for lowercase letters.
    case_matters   Set it to True if uppercase letters change the value, as in base64. Then
                   `parse` gets the string as it is written. `pattern` stays in lowercase.
    reads_queries  Set it to False if nobody who types such a string asks for this value. A UUIDv7
                   contains a time, but a search for that UUID is not a search for the time. The
                   kind then needs another notation that reads its values.

    A notation has either `render` or `pattern`. Both only say where to look. Everything they
    find goes through `parse`, which decides.

    A match that touches a letter or a digit is skipped, except after 0x. So is a whole number
    that goes on after a dot, such as 167838211.5, and 10.1.2.3 in 10.1.2.3.4.5. Any other
    character can stand next to a match.
    """

    kind: Kind[V]
    parse: Callable[[str], Iterable[tuple[V, str]]]
    examples: Mapping[str, Sequence[str]]
    render: Callable[[V], Iterable[str]] | None = None
    pattern: str = ""
    case_matters: bool = False
    reads_queries: bool = True

    def __post_init__(self) -> None:
        if (self.render is None) != bool(self.pattern):
            raise TypeError("a notation needs either render or pattern")

    def read(self, string: str) -> list[tuple[V, str]]:
        """Return what `parse` makes of a string, or nothing if it rejects the string."""
        readings: list[tuple[V, str]] = []
        try:
            for reading in self.parse(string if self.case_matters else string.lower()):
                readings.append(reading)  # noqa: PERF402, keeps what came before an error
        except (ValueError, LookupError, OverflowError):
            pass
        return readings
