"""Read a video script (``video/<folder>/script.md`` in a book) and time its captions.

Standard library only and Python 3.12 syntax: ``tools/narrate`` imports it from the checkout.

A script has YAML-style front matter (``key: value`` lines, and one level of nesting read as
``parent.key``, such as ``subject.kind``), then one ``## N. Title`` section per
scene: ``- key: value`` bullets (layout, visual, source) and the spoken text as plain paragraphs.
Only the spoken text is narrated and captioned.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

SCENE = re.compile(r"^##\s+(\d+)\.\s+(.+?)\s*$")
BULLET = re.compile(r"^-\s+([a-z_]+):\s*(.*)$")
# A sentence ends at . ? or ! followed by a space and a capital letter or a quote.
SENTENCE_END = re.compile(r"(?<=[.?!])\s+(?=[A-Z\"'])")
CAPTION_LINE = 42  # characters per caption line, two lines per cue


@dataclass
class Scene:
    number: int
    title: str
    fields: dict[str, str] = field(default_factory=dict)
    text: str = ""

    def sentences(self) -> list[str]:
        return split_sentences(self.text)


@dataclass
class Script:
    meta: dict[str, str]
    scenes: list[Scene]


def parse(markdown: str) -> Script:
    lines = markdown.splitlines()
    meta: dict[str, str] = {}
    start = 0
    if lines and lines[0].strip() == "---":
        end = lines.index("---", 1)
        parent = ""
        for line in lines[1:end]:
            key, _, value = line.partition(":")
            if not key.strip():
                continue
            nested = line.startswith((" ", "\t")) and parent
            name = f"{parent}.{key.strip()}" if nested else key.strip()
            if not nested:
                parent = key.strip() if not value.strip() else ""
            if value.strip():
                meta[name] = value.strip()
        start = end + 1

    scenes: list[Scene] = []
    paragraphs: list[str] = []
    last_bullet: str | None = None
    for raw in lines[start:]:
        line = raw.rstrip()
        heading = SCENE.match(line)
        if heading:
            if scenes:
                scenes[-1].text = " ".join(paragraphs)
            scenes.append(Scene(int(heading.group(1)), heading.group(2)))
            paragraphs, last_bullet = [], None
            continue
        if not scenes or line.startswith("#"):
            continue
        bullet = BULLET.match(line)
        if bullet:
            last_bullet = bullet.group(1)
            scenes[-1].fields[last_bullet] = bullet.group(2).strip()
        elif last_bullet and line.startswith("  ") and line.strip():
            scenes[-1].fields[last_bullet] += " " + line.strip()
        elif line.strip():
            last_bullet = None
            paragraphs.append(line.strip())
        else:
            last_bullet = None
    if scenes:
        scenes[-1].text = " ".join(paragraphs)
    numbers = [scene.number for scene in scenes]
    if numbers != list(range(1, len(scenes) + 1)):
        raise ValueError(f"scenes must be numbered 1..n in order, found {numbers}")
    for scene in scenes:
        if not scene.text:
            raise ValueError(f"scene {scene.number} has no spoken text")
    return Script(meta, scenes)


def split_sentences(text: str) -> list[str]:
    return [part.strip() for part in SENTENCE_END.split(" ".join(text.split())) if part.strip()]


def takes(sentences: list[str], max_chars: int) -> list[list[str]]:
    """Group consecutive sentences into takes of at most ``max_chars``; a longer sentence stands alone."""
    groups: list[list[str]] = []
    for sentence in sentences:
        if groups and len(" ".join(groups[-1])) + 1 + len(sentence) <= max_chars:
            groups[-1].append(sentence)
        else:
            groups.append([sentence])
    return groups


def share(sentences: list[str], start: float, end: float) -> list[tuple[str, float, float]]:
    """Share a take's time among its sentences in proportion to their length."""
    total = sum(len(sentence) for sentence in sentences)
    timed = []
    at = start
    for sentence in sentences:
        until = at + (end - start) * len(sentence) / total
        timed.append((sentence, at, until))
        at = until
    return timed


def caption_chunks(sentence: str, width: int = CAPTION_LINE) -> list[str]:
    """Split a sentence into cues of at most two lines of ``width`` characters, at word boundaries."""
    lines: list[str] = []
    for word in sentence.split():
        if lines and len(lines[-1]) + 1 + len(word) <= width:
            lines[-1] += " " + word
        else:
            lines.append(word)
    return ["\n".join(lines[i : i + 2]) for i in range(0, len(lines), 2)]


def timestamp(seconds: float) -> str:
    millis = round(seconds * 1000)
    hours, millis = divmod(millis, 3_600_000)
    minutes, millis = divmod(millis, 60_000)
    secs, millis = divmod(millis, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"


def webvtt(sentences: list[tuple[float, float, str]]) -> str:
    """WebVTT for timed sentences: each sentence's time is shared by its cues in proportion to length."""
    cues = ["WEBVTT", ""]
    for start, end, text in sentences:
        chunks = caption_chunks(text)
        total = sum(len(chunk) for chunk in chunks)
        at = start
        for chunk in chunks:
            until = at + (end - start) * len(chunk) / total
            cues += [f"{timestamp(at)} --> {timestamp(until)}", chunk, ""]
            at = until
    return "\n".join(cues)


SUBJECTS = ("overview", "chapter", "appendix", "case", "document")  # MF-DEC-012


def subject_problems(meta: dict[str, str]) -> list[str]:
    """What is wrong with the script's ``subject`` (MF-DEC-012); empty when it is fine."""
    kind = meta.get("subject.kind", "")
    if kind not in SUBJECTS:
        found = f"is {kind!r}" if kind else "is missing"
        return [f"subject.kind {found}: one of {', '.join(SUBJECTS)}"]
    if kind in ("chapter", "appendix") and not meta.get("subject.source"):
        return [f"a {kind} video needs subject.source, the manuscript file it covers"]
    if kind in ("case", "document") and not meta.get("subject.companion"):
        return [f"a {kind} video needs subject.companion, its slug in xrefs.lock.json"]
    return []
