"""Where a video comes from: a source repository and how it describes itself (MF-DEC-015).

A source repository holds video scripts at ``video/<folder>/script.md``. It describes itself in
``mediaforge.yaml`` at its root::

    title: "Platform Engineering Course"
    summary: "Ten short lessons on building an internal platform."
    site: "https://example.org/course/"        # shown by the closing scene; default from repository
    repository: "https://github.com/acme/course" # where publish uploads (owner/name or URL)
    language: en
    figures:
      folder: diagrams                           # Graphviz sources of figure scenes
      style: transparent                         # a DiagramForge house style
    cards:
      folder: cards                              # reference cards (SVG with parts) of card scenes
      file: "{name}.svg"                         # a card's file name in that folder

Without ``mediaforge.yaml``, a HandbookForge ``book.yaml`` is read (title, ``catalog.summary``,
``repository.url``), so the handbooks change nothing. Only Git repositories are sources today
(``sources.kind = "repository"``); another kind of source needs its own decision and must provide
what a repository provides: where its scripts live and how they are approved, a version
identifier, where the files are published and where ``media.lock.json`` is written.

Standard library only (plus DiagramForge for the figure style).
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

DESCRIPTOR = "mediaforge.yaml"
BOOK = "book.yaml"
KINDS = ("repository",)  # MF-DEC-015: the kinds of source MediaForge reads
FIGURES = "assets/diagrams/src"  # the handbooks' figure folder, the default
CARDS = "cards"  # where card scenes find their cards, the default
CARD_FILE = "{name}.svg"  # a card's file name, the default
# A HandbookForge book draws its cards when the book is built, not in its repository: its site
# (book-html.zip of each release) holds a copy with parts of each light landscape card. Unpacked
# into the book's _site/ folder, which Git ignores, the cards are where MediaForge reads them.
BOOK_CARDS = "_site/handbook-render/cards/web"
BOOK_CARD_FILE = "{name}-landscape-light.svg"


class SourceError(ValueError):
    """A folder that is not a source, or a descriptor MediaForge cannot use."""


@dataclass
class Source:
    root: Path
    title: str
    summary: str = ""
    site: str = ""
    repository: str = ""  # owner/name on GitHub, when known
    language: str = "en"
    figures_folder: str = FIGURES
    figures_style: str = ""  # a DiagramForge style; empty: the book's render manifest, else the default
    cards_folder: str = CARDS
    cards_file: str = CARD_FILE
    descriptor: str = DESCRIPTOR  # the file it was described by

    def figure(self, name: str) -> Path:
        """The Graphviz source of the figure ``name``."""
        return self.root / self.figures_folder / f"{name}.dot"

    def card(self, name: str) -> Path:
        """The reference card ``name`` (an SVG drawn with its parts)."""
        return self.root / self.cards_folder / self.cards_file.replace("{name}", name)

    def style(self) -> str:
        """The DiagramForge house style the figures are drawn in."""
        from diagramforge import graphviz

        if self.figures_style:
            if self.figures_style not in graphviz.STYLES:
                known = ", ".join(sorted(graphviz.STYLES))
                raise SourceError(f"{self.descriptor}: figures.style {self.figures_style!r}: use one of {known}")
            return self.figures_style
        return graphviz.Book(self.root).style_name()

    def style_files(self) -> list[Path]:
        """The files that decide the figures' style (for cache keys)."""
        manifest = self.root / "assets" / "diagrams" / "render-manifest.json"
        return [self.root / self.descriptor] + ([manifest] if not self.figures_style else [])

    def version(self) -> str:
        """The commit the source is at, or empty when Git cannot tell."""
        return commit(self.root)


def parse_yaml(text: str) -> dict[str, str]:
    """Plain ``key: value`` lines with one level of nesting, read as ``parent.key``."""
    values: dict[str, str] = {}
    section = ""
    for line in text.splitlines():
        match = re.match(r"^(\s*)([A-Za-z_][\w-]*):\s*(.*)$", line)
        if not match or line.lstrip().startswith("#"):
            continue
        indent, key, value = match.groups()
        value = re.sub(r"\s+#.*$", "", value).strip()
        if not indent:
            section = key
        value = value.strip('"').strip("'")
        if value:
            values[f"{section}.{key}" if indent else key] = value
    return values


def _github(repository: str) -> tuple[str, str]:
    """``owner/name`` and its GitHub Pages address from a GitHub URL or ``owner/name``."""
    found = re.match(r"^(?:https://github\.com/)?([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", repository)
    if not found:
        return "", ""
    owner, name = found.groups()
    return f"{owner}/{name}", f"https://{owner}.github.io/{name}/"


def is_source(path: Path) -> bool:
    return (path / DESCRIPTOR).is_file() or (path / BOOK).is_file()


def read(root: Path) -> Source:
    """The source at ``root``: from ``mediaforge.yaml``, else from a HandbookForge ``book.yaml``."""
    root = Path(root)
    if (root / DESCRIPTOR).is_file():
        values = parse_yaml((root / DESCRIPTOR).read_text(encoding="utf-8"))
        if not values.get("title"):
            raise SourceError(f"{root / DESCRIPTOR}: title is required")
        name, pages = _github(values.get("repository", ""))
        return Source(
            root=root,
            title=values["title"],
            summary=values.get("summary", ""),
            site=values.get("site", "") or pages or values.get("repository", ""),
            repository=name,
            language=values.get("language", "en"),
            figures_folder=values.get("figures.folder", FIGURES),
            figures_style=values.get("figures.style", ""),
            cards_folder=values.get("cards.folder", CARDS),
            cards_file=values.get("cards.file", CARD_FILE),
            descriptor=DESCRIPTOR,
        )
    if (root / BOOK).is_file():
        values = parse_yaml((root / BOOK).read_text(encoding="utf-8"))
        url = values.get("repository.url", "")
        name, pages = _github(url)
        return Source(
            root=root,
            title=values.get("title", ""),
            summary=values.get("catalog.summary", ""),
            site=pages or url,
            repository=name,
            language=values.get("language", "en"),
            cards_folder=BOOK_CARDS,
            cards_file=BOOK_CARD_FILE,
            descriptor=BOOK,
        )
    raise SourceError(f"{root} is not a source: it has neither {DESCRIPTOR} nor {BOOK}")


def commit(root: Path) -> str:
    try:
        done = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=30, check=False
        )
    except OSError, subprocess.SubprocessError:
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""
