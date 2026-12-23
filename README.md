# akagrep

akagrep searches files for a value instead of a string. Give it an IP address, a time, a UUID or a
digest, and it prints the lines that mention it in any form that it knows.

```console
$ akagrep find 10.1.2.3 examples/logs
examples/logs/access.log:1: [ipv4 dotted decimal] 10.1.2.3 - - [01/Jan/2026:00:00:05 +0000] "POST /invoices HTTP/1.1" 201 512
examples/logs/billing.jsonl:2: [ipv4 decimal number] {"event": "invoice.created", "client_ip": 167838211}
examples/logs/tcp.txt:3: [ipv4 little-endian hex] 1: 0200090A:01BB 0302010A:D431 01
```

`grep 10.1.2.3` finds only the first of these lines. The second file stores the address as a
number, and the third is an extract from `/proc/net/tcp`, where Linux prints the bytes in reverse.

## Install

akagrep needs Python 3.12 or later. It is not on PyPI yet, so install it from GitHub, which also
needs [Git](https://git-scm.com/downloads). With [uv](https://docs.astral.sh/uv/):

```sh
uv tool install git+https://github.com/jmedina28/akagrep
```

or with [pipx](https://pipx.pypa.io/):

```sh
pipx install git+https://github.com/jmedina28/akagrep
```

## Find a value

Type the value in any form, and search files, folders or the output of another program:

```sh
akagrep find 10.1.2.3 /var/log/myapp
akagrep find 2026-01-01T00:00:05Z app.log worker.log
kubectl logs deploy/api | akagrep find c232ab00-9414-11ec-b3c8-9f6bdeced846
```

A time is as precise as you write it. `2026-01-01T00:00:05Z` finds every millisecond of that
second, and `2026-01-01` finds the whole day. A time with milliseconds also finds the second that
it belongs to, because many logs do not write milliseconds.

Some strings have more than one meaning. `1767225605` is a time and also an IPv4 address, so
akagrep looks for both and says so, and `--kind time` picks one.

The exit code is 0 if a line matches, 1 if none does and 2 if something went wrong.

## Check that a value is gone

Run `absent` before you share a log. It looks for every value of a list in every form that akagrep
knows, in the files and in the names of files and folders. The list has one value per line, and
lines that start with `#` are comments.

```console
$ akagrep absent examples/customers.txt examples/redacted
examples/redacted/billing.jsonl:2: mentions customers.txt:2 as ipv4 decimal number
```

Here someone replaced the address in one file and missed the number in the other. The exit code is
1 if a value was found, 0 if none was and 2 if something could not be read, so it can stop a build.
The output points to the line of the list instead of showing the value. In a path, `***` replaces
the name of a file or folder that contains a value.

## Notations

`akagrep notations` lists what the installed version can read, with examples. The
[open issues](https://github.com/jmedina28/akagrep/labels/notation) have the ones that are missing.

## Limits

- An exit code of 0 from `absent` means that no known form was found. It does not prove that a log
  is clean.
- A match is a string that can stand for the value. `167838211` may also be an order number.
- A value that touches a letter or a digit is not found, as in `host10.1.2.3`. Neither is an IPv4
  address in a number with a fraction, such as `167838211.5`, or in a longer row of numbers, such
  as an SNMP object ID.
- Times without a UTC offset are read as UTC, and Unix times before March 1973 are not read.
- A value that is split over two lines is not found.
- Files in the usual compressed formats are reported and not searched. Other compressed data passes
  unnoticed, such as the history in a `.git` folder.
- PowerShell does not tell akagrep where `> results.txt` goes. Put that file into another folder, or
  akagrep searches its own results too.
- akagrep reads roughly 3 to 15 MB per second for one value. A list with several kinds of values or
  with hundreds of times takes much longer, so narrow down very large logs first.

## Contributing

A new notation is one source file and one test file.
[CONTRIBUTING.md](https://github.com/jmedina28/akagrep/blob/main/CONTRIBUTING.md) explains how to
write one.

## License

[MIT](https://github.com/jmedina28/akagrep/blob/main/LICENSE)
