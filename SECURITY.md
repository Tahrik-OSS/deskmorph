# Security policy

DeskMorph changes desktop settings, installs GNOME Shell extensions and downloads themes,
so we take security reports seriously.

## Supported versions

Security fixes are made for the latest release only.

## Reporting a vulnerability

Please **do not open a public issue** for security problems.

Report them privately through GitHub:
[Report a vulnerability](https://github.com/Tahrik-OSS/deskmorph/security/advisories/new).

Include the DeskMorph version, your distribution and GNOME version, the steps to reproduce
the problem and its impact. Tahrik Studio will confirm the report within 7 days and keep you
informed until a fix is released. We are happy to credit you in the release notes.

## Scope

Examples of issues we want to hear about:

- A download that is not verified against its pinned SHA-256 checksum.
- An upstream install script that can write outside its private staging folder.
- Settings or files changed outside the folders and keys DeskMorph manages.
- Privilege escalation through the PackageKit or `pkexec` install of the start menu library.
