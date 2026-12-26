# Sources

MediaForge makes videos from a **source**: a Git repository that keeps its video scripts at
`video/<folder>/script.md` (`MF-DEC-015`). A handbook is a source, and so is a DocForge repository,
a course or any project that wants short narrated videos of its own content.

The repository is what makes a video trustworthy: its script is approved in a pull request
(`MF-DEC-006`), its commit identifies the version a video was made from, its GitHub release holds
the published files (`MF-DEC-008`) and `media.lock.json` in it lists them
([`media-lock.md`](media-lock.md), `MF-DEC-012`).

## The descriptor

A source describes itself in `mediaforge.yaml` at its root. Without it, a HandbookForge
`book.yaml` is read instead, so the handbooks need no change.

```yaml
# mediaforge.yaml
title: "Platform Engineering Course"
summary: "Ten short lessons on building an internal platform."
repository: "https://github.com/acme/course"   # optional
site: "https://example.org/course/"            # optional
language: en                                   # optional
figures:                                       # optional
  folder: diagrams
  style: transparent
```

| Key | Used for | Default | From `book.yaml` |
| --- | --- | --- | --- |
| `title` | The title scene, the closing scene and the footer (required) | — | `title` |
| `summary` | The line under the title in an overview | empty | `catalog.summary` |
| `repository` | The GitHub repository (`owner/name` or URL) whose release `publish` uploads to | — | `repository.url` |
| `site` | The address shown by the closing scene | The GitHub Pages address of `repository` | GitHub Pages of `repository.url` |
| `language` | The language of the narration and captions | `en` | `language` |
| `figures.folder` | The folder of the Graphviz sources that `figure` scenes draw | `assets/diagrams/src` | `assets/diagrams/src` |
| `figures.style` | The DiagramForge style, `classic` or `transparent` | The style in the repository's DiagramForge render manifest | same |
| `cards.folder` | The folder of the reference cards that `card` scenes show | `cards` | `_site/handbook-render/cards/web` |
| `cards.file` | A card's file name in that folder; `{name}` is the scene's `card` | `{name}.svg` | `{name}-landscape-light.svg` |

Only plain `key: "value"` lines and one level of nesting are read; a `#` starts a comment.

## Finding a source

`narrate`, `render`, `build`, `validate`, `publish` and `podcast` take sources as paths or as
names under `sources.repositories` (`sources.books` is still read as an alias): the folder itself,
or the one folder there with the given word in its hyphenated name (`solutions` finds
`handbook-solutions-architecture`, `course` finds `platform-course`). A folder is a source when it
has `mediaforge.yaml` or `book.yaml`.

## Kinds of source

`sources.kind` in `mediaforge.toml` names the kind of source. `repository` is the only kind today,
and any other value is refused. Another kind, such as a loose local folder or a content service,
needs a new decision and must say, as a repository does:

1. where its scripts live and how a script is approved;
2. what identifies the version a video was made from;
3. where its videos are published;
4. where its index of videos (`media.lock.json`) is written.
