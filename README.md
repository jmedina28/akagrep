# akagrep

**Find an IP address, a date or an ID in your files, however it is written.**

You mask a customer's address in a log before you share it. `grep` finds nothing, so it looks
clean, but one file still has the address as a plain number:

![grep finds nothing in the folder. akagrep finds 167838211, which is 10.1.2.3 as a number.](docs/demo.svg)

akagrep searches for the value and not for the string, so it finds the other forms too:

| You search for | akagrep also finds | Written by |
| --- | --- | --- |
| `10.1.2.3` | `167838211` | `INET_ATON` in MySQL |
| `10.1.2.3` | `0302010A` | `/proc/net/tcp` on Linux |
| `2001:db8::1` | `2001:0db8:0000:0000:0000:0000:0000:0001` | tools that do not shorten IPv6 |
| `2026-01-01T00:00:05Z` | `1767225605` | programs that log Unix time |
| `2026-01-01T00:00:05Z` | `2025-12-31T19:00:05-05:00` | a server in another time zone |
| `c232ab00-9414-11ec-b3c8-9f6bdeced846` | `c232ab00941411ecb3c89f6bdeced846` | systems that drop the hyphens |

It reads IP addresses, times, UUIDs and MD5, SHA-1 and SHA-2 digests. It does not read names, email
addresses or card numbers.

## Try it

With [uv](https://docs.astral.sh/uv/) and [Git](https://git-scm.com/downloads), this runs akagrep
without installing it:

```sh
echo '{"client_ip": 167838211}' | uvx --from git+https://github.com/jmedina28/akagrep akagrep find 10.1.2.3
```

To keep it, install it with uv or with [pipx](https://pipx.pypa.io/). It needs Python 3.12 or
later and is not on PyPI yet.

```sh
uv tool install git+https://github.com/jmedina28/akagrep
pipx install git+https://github.com/jmedina28/akagrep
```

## Check a log before you share it

Make a list of the values that must not get out, one per line. `absent` looks for all of them in
every form that akagrep knows, in the files and in the names of files and folders:

```console
$ akagrep absent examples/customers.txt examples/redacted
examples/redacted/billing.jsonl:2: mentions customers.txt:2 as ipv4 decimal number
```

The output points to the line of the list instead of showing the value. In a path, `***` replaces
the name of a file or folder that contains a value. Lines of the list that start with `#` are
comments.

The exit code is 1 if a value was found, 0 if none was and 2 if something could not be read, so
`absent` can stop a build.

## Find a value

Type the value in any form, and search files, folders or the output of another program:

```sh
akagrep find 10.1.2.3 /var/log/myapp
akagrep find 2026-01-01T00:00:05Z app.log worker.log
kubectl logs deploy/api | akagrep find c232ab00-9414-11ec-b3c8-9f6bdeced846
```

Each line says which form it matched:

```console
$ akagrep find 10.1.2.3 examples/logs
examples/logs/access.log:1: [ipv4 dotted decimal] 10.1.2.3 - - [01/Jan/2026:00:00:05 +0000] "POST /invoices HTTP/1.1" 201 512
examples/logs/billing.jsonl:2: [ipv4 decimal number] {"event": "invoice.created", "client_ip": 167838211}
examples/logs/tcp.txt:3: [ipv4 little-endian hex] 1: 0200090A:01BB 0302010A:D431 01
```

A time is as precise as you write it. `2026-01-01T00:00:05Z` finds every millisecond of that
second, and `2026-01-01` finds the whole day. A time with milliseconds also finds the second that
it belongs to, because many logs do not write milliseconds.

Some strings have more than one meaning. `1767225605` is a time and also an IPv4 address, so
akagrep looks for both and says so, and `--kind time` picks one.

The exit code is 0 if a line matches, 1 if none does and 2 if something went wrong.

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

## Is a form missing?

`akagrep notations` lists every form that the installed version reads, with examples. If your logs
have one that it misses, [open an issue](https://github.com/jmedina28/akagrep/issues/new/choose)
with an invented line that shows it. Some forms are [already planned](https://github.com/jmedina28/akagrep/labels/notation).

Adding a form takes one source file and one test file.
[CONTRIBUTING.md](https://github.com/jmedina28/akagrep/blob/main/CONTRIBUTING.md) explains how.

## License

[MIT](https://github.com/jmedina28/akagrep/blob/main/LICENSE)
