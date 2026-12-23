# Contributing

Most contributions add a notation, which is a way to write a value. A notation is one file in
`src/akagrep/notations` and one test file in `tests/notations`. akagrep finds them automatically,
so no other file has to change.

## From the issue to the pull request

1. Choose an [open issue without an owner][issues] and comment on it. Start when it is assigned to
   you, so that nobody does the same work twice. If your notation has no issue yet, open one with
   the form *New notation*.
2. Install [Git](https://git-scm.com/downloads) and
   [uv](https://docs.astral.sh/uv/getting-started/installation/), and open a new terminal. uv also
   takes care of Python. If you are new to Git, [Set up Git][setup] explains how to enter your name
   and sign in.
3. Fork the repository on GitHub, clone your fork and create a branch:

   ```sh
   git clone https://github.com/YOUR-NAME/akagrep
   cd akagrep
   git switch -c mac-address
   ```

4. Run all checks once before you change anything. The first run also installs the tools.

   ```sh
   uv run poe check
   ```

5. Write the notation and its tests, as described below. These commands help along the way:

   ```sh
   uv run pytest tests/notations/test_mac_address.py
   uv run akagrep find 00:1a:2b:3c:4d:5e scratch/my.log
   uv run poe fix
   ```

   The second one runs your version. Create the folder `scratch`, which Git and the checks ignore,
   and save some lines there that have to match and some that must not. The third one formats the
   code and removes unused imports.

6. Run `uv run poe check` again, commit your two files and push them:

   ```sh
   git add src/akagrep/notations/mac_address.py tests/notations/test_mac_address.py
   git commit -m "feat: read MAC addresses"
   git push -u origin mac-address
   ```

   Open the pull request with the link that `git push` prints. CI repeats the tests on Linux,
   Windows and macOS, with the oldest and the newest Python. If only the newest one fails, try
   `uv run --isolated --python 3.15 poe test`.

## How a notation works

Start with a copy of the file that is closest to yours:

- [`ipv4_numbers.py`](src/akagrep/notations/ipv4_numbers.py) lists every string that stands for a
  value.
- [`time_epoch.py`](src/akagrep/notations/time_epoch.py) has a regular expression, because there
  are too many strings to list.
- [`ipv4_dotted.py`](src/akagrep/notations/ipv4_dotted.py) has one because it matters what stands
  next to the string. `10.1.2.3` is not an address in `10.1.2.3.in-addr.arpa`.
- [`uuid_text.py`](src/akagrep/notations/uuid_text.py) reads hex digits with and without separators.

Change the docstring at the top, because `akagrep notations` shows its first line to users. These
are the parts of `NOTATION`:

| Part | What it does |
|---|---|
| `kind` | The type of value. [`kinds.py`](src/akagrep/kinds.py) has the shared ones. |
| `parse(string)` | Yields every value that the string can stand for, each with a label for users. It yields nothing or raises `ValueError` if the string is something else. |
| `render(value)` | Yields the strings to look for, in uppercase or lowercase. |
| `pattern` | A regular expression that finds them, instead of `render`. It has to be in lowercase. |
| `examples` | A value as a user would type it, and strings in your notation that stand for it. |

`render` and `pattern` only say where to look. Every string they find goes through `parse`, and it
counts if `parse` gives the value that was asked for. `parse` also reads what users type, so it has
to reject the usual forms of other kinds.

akagrep converts lines and queries to lowercase first, and it undoes escapes such as `%2F`, terminal
colors and UTF-16. It skips a match that touches another letter or digit, except after `0x`. It also
skips a whole number that goes on after a dot, such as `167838211.5`. Any other character can stand
next to a match, including `:` and `-`. If that makes a difference, your pattern has to say so. This
one finds six bytes, but not a part of eight bytes:

```python
r"(?<!\b[0-9a-f]{2}:)[0-9a-f]{2}(?::[0-9a-f]{2}){5}(?!:[0-9a-f]{2}\b)"
```

The `\b` is there because `mac:` and `:eduroam` also have hex digits next to the colon.

If the kind of your value is not in `kinds.py` or in another notation, define it in your file:

```python
from akagrep.notation import Kind, Notation

SID = Kind[str]("sid")
```

[`notation.py`](src/akagrep/notation.py) describes everything in detail. It also has two options
that few notations need: `case_matters` for forms like base64, and `reads_queries` for strings that
contain the value although nobody would type them to search for it. A UUIDv7 contains a time, for
example.

## Tests

Name the file like your module with `test_` in front, and look at
[`test_ipv4_numbers.py`](tests/notations/test_ipv4_numbers.py) for the usual form. The `labels`
fixture looks for a value in a line with the `NOTATION` that your test file imports, and returns
the labels of the matches.

- Take the expected values from a specification, the documentation or another program, and name
  the source at the top of the file. Values from the output of your own code prove nothing.
- Cover the normal cases and at least three unusual ones. One of them has to be a string that
  looks right but is not, because false matches are the most common mistake.

`tests/test_all_notations.py` runs more checks on every notation, including yours.

## Ground rules

- One notation per pull request, usually 50 to 150 lines with its tests.
- Name the file after the kind and the form, like `uuid_text.py` or `time_iso.py`. If the kind has
  a single notation, its name is enough, like `mac_address.py`.
- Give repeats in a pattern a limit, as in `\d{1,20}`. Without one, a long line can take minutes.
- Do not add dependencies.
- Please open an issue before you change anything outside the two `notations` folders.

[issues]: https://github.com/jmedina28/akagrep/issues?q=is%3Aissue+is%3Aopen+label%3Anotation+no%3Aassignee
[setup]: https://docs.github.com/en/get-started/git-basics/set-up-git
