# Write a script

A script is a Markdown file in the source repository that MediaForge narrates and shows. This guide
takes you through one; [Script format](../script-format.md) is the full reference.

## 1. Pick the folder

`video/overview/script.md` for the whole source, `video/<file stem>/script.md` for a chapter or a
topic (such as `video/ch01-architecture-requirements/script.md`).

## 2. Write the front matter

Name the source and its commit, what the video covers (`subject.kind`, and `subject.source` for a
chapter or topic), the language, the planned length and `status: draft`.

## 3. Write the scenes

Each scene is a `## N. Title` section with `- key: value` bullets (`layout`, `visual`, `source`, and
for a figure `figure` and `reveal`) and then the spoken text as plain paragraphs. Write numbers and
symbols as they are spoken and no Markdown in the spoken text. At about 2.5 words a second, a
90-second chapter video holds about 210 words.

## 4. Try it as a draft

```bash
uv run mediaforge narrate mysource --video ch01-architecture-requirements --allow-draft
uv run mediaforge render mysource --video ch01-architecture-requirements
```

## 5. Approve it

Open a pull request in the source repository. When it is approved, set `status: approved` and merge:
only an approved script is narrated for real (`MF-DEC-006`).
