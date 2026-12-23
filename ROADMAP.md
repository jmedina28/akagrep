# Roadmap

This page shows the direction. The [issues](https://github.com/jmedina28/akagrep/issues) say what
is open, taken or done.

## Version 0.1

- The commands `find`, `absent` and `notations`
- The usual forms of IPv4 and IPv6 addresses, UUIDs, digests and times
- Unix times, and IPv4 addresses as numbers
- The first contributed notations

## Ideas for notations

- **IPv4:** reverse DNS names, cloud host names such as `ip-10-1-2-3`, octal and hex parts, and
  addresses inside IPv6
- **Times:** web server and syslog formats, Windows file times, TAI64N, LDAP and certificate times,
  and the time in a UUIDv7, a ULID or an ObjectId
- **UUIDs:** .NET byte order, Windows Installer codes, the forms of LDAP and Oracle, and ULID
- **Digests:** base64, nix32 and SSH key fingerprints
- **Networks and hardware:** MAC addresses, sockets, PCI addresses and device numbers
- **Systems:** Windows SIDs and error codes, certificate serial numbers, trace IDs, and container
  and git IDs

## Ideas for the tool

- Print the strings to look for, for use in ripgrep, Splunk or Kibana
- Read compressed logs
- An option to exclude files and folders
- Find values that are split over two lines
- Search faster for long lists of times

## Not planned

- Looking for unknown secrets. akagrep has to know the value.
- Very short values such as ports and exit codes, which match everywhere
