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

from . import __version__, pipeline
from .compose import compose_command
from .config import PROJECT_FILE, ConfigError, as_dict, load, template
from .doctor import doctor
from .feed import feed_command
from .publish import links_command, publish
from .release import release
from .status import status
from .validate import validate
from .youtube import ALL, DAILY, youtube

PRODUCT = "mediaforge"


def _emit(result: Result, args: argparse.Namespace) -> int:
    sys.stdout.write(result.to_json() if args.json else render_text(result, verbose=args.verbose))
    return exit_code(result)


def _common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", action="store_true", help="print one coreforge.result/v1 document")
    parser.add_argument("--verbose", action="store_true", help="also print info lines")


def _books(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "books",
        nargs="+",
        help="source repositories (books or any repository with mediaforge.yaml): paths, or names under sources.repositories",
    )
    parser.add_argument("--video", default="overview", help="the script folder under video/ (default: overview)")
    parser.add_argument("--root", default=".", help=f"project folder with {PROJECT_FILE} (default: the current one)")


def _force(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--force", action="store_true", help="make it again even when its inputs did not change")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PRODUCT,
        description="Narrated videos of documentation repositories: handbooks, documents, courses, projects.",
    )
    parser.add_argument("--version", action="version", version=f"{PRODUCT} {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    sub = commands.add_parser("doctor", help="can this machine make videos? tools, voice profile, versions")
    sub.add_argument("--root", default=".", help=f"project folder with {PROJECT_FILE} (default: the current one)")
    _common(sub)

    sub = commands.add_parser("status", help="pinned and installed versions, newer releases, videos")
    sub.add_argument("--root", default=".", help="repository root (default: the current directory)")
    sub.add_argument("--offline", action="store_true", help="do not ask the remotes for newer releases")
    _common(sub)

    sub = commands.add_parser("compose", help="write the HyperFrames project of a video from its script and narration")
    sub.add_argument("book", help="the source repository (mediaforge.yaml or book.yaml, video/<folder>/script.md)")
    sub.add_argument("--video", default="overview", help="the script folder under video/ (default: overview)")
    sub.add_argument("--narration", required=True, help="the narration folder (timings.json, narration.wav)")
    sub.add_argument("--out", required=True, help="the project folder to write (index.html, fonts, audio)")
    _common(sub)

    sub = commands.add_parser("narrate", help="narrate scripts with the voice profile, check and retake them")
    _books(sub)
    sub.add_argument("--scenes", default="", help="comma-separated scene numbers to narrate again (default: all)")
    sub.add_argument("--seed", type=int, help="the first take's seed (default: voice.seed)")
    sub.add_argument("--allow-draft", action="store_true", help="narrate a script that is not approved yet")
    sub.add_argument("--no-mp3", action="store_true", help="skip the podcast MP3")
    _force(sub)
    _common(sub)

    sub = commands.add_parser("podcast", help="export narrations as podcast MP3s")
    _books(sub)
    _common(sub)

    sub = commands.add_parser("render", help="render narrated videos to MP4 with poster and captions")
    _books(sub)
    _force(sub)
    _common(sub)

    sub = commands.add_parser("build", help="narrate (with the MP3) and render in one go")
    _books(sub)
    sub.add_argument("--no-narrate", action="store_true", help="render the narration already there")
    _force(sub)
    _common(sub)

    sub = commands.add_parser("validate", help="is each rendered video fit to publish? (files, sums, WER, loudness)")
    _books(sub)
    _common(sub)

    sub = commands.add_parser(
        "publish", help="validated videos to the source repository's release, media.lock.json and the podcast feed"
    )
    _books(sub)
    sub.add_argument("--yes", action="store_true", help="upload for real (public); without it, say what would happen")
    _common(sub)

    sub = commands.add_parser(
        "youtube", help="published videos to your YouTube channel, private by default, with captions and thumbnail"
    )
    _books(sub)
    sub.add_argument("--yes", action="store_true", help="upload for real; without it, say what would happen")
    sub.add_argument("--privacy", choices=("private", "unlisted", "public"), help="default: publish.youtube_privacy")
    sub.add_argument(
        "--playlist", default="", help="a playlist id to add the videos to (default: publish.youtube_playlist)"
    )
    sub.add_argument(
        "--limit",
        type=int,
        default=None,
        help="upload at most this many (default with --video all: 19, what a day's quota allows)",
    )
    _common(sub)

    sub = commands.add_parser("links", help="the podcast and playlist links shown beside the overview")
    sub.add_argument("books", nargs="+", help="source repositories: paths, or names under sources.repositories")
    sub.add_argument("--root", default=".", help=f"project folder with {PROJECT_FILE} (default: the current one)")
    for name, what in (
        ("spotify", "the show on Spotify"),
        ("apple", "the show on Apple Podcasts"),
        ("youtube", "the YouTube playlist, once its videos are public"),
        ("feed", "the RSS feed"),
    ):
        sub.add_argument(f"--{name}", default=None, help=f"{what} (an empty value removes it)")
    _common(sub)

    sub = commands.add_parser("feed", help="is the podcast feed ready for Spotify and Apple Podcasts? and its address")
    sub.add_argument("books", nargs="+", help="source repositories: paths, or names under sources.repositories")
    sub.add_argument("--root", default=".", help=f"project folder with {PROJECT_FILE} (default: the current one)")
    sub.add_argument(
        "--online", action="store_true", help="also fetch the feed, its cover and audio at their addresses"
    )
    sub.add_argument(
        "--write", action="store_true", help="first write the feed again from media.lock.json, uploading nothing"
    )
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
            root = Path(args.root)
            result = doctor(settings=load(root)[0], root=root, tools=pipeline.tools_folder())
        elif args.command == "compose":
            settings, _ = load(Path("."))
            result = compose_command(Path(args.book), args.video, Path(args.narration), Path(args.out), settings)
        elif args.command in ("narrate", "podcast", "render", "build", "validate", "publish", "youtube"):
            root = Path(args.root)
            overrides = {"voice": {"seed": args.seed}} if getattr(args, "seed", None) is not None else None
            settings, _ = load(root, overrides=overrides)
            if args.command == "narrate":
                result = pipeline.narrate(
                    args.books, settings, root=root, video_dir=args.video, scenes=args.scenes,
                    allow_draft=args.allow_draft, mp3=not args.no_mp3, force=args.force,
                )  # fmt: skip
            elif args.command == "build":
                result = pipeline.build(
                    args.books,
                    settings,
                    root=root,
                    video_dir=args.video,
                    narration=not args.no_narrate,
                    force=args.force,
                )
            elif args.command == "publish":
                result = publish(args.books, settings, root=root, video_dir=args.video, yes=args.yes)
            elif args.command == "youtube":
                result = youtube(
                    args.books, settings, root=root, video_dir=args.video, yes=args.yes,
                    privacy=args.privacy or "", playlist=args.playlist,
                    limit=args.limit if args.limit is not None else (DAILY if args.video == ALL else 0),
                )  # fmt: skip
            elif args.command == "validate":
                result = validate(args.books, settings, root=root, video_dir=args.video)
            elif args.command == "podcast":
                result = pipeline.podcast(args.books, settings, root=root, video_dir=args.video)
            else:
                result = pipeline.render(args.books, settings, root=root, video_dir=args.video, force=args.force)
        elif args.command == "links":
            root = Path(args.root)
            changes = {
                k: getattr(args, k) for k in ("spotify", "apple", "youtube", "feed") if getattr(args, k) is not None
            }
            result = links_command(args.books, load(root)[0], changes, root=root)
        elif args.command == "feed":
            root = Path(args.root)
            result = feed_command(args.books, load(root)[0], root=root, online=args.online, write=args.write)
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
