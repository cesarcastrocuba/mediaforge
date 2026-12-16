"""``mediaforge``: the forge's command line.

Every command follows the forge contract of CoreForge (``docs/contract.md`` there): one
``coreforge.result.Result``, text by default or ``--json``, and exit codes 0 (ok), 1 (a check
found an error) and 2 (the command could not run).
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from coreforge.result import EXIT_ERROR, Result, exit_code, render_text

from . import __version__
from .compose import compose_command
from .doctor import doctor
from .release import release
from .status import status

PRODUCT = "mediaforge"


def _emit(result: Result, args: argparse.Namespace) -> int:
    sys.stdout.write(result.to_json() if args.json else render_text(result, verbose=args.verbose))
    return exit_code(result)


def _common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", action="store_true", help="print one coreforge.result/v1 document")
    parser.add_argument("--verbose", action="store_true", help="also print info lines")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=PRODUCT, description="Videos of the forges' books.")
    parser.add_argument("--version", action="version", version=f"{PRODUCT} {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    sub = commands.add_parser("doctor", help="can this machine build? which tool versions are installed?")
    _common(sub)

    sub = commands.add_parser("status", help="pinned and installed versions, newer releases, videos")
    sub.add_argument("--root", default=".", help="repository root (default: the current directory)")
    sub.add_argument("--offline", action="store_true", help="do not ask the remotes for newer releases")
    _common(sub)

    sub = commands.add_parser(
        "compose", help="write the HyperFrames project of a book video from its script and narration"
    )
    sub.add_argument("book", help="the book repository (book.yaml, video/<kind>/script.md)")
    sub.add_argument("--kind", default="trailer", help="the video under video/ (default: trailer)")
    sub.add_argument("--narration", required=True, help="the narration folder (timings.json, narration.wav)")
    sub.add_argument("--out", required=True, help="the project folder to write (index.html, fonts, audio)")
    _common(sub)

    sub = commands.add_parser("release", help="is this commit ready to tag vX.Y.Z, and what are its notes?")
    sub.add_argument("version", help="the version to release, such as 0.1.0")
    sub.add_argument("--root", default=".", help="repository root (default: the current directory)")
    sub.add_argument("--notes", help="write the changelog section of the version to this file")
    _common(sub)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "doctor":
            result = doctor()
        elif args.command == "compose":
            result = compose_command(Path(args.book), args.kind, Path(args.narration), Path(args.out))
        elif args.command == "status":
            result = status(Path(args.root), offline=args.offline)
        else:
            result = release(args.version, Path(args.root))
            if args.notes and result.ok:
                Path(args.notes).write_text(result.data["notes"], encoding="utf-8")
                result.artifacts.append(args.notes)
    except OSError as exc:
        print(f"{PRODUCT} {args.command}: {exc}", file=sys.stderr)
        return EXIT_ERROR
    return _emit(result, args)
