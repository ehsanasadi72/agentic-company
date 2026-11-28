"""Quiesced workspace archives; restore only into an empty managed volume."""

import argparse
from pathlib import Path
import sys
import tarfile
import shutil
import tempfile


def require_directory(root: Path) -> None:
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Workspace root must be a real directory")


def require_empty(root: Path) -> None:
    require_directory(root)
    if any(root.iterdir()):
        raise ValueError("Restore requires an empty workspace volume")


def checked_members(archive: tarfile.TarFile, root: Path):
    members = archive.getmembers()
    if not members:
        raise ValueError("Empty or invalid workspace archive")
    for member in members:
        tarfile.data_filter(member, str(root))
    return members


def create_archive(root: Path, output) -> None:
    require_directory(root)
    def validate(member):
        tarfile.data_filter(member, str(root))
        return member
    with tarfile.open(fileobj=output, mode="w|gz") as archive:
        archive.add(str(root), arcname=".", filter=validate)


def validate_archive(path: Path, root: Path) -> None:
    require_directory(root)
    with tarfile.open(path, "r:gz") as archive:
        checked_members(archive, root)


def restore_archive(path: Path, root: Path) -> None:
    require_empty(root)
    with tarfile.open(path, "r:gz") as archive:
        members = checked_members(archive, root)
        archive.extractall(root, members=members, filter="data")


def restore_stream(source, root: Path) -> None:
    """Read a host-private archive over stdin without weakening its permissions.

    Spool on the destination volume, not the bounded container /tmp tmpfs.
    TemporaryFile is unlinked on Linux; the destination stays empty until every
    member passes validation. Failed extraction still requires a new destination.
    """
    require_empty(root)
    with tempfile.TemporaryFile(dir=root) as spool:
        shutil.copyfileobj(source, spool, length=1024 * 1024)
        spool.seek(0)
        with tarfile.open(fileobj=spool, mode="r:gz") as archive:
            members = checked_members(archive, root)
            archive.extractall(root, members=members, filter="data")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("backup", "validate", "restore", "restore-stdin", "empty"))
    parser.add_argument("--root", type=Path, default=Path("/var/lib/agentic_company"))
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "backup":
            create_archive(args.root, sys.stdout.buffer)
        elif args.action == "empty":
            require_empty(args.root)
        elif args.action == "restore-stdin":
            restore_stream(sys.stdin.buffer, args.root)
        else:
            if args.archive is None:
                parser.error("--archive is required")
            if args.action == "validate":
                validate_archive(args.archive, args.root)
            else:
                restore_archive(args.archive, args.root)
        return 0
    except (ValueError, OSError, tarfile.TarError):
        print("Workspace archive operation failed; target must be empty and archive paths/links must stay inside it.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
