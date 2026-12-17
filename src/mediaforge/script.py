"""Read a video script (``video/<folder>/script.md`` in a book) and time its captions.

Standard library only and Python 3.12 syntax: ``tools/narrate`` imports it from the checkout.

A script has YAML-style front matter (``key: value`` lines, and one level of nesting read as
``parent.key``, such as ``subject.kind``), then one ``## N. Title`` section per
scene: ``- key: value`` bullets (layout, visual, source) and the spoken text as plain paragraphs.
Only the spoken text is narrated and captioned.
"""

from __future__ import annotations

import difflib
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


def _partition(words: list[str], parts: int) -> list[list[str]]:
    """``words`` in ``parts`` consecutive groups whose longest joined text is as short as possible."""
    n = len(words)
    width = [[0] * (n + 1) for _ in range(n + 1)]
    for i in range(n):
        total = -1
        for j in range(i, n):
            total += len(words[j]) + 1
            width[i][j + 1] = total
    inf = float("inf")
    best = [[inf] * (n + 1) for _ in range(parts + 1)]
    cut = [[0] * (n + 1) for _ in range(parts + 1)]
    best[0][0] = 0
    for k in range(1, parts + 1):
        for j in range(1, n + 1):
            for i in range(k - 1, j):
                cost = max(best[k - 1][i], width[i][j])
                if cost < best[k][j]:
                    best[k][j], cut[k][j] = cost, i
    groups, j = [], n
    for k in range(parts, 0, -1):
        i = cut[k][j]
        groups.append(words[i:j])
        j = i
    return groups[::-1]


def caption_chunks(sentence: str, width: int = CAPTION_LINE) -> list[str]:
    """Split a sentence into cues of one or two lines of at most ``width`` characters, at word
    boundaries, as even as possible: no one-word last line or cue when the words can be shared."""
    words = sentence.split()
    if not words:
        return []
    for cues in range(1, len(words) + 1):
        groups = _partition(words, cues)
        chunks = []
        for group in groups:
            text = " ".join(group)
            if len(text) <= width:
                chunks.append(text)
                continue
            lines = [" ".join(line) for line in _partition(group, 2)] if len(group) > 1 else [text]
            if any(len(line) > width for line in lines) and len(group) > 1:
                break
            chunks.append("\n".join(lines))
        else:
            return chunks
    return words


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


Word = tuple[str, float, float]  # a script word as written, its start and end in seconds


def word_key(word: str) -> str:
    """How words are compared with a transcript: lower case, letters and digits only."""
    return re.sub(r"[^a-z0-9]", "", word.lower())


def align_words(expected: list[str], heard: list[Word]) -> list[Word]:
    """The script's words timed by a transcript's words (MF-DEC-007: exact script text, Whisper's
    timings). Matching words take the heard times; a run without a match shares the time between
    its neighbours in proportion to its length."""
    matcher = difflib.SequenceMatcher(
        None, [word_key(w) for w in expected], [word_key(w) for w, _, _ in heard], autojunk=False
    )
    times: list[tuple[float, float] | None] = [None] * len(expected)
    for block in matcher.get_matching_blocks():
        for k in range(block.size):
            _, start, end = heard[block.b + k]
            times[block.a + k] = (start, end)
    first = heard[0][1] if heard else 0.0
    last = heard[-1][2] if heard else 0.0
    timed: list[Word] = []
    i = 0
    while i < len(expected):
        if times[i] is not None:
            start, end = times[i]  # type: ignore[misc]
            timed.append((expected[i], start, end))
            i += 1
            continue
        j = i
        while j < len(expected) and times[j] is None:
            j += 1
        gap_start = timed[-1][2] if timed else first
        gap_end = times[j][0] if j < len(expected) else last  # type: ignore[index]
        gap_end = max(gap_end, gap_start)
        run = expected[i:j]
        total = sum(len(w) for w in run) or 1
        at = gap_start
        for word in run:
            until = at + (gap_end - gap_start) * len(word) / total
            timed.append((word, round(at, 3), round(until, 3)))
            at = until
        i = j
    return timed


def sentence_times(sentences: list[str], words: list[Word]) -> list[tuple[str, float, float]]:
    """Each sentence's start and end from its timed words (the words of all sentences, in order)."""
    timed, at = [], 0
    for sentence in sentences:
        count = len(sentence.split())
        own = words[at : at + count]
        at += count
        timed.append((sentence, own[0][1], own[-1][2]) if own else (sentence, 0.0, 0.0))
    return timed


def webvtt_words(sentences: list[str], words: list[Word], linger: float = 0.4) -> str:
    """WebVTT whose cues start on their first word and end after their last (``linger`` seconds
    later, or when the next cue starts), from the timed words of ``sentences`` in order."""
    spans: list[tuple[float, float, str]] = []
    at = 0
    for sentence in sentences:
        for chunk in caption_chunks(sentence):
            count = len(chunk.split())
            own = words[at : at + count]
            at += count
            if own:
                spans.append((own[0][1], own[-1][2], chunk))
    cues = ["WEBVTT", ""]
    for index, (start, end, text) in enumerate(spans):
        following = spans[index + 1][0] if index + 1 < len(spans) else end + linger
        until = max(min(end + linger, following), end)
        cues += [f"{timestamp(start)} --> {timestamp(until)}", text, ""]
    return "\n".join(cues)


SUBJECTS = ("overview", "chapter", "appendix", "topic", "case", "document")  # MF-DEC-012, MF-DEC-015


def subject_problems(meta: dict[str, str]) -> list[str]:
    """What is wrong with the script's ``subject`` (MF-DEC-012); empty when it is fine."""
    kind = meta.get("subject.kind", "")
    if kind not in SUBJECTS:
        found = f"is {kind!r}" if kind else "is missing"
        return [f"subject.kind {found}: one of {', '.join(SUBJECTS)}"]
    if kind in ("chapter", "appendix", "topic") and not meta.get("subject.source"):
        return [f"a {kind} video needs subject.source, the file it covers"]
    if kind in ("case", "document") and not meta.get("subject.companion"):
        return [f"a {kind} video needs subject.companion, its slug in xrefs.lock.json"]
    return []
