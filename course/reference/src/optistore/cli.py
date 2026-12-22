"""The ``optistore`` command."""

import argparse
import logging
import os
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from optistore.db.models import Location, ScanStatus
from optistore.db.reports import duplicate_files
from optistore.db.session import make_engine, make_session_factory
from optistore.services import create_scan, perform_scan
from optistore.stats import folder_stats
from optistore.units import human_size


def show_stats(args: argparse.Namespace) -> int:
    stats = folder_stats(args.folder)
    print(f"files: {stats.file_count}, total size: {human_size(stats.total_bytes)}")
    for extension, size in stats.bytes_by_extension.items():
        print(f"  {extension:<10} {human_size(size):>12}")
    return 0


def scan(args: argparse.Namespace) -> int:
    with open_session() as session:
        folder = args.folder.resolve()
        location = session.scalar(select(Location).where(Location.uri == str(folder)))
        if location is None:
            location = Location(name=folder.name, kind="local", uri=str(folder))
            session.add(location)
            session.commit()

        result = perform_scan(session, create_scan(session, location))
        print(
            f"scan {result.status}: {result.files_seen} files "
            f"({result.files_new} new, {result.files_changed} changed, "
            f"{result.files_missing} missing), {result.files_hashed} hashed"
        )
        if result.status == ScanStatus.FAILED:
            print(f"  reason: {result.error}")
            return 1

        groups = duplicate_files(session, location.id)
        wasted = sum(group.reclaimable_bytes for group in groups)
        print(f"groups of duplicates: {len(groups)}, reclaimable: {human_size(wasted)}")
        for group in groups[:10]:
            print(f"  {group.original.key}")
            for copy in group.copies:
                print(f"    = {copy.key}")
    return 0


def open_session() -> Session:
    url = os.environ.get("OPTISTORE_DATABASE_URL", "sqlite:///optistore.db")
    return make_session_factory(make_engine(url))()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="optistore", description=__doc__)
    parser.add_argument("--verbose", action="store_true", help="show the details")
    commands = parser.add_subparsers(required=True, metavar="command")
    for name, action, help_text in [
        ("stats", show_stats, "count the files of a folder"),
        ("scan", scan, "save a folder in the database and list its duplicates"),
    ]:
        command = commands.add_parser(name, help=help_text)
        command.add_argument("folder", type=Path)
        command.set_defaults(action=action)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING)
    if not args.folder.is_dir():
        print(f"error: not a folder: {args.folder}")
        return 2
    return args.action(args)
