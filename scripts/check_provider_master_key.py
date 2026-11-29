#!/usr/bin/env python3
"""Read-only preflight for the optional model registry key mount.

This never prints key contents or modifies files. Docker user namespace mappings
may require a different host UID from the container UID.
"""
import argparse
import base64
import binascii
import os
import stat
import sys


def check(path: str, expected_uid: int) -> None:
    absolute = os.path.abspath(path)
    if os.path.realpath(absolute) != absolute:
        raise ValueError("Key path must not contain symlinks")
    try:
        fd = os.open(absolute, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("Key must be a regular file with one link")
            if info.st_uid != expected_uid or stat.S_IMODE(info.st_mode) not in (0o400, 0o600):
                raise ValueError("Key must have the expected owner and mode 0400 or 0600")
            encoded = stream.read(257).rstrip(b'\r\n')
    except OSError:
        raise ValueError("Cannot open the key file") from None
    try:
        decoded = base64.b64decode(encoded, altchars=b'-_', validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("Key is not a valid Fernet key") from None
    if len(decoded) != 32 or base64.urlsafe_b64encode(decoded) != encoded:
        raise ValueError("Key is not a valid Fernet key")


def main() -> int:
    parser = argparse.ArgumentParser(description='Check a private model registry master key without printing it.')
    parser.add_argument('path', help='Path to the existing master key')
    parser.add_argument('--expected-uid', type=int, default=10001, help='Host UID mapped to API UID 10001')
    args = parser.parse_args()
    try:
        check(args.path, args.expected_uid)
    except ValueError as exc:
        print(f'Provider key preflight failed: {exc}', file=sys.stderr)
        return 1
    print('Provider key preflight passed. The key was not printed or modified.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
