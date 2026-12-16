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

from coreforge.result import EXIT_ERROR, Result, Severity, exit_code, render_text

from . import __version__
from .compose import compose_command
from .config import PROJECT_FILE, ConfigError, as_dict, load, template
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

    sub = commands.add_parser("init", help=f"write a commented {PROJECT_FILE} with every setting")
    sub.add_argument("--root", default=".", help="project folder (default: the current directory)")
    sub.add_argument("--force", action="store_true", help=f"overwrite an existing {PROJECT_FILE}")
    _common(sub)

    sub = commands.add_parser("config", help="the settings in force and where each one comes from")
    sub.add_argument("--root", default=".", help="project folder (default: the current directory)")
    _common(sub)

    sub = commands.add_parser("release", help="is this commit ready to tag vX.Y.Z, and what are its notes?")
    sub.add_argument("version", help="the version to release, such as 0.1.0")
    sub.add_argument("--root", default=".", help="repository root (default: the current directory)")
    sub.add_argument("--notes", help="write the changelog section of the version to this file")
    _common(sub)
    return parser


def init_command(root: Path, *, force: bool = False) -> Result:
    result = Result(command="init", product=PRODUCT)
    path = root / PROJECT_FILE
    if path.exists() and not force:
        result.add("exists", f"{path} exists; use --force to overwrite it", file=str(path))
        return result
    path.write_text(template(), encoding="utf-8")
    result.artifacts.append(str(path))
    return result


def config_command(root: Path) -> Result:
    result = Result(command="config", product=PRODUCT)
    settings, sources = load(root)
    for section, table in as_dict(settings).items():
        for key, value in table.items():
            name = f"{section}.{key}"
            result.add("setting", f"{name} = {value!r} ({sources.get(name, 'default')})", Severity.INFO)
    result.data["settings"] = as_dict(settings)
    result.data["sources"] = sources
    if not settings.voice.reference:
        result.add("no-voice", "voice.reference is not set: narrate needs your reference recording", Severity.WARNING)
    elif not settings.voice.consent.strip():
        result.add("no-consent", "voice.consent is empty: MediaForge does not narrate without it", Severity.WARNING)
    return result


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "doctor":
            result = doctor()
        elif args.command == "compose":
            settings, _ = load(Path("."))
            result = compose_command(Path(args.book), args.kind, Path(args.narration), Path(args.out), settings.output)
        elif args.command == "init":
            result = init_command(Path(args.root), force=args.force)
        elif args.command == "config":
            result = config_command(Path(args.root))
        elif args.command == "status":
            result = status(Path(args.root), offline=args.offline)
        else:
            result = release(args.version, Path(args.root))
            if args.notes and result.ok:
                Path(args.notes).write_text(result.data["notes"], encoding="utf-8")
                result.artifacts.append(args.notes)
    except ConfigError as exc:
        print(f"{PRODUCT} {args.command}: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except OSError as exc:
        print(f"{PRODUCT} {args.command}: {exc}", file=sys.stderr)
        return EXIT_ERROR
    return _emit(result, args)
