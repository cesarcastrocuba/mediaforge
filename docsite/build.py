"""The MediaForge documentation site on the common template of the forge sites.

The pages come from three places:

* hand-written pages under ``docs/`` (Get started, Pipelines, Guides, Examples, the reference
  formats, the Project guides, the glossary);
* ``docs/getting-started.md``, cut by its ``##`` headings into Install, Quickstart, the guide to
  using your own repository and Troubleshooting;
* the package itself, at build time: the settings from ``mediaforge.config``, the commands from the
  CLI's argument parser, the Python API from the docstrings; Project comes from
  ``coreforge.projectsite``.

``python -m docsite fetch-project`` gathers the Project facts, ``build`` writes the Quarto project
into ``_docsite``, ``check`` checks its links, ``quarto render _docsite`` renders it and the
post-render step (``chrome.py``) adds the chrome.
"""

from __future__ import annotations

import ast
import posixpath
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from html import escape
from pathlib import Path
from typing import Any

from coreforge import projectsite as ps
from coreforge import quartosite as qs
from coreforge import sitebuild as sb
from coreforge.site import Link as LlmsLink
from coreforge.site import llms_txt, robots_txt
from coreforge.sitebuild import demote, header, page_description, slug

REPO = Path(__file__).resolve().parents[1]
DOCS = REPO / "docs"
OUT = REPO / "_docsite"
SITE_URL = "https://cesarcastrocuba.github.io/mediaforge/"
OWNER_REPO = "cesarcastrocuba/mediaforge"
REPOSITORY = f"https://github.com/{OWNER_REPO}"
RAW = f"https://raw.githubusercontent.com/{OWNER_REPO}/main/"
THEME = "_theme"
LAYER = "mediaforge.css"
SOCIAL = "og-image.png"
DESCRIPTION = (
    "MediaForge turns the content of a Git repository into short narrated videos and podcast "
    "episodes, built reproducibly from that repository with the author's own cloned voice."
)
GUIDE = "docs/getting-started.md"
CLI = "docs/cli.md"
OVERVIEW = "get-started/index.md"

PROJECT = ps.Project(
    repo="mediaforge",
    title="MediaForge",
    root=REPO,
    package="mediaforge",
    stack_page="../get-started/what-is-mediaforge.md#tech-stack",
)

ROOT_PAGES = {"README.md": OVERVIEW, "CONTRIBUTING.md": "contributing.md"}
GENERATED = {
    "docs/decisions.md": "project/decisions.qmd",
    "STATUS.md": "project/status.qmd",
    "CHANGELOG.md": "project/changelog.qmd",
    "SECURITY.md": "project/security.qmd",
    GUIDE: "get-started/install.qmd",
    CLI: "reference/commands.qmd",
}
MOVED = {
    "sources.md": "get-started/sources.md",
    "script-format.md": "reference/script-format.md",
    "media-lock.md": "reference/media-lock.md",
}

Page = tuple[str, str, str]


# --------------------------------------------------------------------------- the guide, cut


def headings(source: str) -> list[tuple[str, str]]:
    """The ``##`` headings of ``source`` with their text up to the next one; the text before the
    first is ``("", intro)``."""
    text = (REPO / source).read_text(encoding="utf-8")
    found: list[tuple[str, list[str]]] = [("", [])]
    fence = ""
    for line in text.splitlines(keepends=True)[1:]:
        match = re.match(r"\s*(`{3,}|~{3,})", line)
        if match:
            fence = "" if fence and line.strip() == fence else (fence or match.group(1))
        heading = None if fence else re.match(r"## (.+)", line)
        if heading:
            found.append((heading.group(1).strip(), []))
            continue
        found[-1][1].append(line)
    return [(title, "".join(body)) for title, body in found]


def section(source: str, heading: str) -> str:
    for title, body in headings(source):
        if title == heading:
            return body
    raise KeyError(f"{source}: no heading {heading!r}")


@dataclass(frozen=True)
class Cut:
    """A page cut from the getting-started guide: its site path, title and the headings it holds;
    ``intro`` adds the text before the guide's first heading."""

    path: str
    title: str
    parts: tuple[str, ...]
    intro: bool = False


CUTS = (
    Cut(
        "get-started/install.qmd",
        "Install",
        ("1. Install the tools", "2. Get MediaForge and a source repository"),
        intro=True,
    ),
    Cut(
        "get-started/quickstart.qmd",
        "Quickstart",
        ("3. Configure", "4. Check the machine", "5. Build and validate a video", "6. Publish (when you decide to)"),
    ),
    Cut("guides/use-your-own-repository.qmd", "Use your own repository", ("Use your own repository",)),
    Cut("get-started/troubleshooting.qmd", "Troubleshooting", ("When something fails",)),
)
PLACES = {slug(heading): cut.path for cut in CUTS for heading in cut.parts}


def target(path: str, anchor: str) -> tuple[str | None, str] | None:
    """A link to the getting-started guide goes to the page cut from that heading."""
    if path == GUIDE:
        return (PLACES.get(anchor, "get-started/install.qmd"), "")
    return None


def special(relative: str) -> str | None:
    return MOVED.get(relative)


# --------------------------------------------------------------------------- page lists

GET_STARTED: list[tuple[str, list[Page]]] = [
    ("", [(OVERVIEW, "Overview", "signpost")]),
    (
        "First steps",
        [
            ("get-started/what-is-mediaforge.md", "What is MediaForge", "info-circle"),
            ("get-started/install.qmd", "Install", "download"),
            ("get-started/quickstart.qmd", "Quickstart", "lightning"),
        ],
    ),
    (
        "How it works",
        [
            ("get-started/the-pipeline.md", "The pipeline", "diagram-3"),
            ("get-started/sources.md", "Sources", "git"),
            ("get-started/configuration.qmd", "Configuration", "sliders"),
        ],
    ),
    (
        "Help",
        [
            ("get-started/faq.md", "FAQ", "question-circle"),
            ("get-started/troubleshooting.qmd", "Troubleshooting", "wrench"),
        ],
    ),
]
PIPELINES: list[Page] = [
    ("pipelines/index.md", "Overview", "grid-3x3-gap"),
    ("pipelines/overview-videos.md", "Overview videos", "film"),
    ("pipelines/chapter-videos.md", "Chapter videos", "collection-play"),
    ("pipelines/podcast.md", "Podcast", "mic"),
]
GUIDES: list[Page] = [
    ("guides/use-your-own-repository.qmd", "Use your own repository", "folder-plus"),
    ("guides/write-a-script.md", "Write a script", "pencil-square"),
    ("guides/publish.md", "Publish", "cloud-upload"),
]
EXAMPLES: list[Page] = [
    ("examples/index.md", "Overview", "info-circle"),
    ("examples/scripts.md", "Scripts", "file-earmark-text"),
]
REFERENCE: list[Page] = [
    ("reference/commands.qmd", "Commands", "terminal"),
    ("reference/script-format.md", "Script format", "file-earmark-code"),
    ("reference/media-lock.md", "media.lock.json", "filetype-json"),
    ("reference/python-api.qmd", "Python API", "code-slash"),
    (ps.DEPENDENCIES, "Dependencies and versions", "diagram-3"),
    ("glossary.md", "Glossary", "alphabet"),
]
GENERATED_PAGES = frozenset(
    {
        *(c.path for c in CUTS),
        "get-started/configuration.qmd",
        "reference/commands.qmd",
        "reference/python-api.qmd",
        ps.DEPENDENCIES,
        *(
            f"project/{name}.qmd"
            for name in ("status", "roadmap", "releases", "changelog", "decisions", "security", "licences")
        ),
    }
)

SITE = sb.Docs(
    root=REPO,
    repository=REPOSITORY,
    root_pages=ROOT_PAGES,
    generated=GENERATED,
    generated_pages=GENERATED_PAGES,
    special=special,
)


def rewrite(text: str, source: str, here: str) -> str:
    return SITE.rewrite(text, source, here, target)


# --------------------------------------------------------------------------- page parts


def docs_page(title: str, body: str, source: str, *, raw: str) -> str:
    """A docs page: the header, the metadata line, the body, the tools."""
    from designforge.quartosite import last_changed, page_meta, page_tools

    meta = page_meta(RAW + source, raw, last_changed(REPO, source))
    tools = page_tools(REPOSITORY, source, title)
    return (
        header(title, page_description(body))
        + sb.html_block(meta)
        + "\n"
        + body.strip()
        + "\n\n"
        + sb.html_block(tools)
    )


def generated_page(title: str, description: str, body: str, source: str = "") -> str:
    """A page drawn from the package: the header, a line that says where it comes from, the body."""
    where = (
        f'<p class="site-generated-note">Read from <a href="{REPOSITORY}/blob/main/{source}">'
        f"<code>{escape(source)}</code></a> when the site is built.</p>"
        if source
        else ""
    )
    return header(title, description) + (sb.html_block(where) + "\n" if where else "") + body.strip() + "\n"


def cut_page(cut: Cut) -> str:
    chunks = []
    if cut.intro:
        chunks.append(headings(GUIDE)[0][1])
    for heading in cut.parts:
        body = section(GUIDE, heading)
        if len(cut.parts) == 1:
            chunks.append(demote(body))
        else:
            chunks.append(f"## {re.sub(r'^\d+\. ', '', heading)} {{#{slug(heading)}}}\n{body}")
    raw = "".join(chunks)
    body = rewrite(raw, GUIDE, cut.path)

    def local(match: re.Match[str]) -> str:
        # A link to another heading of the guide goes to the page that now holds it.
        anchor = match.group(2)
        page = PLACES.get(anchor)
        if page is None or page == cut.path:
            return match.group(0)
        return f"[{match.group(1)}]({posixpath.relpath(page, posixpath.dirname(cut.path))})"

    body = re.sub(r"\[([^\]]+)\]\(#([^)]+)\)", local, body)
    return docs_page(cut.title, body, GUIDE, raw=raw)


# --------------------------------------------------------------------------- generated pages

_FIELD = re.compile(r"^    (\w+): (\w+) = (.+?)(?:\s+#\s*(.*))?$")


def settings_rows() -> dict[str, list[tuple[str, str, str, str]]]:
    """Every setting of ``mediaforge.config``: section -> ``(key, type, default, comment)``, read
    from the source so the comments come too."""
    from mediaforge import config

    text = (REPO / "src" / "mediaforge" / "config.py").read_text(encoding="utf-8")
    classes: dict[str, list[tuple[str, str, str, str]]] = {}
    current = ""
    for line in text.splitlines():
        start = re.match(r"^class (\w+):", line)
        if start:
            current = start.group(1)
            classes[current] = []
            continue
        if not line.startswith("    "):
            if line and not line.startswith(("@", "#")):
                current = ""
            continue
        match = _FIELD.match(line)
        if current and match:
            classes[current].append(match.groups(default=""))  # type: ignore[arg-type]
    return {name: classes.get(kind.__name__, []) for name, kind in config.SECTIONS.items()}


def configuration_page() -> str:
    from mediaforge import config

    parts = [
        "Settings come, highest first, from command-line options, `MEDIAFORGE_<SECTION>_<KEY>` "
        "environment variables, the project's `mediaforge.toml` and the user's `config.toml` "
        "(`MF-DEC-013`). The values of the pilot are the defaults. `mediaforge init` writes a commented "
        "`mediaforge.toml` with every setting; `mediaforge config` prints the settings in force and where "
        "each one comes from.\n",
        '```toml\n[voice]\nreference = "C:/voice/en-02.wav"\nconsent = "My own voice, recorded for MediaForge."\n```\n',
        f"The user file is `config.toml` in `%APPDATA%\\mediaforge` on Windows and "
        f"`$XDG_CONFIG_HOME/mediaforge` or `~/.config/mediaforge` elsewhere. Every value below can also "
        f"be set as `{config.ENV_PREFIX}<SECTION>_<KEY>`, such as `MEDIAFORGE_OUTPUT_FIGURE_EFFECTS=false`.\n",
    ]
    for name, rows in settings_rows().items():
        parts.append(f"\n## `[{name}]` {{#{name}}}\n")
        parts.append("| Key | Type | Default | What it is |\n| --- | --- | --- | --- |")
        for key, kind, default, comment in rows:
            if default.startswith(("DISCLOSURE", "field(")):
                default = "(see below)" if default.startswith("DISCLOSURE") else ""
            shown = f"`{default}`" if default else ""
            parts.append(f"| `{key}` | {kind} | {shown.replace('|', '\\|')} | {comment.replace('|', '\\|')} |")
    parts.append(
        f"\nThe disclosure every video and episode carries, which cannot be turned off:\n\n> {config.DISCLOSURE}\n"
    )
    return generated_page(
        "Configuration",
        "Every setting of MediaForge, its default and where it can be set.",
        "\n".join(parts),
        "src/mediaforge/config.py",
    )


def commands_page() -> str:
    from mediaforge import cli

    # The guide's opening paragraphs; its table of commands gives way to the generated sections.
    intro = rewrite(headings(CLI)[0][1].split("| Command |")[0], CLI, "reference/commands.qmd")
    page = sb.commands_page(cli.build_parser(), "mediaforge", intro)
    for heading in ("Problem codes", "Doctor requirements"):
        page += f"\n## {heading} {{#{slug(heading)}}}\n" + rewrite(section(CLI, heading), CLI, "reference/commands.qmd")
    return page


def _first_line(node: ast.AST) -> str:
    doc = ast.get_docstring(node) if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) else None
    return " ".join((doc or "").strip().split("\n\n")[0].split())


def _signature(node: ast.FunctionDef) -> str:
    args = [a.arg for a in node.args.posonlyargs + node.args.args]
    if node.args.vararg:
        args.append("*" + node.args.vararg.arg)
    elif node.args.kwonlyargs:
        args.append("*")
    args += [a.arg for a in node.args.kwonlyargs]
    if node.args.kwarg:
        args.append("**" + node.args.kwarg.arg)
    return f"{node.name}({', '.join(args)})"


def _cell(text: str) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def python_api_page() -> str:
    parts = [
        "Every module of the package and its public classes and functions, with the first paragraph of "
        "each docstring, read from the source of this release. The command line is the supported "
        "interface; these are for contributors.\n"
    ]
    for source in sorted((REPO / "src" / "mediaforge").glob("*.py")):
        if source.name == "__main__.py":
            continue
        name = source.stem
        tree = ast.parse(source.read_text(encoding="utf-8"))
        module = "mediaforge" if name == "__init__" else f"mediaforge.{name}"
        parts.append(f"\n## `{module}` {{#{slug(module)}}}\n\n{_first_line(tree)}\n")
        rows = []
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and not node.name.startswith("_"):
                shown = _signature(node) if isinstance(node, ast.FunctionDef) else f"class {node.name}"
                rows.append(f"| `{shown}` | {_cell(_first_line(node))} |")
        if rows:
            parts.append("| Name | What it does |\n| --- | --- |\n" + "\n".join(rows) + "\n")
    return generated_page(
        "Python API",
        "The modules and functions of the package, from their docstrings.",
        "".join(parts),
        "src/mediaforge/",
    )


# --------------------------------------------------------------------------- home


def home_page() -> str:
    from designforge.quartosite import Cover, Door, cover_hue, doors, feature_cards, front_matter, site_hero

    from mediaforge import cli

    parser = cli.build_parser()
    commands = sum(len(a.choices) for a in parser._subparsers._actions if getattr(a, "choices", None))  # type: ignore[union-attr]
    top = site_hero(
        pill=f"{commands} commands · {len(PIPELINES) - 1} pipelines · your own voice",
        title="Narrated videos",
        accent="of your repository.",
        lede="A script next to your content, approved in a pull request, becomes a narrated, captioned "
        "video and a podcast episode, checked and published to the repository's release.",
        actions=[("Get started", "get-started/index.html"), ("The pipeline", "get-started/the-pipeline.html")],
        facts=[("1920x1080", "30 fps video"), ("60-90 s", "a chapter"), ("-16 LUFS", "video and podcast")],
        covers=[
            Cover("Overview", "A book", "2 min", cover_hue(0)),
            Cover("Chapter", "Its figures", "90 s", cover_hue(1)),
            Cover("Podcast", "Every episode", "MP3", cover_hue(2)),
        ],
    )
    routes = doors(
        [
            Door(
                "get-started/quickstart.html",
                "Authors",
                "Make your first video",
                "Configure, check, build, validate.",
                "Quickstart",
                "check",
            ),
            Door(
                "guides/write-a-script.html",
                "Writers",
                "Write a script",
                "Scenes, figures and spoken text.",
                "The guide",
                "pencil",
            ),
            Door(
                "guides/use-your-own-repository.html",
                "Projects",
                "Use your own repository",
                "Any Git repository with scripts.",
                "The guide",
                "layout",
            ),
        ]
    )
    band = feature_cards(
        "Reproducible",
        "What MediaForge promises",
        [
            (
                "shield",
                "Your voice, with consent",
                "No narration without consent; the watermark and the AI note stay on.",
            ),
            ("check", "Checked before it ships", "Word error rate, loudness, duration and sums, or no publish."),
            ("pin", "From the repository", "Every video records the commit and the script it was made from."),
            ("door", "Nothing leaves without --yes", "publish says what it would upload first."),
        ],
    )
    return "\n".join(
        [
            front_matter("MediaForge", DESCRIPTION, body_classes="portal-home site-portal"),
            sb.html_block(top + routes),
            sb.html_block(band),
        ]
    )


# --------------------------------------------------------------------------- sections and config


def _have(path: str) -> bool:
    return path.endswith(".qmd") or (DOCS / path).is_file() or path in ROOT_PAGES.values() or path in MOVED.values()


def _links(pages: Sequence[Page]) -> tuple[qs.Link, ...]:
    return tuple(qs.Link(path, text, icon) for path, text, icon in pages if _have(path))


def sections() -> list[qs.Section]:
    get_started = qs.Section(
        "Get started", "rocket-takeoff", tuple(qs.Group(title, _links(pages)) for title, pages in GET_STARTED)
    )
    pipelines = qs.Section("Pipelines", "camera-reels", (qs.Group("", _links(PIPELINES)),))
    guides = qs.Section("Guides", "book", (qs.Group("", _links(GUIDES)),))
    examples = qs.Section("Examples", "collection", (qs.Group("", _links(EXAMPLES)),))
    reference = qs.Section("Reference", "journal-code", (qs.Group("", _links(REFERENCE)),))
    project = qs.project_section(lambda p: p if _have(p) else None)
    return [get_started, pipelines, guides, examples, reference, project]


def footer() -> str:
    from designforge.sitechrome import family_footer

    from mediaforge import __version__

    fonts = (
        '<a href="https://github.com/rsms/inter/blob/master/LICENSE.txt">Inter OFL</a>, '
        '<a href="https://github.com/JetBrains/JetBrainsMono/blob/master/OFL.txt">JetBrains Mono OFL</a>'
    )
    links = [
        f"MediaForge {escape(__version__)}",
        "Content: CC BY-SA 4.0",
        "Code: MIT",
        f"Fonts: {fonts}",
        f'<a href="{REPOSITORY}">Source</a>',
        f'<a href="{REPOSITORY}/issues">Report an issue</a>',
    ]
    return (
        '<strong class="footer-lead">MediaForge: narrated videos of your repository.</strong><br>'
        + " · ".join(links)
        + family_footer(SITE_URL)
    )


def site_config(facts: dict[str, Any]) -> str:
    from designforge.quartosite import theme_format, theme_resources
    from designforge.sitechrome import family_menu, source_item

    html = theme_format(THEME, layer_name=LAYER)
    html.update(ps.giscus(PROJECT, facts))
    site = qs.Site(
        title="MediaForge",
        url=SITE_URL,
        description=DESCRIPTION,
        repository=REPOSITORY,
        favicon=f"{THEME}/favicon.svg",
        social_image=f"{THEME}/{SOCIAL}",
        footer=footer(),
        post_render=("chrome.py",),
    )
    config = qs.quarto_config(
        site,
        sections(),
        html=html,
        after=[family_menu(), source_item(REPOSITORY)],
        resources=[*theme_resources(THEME), "robots.txt", "llms.txt", *redirects()],
    )
    return qs.to_yaml(config)


# --------------------------------------------------------------------------- old addresses


def redirects() -> dict[str, str]:
    """A page at each address of the site before the template (``site.toml``, until 0.2.0)."""
    guide = {
        slug(heading): cut.path.replace(".qmd", ".html") + (f"#{slug(heading)}" if len(cut.parts) > 1 else "")
        for cut in CUTS
        for heading in cut.parts
    }
    table: dict[str, tuple[str, dict[str, str]]] = {
        "getting-started.html": ("get-started/install.html", guide),
        "cli.html": ("reference/commands.html", {}),
        "script-format.html": ("reference/script-format.html", {}),
        "sources.html": ("get-started/sources.html", {}),
        "media-lock.html": ("reference/media-lock.html", {}),
        "decisions.html": ("project/decisions.html", {}),
        "status.html": ("project/status.html", {}),
        "changelog.html": ("project/changelog.html", {}),
        "security.html": ("project/security.html", {}),
    }
    return sb.redirect_pages(SITE_URL, table)


# --------------------------------------------------------------------------- the build

LAYER_CSS = """/* MediaForge's layer on the template. */
.site-generated-note { color: var(--muted); font-size: var(--web-small-px); }
"""
CHROME = sb.chrome_script("docsite.build")
NOT_FOUND = sb.not_found_page("MediaForge")


def _has_hero(html: str) -> bool:
    return "portal-home" not in html


def apply_chrome(site: Path) -> int:
    from designforge.quartosite import apply_chrome as chrome

    return int(chrome(Path(site), hero=_has_hero))


def llms() -> str:
    base = SITE_URL.rstrip("/")

    def link(path: str, text: str) -> LlmsLink:
        return LlmsLink(text, f"{base}/{path.rsplit('.', 1)[0]}.html")

    start = [link(p, t) for _, pages in GET_STARTED for p, t, _ in pages if _have(p)]
    return llms_txt(
        "MediaForge",
        DESCRIPTION,
        [
            ("Start", start),
            ("Pipelines", [link(p, t) for p, t, _ in PIPELINES if _have(p)]),
            ("Guides", [link(p, t) for p, t, _ in GUIDES if _have(p)]),
            ("Reference", [link(p, t) for p, t, _ in REFERENCE if _have(p)]),
            ("Optional", [LlmsLink("Source", REPOSITORY)]),
        ],
    )


def build_site(out: Path = OUT, log: Callable[[str], None] = print) -> dict[str, int]:
    from designforge.design import favicon_svg
    from designforge.quartosite import write_theme

    out = Path(out)
    write_theme(out / THEME, layer=LAYER_CSS, layer_name=LAYER, images=[REPO / "assets" / SOCIAL])
    (out / THEME / "favicon.svg").write_text(favicon_svg(), encoding="utf-8")
    pages: dict[str, str] = {}
    for path, target_path in SITE.pages():
        raw = (REPO / path).read_text(encoding="utf-8")
        title, _, _ = sb.split_sections(raw)
        body = re.sub(r"\A#\s+.+?\n+", "", raw)
        if path == "README.md":
            title = "Overview"
        pages[target_path] = docs_page(title or "MediaForge", rewrite(body, path, target_path), path, raw=raw)
    for cut in CUTS:
        pages[cut.path] = cut_page(cut)
    pages["get-started/configuration.qmd"] = configuration_page()
    pages["reference/commands.qmd"] = commands_page()
    pages["reference/python-api.qmd"] = python_api_page()
    pages["index.qmd"] = home_page()
    pages["404.qmd"] = NOT_FOUND
    project = {p.relative_to(out).as_posix(): text for p, text in ps.project_pages(PROJECT, out).items()}
    for name, source in (("decisions", "docs/decisions.md"), ("licences", "README.md")):
        key = f"project/{name}.qmd"
        project[key] = rewrite(project[key], source, key)
    pages.update(project)
    pages.update(redirects())
    pages["_quarto.yml"] = site_config(ps.load_facts(out))
    pages["chrome.py"] = CHROME
    pages["robots.txt"] = robots_txt(SITE_URL)
    pages["llms.txt"] = llms()
    count = sb.write_files(out, pages)
    log(f"Wrote {count} files in {out}")
    return {"pages": count}


def check_site(out: Path = OUT) -> list[str]:
    """Every relative link of the generated pages resolves, and every heading of the getting-started
    guide is on a page."""
    problems = sb.check_links(Path(out))
    for heading, _ in headings(GUIDE)[1:]:
        if slug(heading) not in PLACES:
            problems.append(f"{GUIDE}: the heading {heading!r} is on no page")
    return problems


def fetch_project(out: Path = OUT) -> dict[str, Any]:
    return dict(ps.fetch_project(PROJECT, out))
