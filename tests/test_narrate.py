"""The narration tool reads a video script's spoken text and times its captions."""

from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path

import pytest

from mediaforge import script as scriptmd

TOOL = Path(__file__).resolve().parents[1] / "tools" / "narrate"

SCRIPT = """---
book: example-handbook
subject:
  kind: overview
status: approved
---

# Example Handbook: overview

Only the spoken text is narrated.

## 1. Title

- layout: title
- visual: the title, in the book's
  theme
- source: `book.yaml`

A first sentence. Does a question
end one? Yes!

## 2. Close

- layout: closing

The handbook is free to read online.
"""


def test_parse_reads_front_matter_fields_and_spoken_text():
    script = scriptmd.parse(SCRIPT)
    assert script.meta == {"book": "example-handbook", "subject.kind": "overview", "status": "approved"}
    assert [scene.title for scene in script.scenes] == ["Title", "Close"]
    first = script.scenes[0]
    assert first.fields["visual"] == "the title, in the book's theme"
    assert first.text == "A first sentence. Does a question end one? Yes!"
    assert first.sentences() == ["A first sentence.", "Does a question end one?", "Yes!"]


def test_parse_rejects_misnumbered_or_silent_scenes():
    with pytest.raises(ValueError, match="numbered"):
        scriptmd.parse(SCRIPT.replace("## 2. Close", "## 3. Close"))
    with pytest.raises(ValueError, match="no spoken text"):
        scriptmd.parse(SCRIPT.replace("The handbook is free to read online.", ""))


def test_captions_split_long_sentences_into_two_line_cues_in_proportion():
    text = "word " * 30
    chunks = scriptmd.caption_chunks(text.strip())
    assert all(len(line) <= scriptmd.CAPTION_LINE for chunk in chunks for line in chunk.split("\n"))
    assert all(chunk.count("\n") <= 1 for chunk in chunks)
    vtt = scriptmd.webvtt([(0.0, 2.0, "Short one."), (2.3, 3661.5, text.strip())])
    assert vtt.startswith("WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nShort one.\n")
    assert vtt.rstrip().endswith("word word")
    assert "--> 01:01:01.500\n" in vtt


def test_takes_group_sentences_and_share_their_time():
    sentences = ["One two.", "Three four five?", "x" * 50, "Six."]
    assert scriptmd.takes(sentences, 30) == [["One two.", "Three four five?"], ["x" * 50], ["Six."]]
    timed = scriptmd.share(["abcd", "abcdefghijkl"], 1.0, 5.0)
    assert timed == [("abcd", 1.0, 2.0), ("abcdefghijkl", 2.0, 5.0)]


def _narrate():
    spec = importlib.util.spec_from_file_location("narrate", TOOL / "narrate.py")
    assert spec and spec.loader
    narrate = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(TOOL))
    try:
        spec.loader.exec_module(narrate)
    finally:
        sys.path.remove(str(TOOL))
    return narrate


def test_plausible_takes_reject_cut_and_runaway_audio():
    narrate = _narrate()
    text = "x" * 100
    assert narrate.plausible(text, 7.0)
    assert not narrate.plausible(text, 0.12)
    assert not narrate.plausible(text, 30.0)


def test_speech_span_leaves_out_stray_noises_but_keeps_pauses_and_short_words():
    narrate = _narrate()
    silence, speech, breath = [-90.0], [-15.0], [-40.0]
    # Breath before, two words with a comma pause, then a mouth click after the last word.
    levels = silence * 20 + breath * 5 + silence * 10 + speech * 50 + silence * 30 + speech * 40
    levels += silence * 15 + breath * 6 + silence * 20
    assert narrate.speech_span(levels) == (35, 155)
    # A short loud word at the end is speech, not a stray noise.
    assert narrate.speech_span(speech * 50 + silence * 10 + speech * 8 + silence * 5) == (0, 68)
    # A quiet, short final syllable that is voiced, not noise, is kept.
    syllable = levels[:155] + silence * 4 + breath * 20 + silence * 10
    assert narrate.speech_span(syllable, lambda start, end: False) == (20, 179)
    assert narrate.speech_span(syllable, lambda start, end: True) == (35, 155)
    # A faint short sound is dropped even when it sounds voiced.
    faint = levels[:155] + silence * 4 + [-50.0] * 10 + silence * 10
    assert narrate.speech_span(faint, lambda start, end: False) == (20, 155)
    # A take that is only a quiet sound keeps it.
    assert narrate.speech_span(silence * 5 + breath * 5 + silence * 5) == (5, 10)


def test_the_gpu_scripts_parse():
    for name in ("narrate.py", "check.py", "podcast.py"):
        ast.parse((TOOL / name).read_text(encoding="utf-8"))


def _check():
    spec = importlib.util.spec_from_file_location("narrate_check", TOOL / "check.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_check_does_not_count_writing_differences_as_errors():
    check = _check()
    assert check.number_words(180) == "one hundred eighty"
    assert check.number_words(1_500) == "one thousand five hundred"
    assert check.number_words(40) == "forty"
    pairs = [
        ("It has one hundred eighty pages.", "It has 180 pages."),
        ("About a hundred and eighty stores.", "About 180 stores."),
        ("Roughly one hundred and fifty applications.", "Roughly 150 applications."),
        ("How architecture is practised.", "How architecture is practiced."),
        ("Every codebase has an architecture.", "Every code base has an architecture."),
    ]
    for expected, heard in pairs:
        assert check.word_error_rate(*check.normalize(expected, heard)) == 0, heard
    assert check.word_error_rate(*check.normalize("Generated with AI.", "Generated with IE.")) > 0


def _podcast():
    spec = importlib.util.spec_from_file_location("podcast", TOOL / "podcast.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_podcast_measures_then_normalizes_to_the_podcast_loudness():
    podcast = _podcast()
    stderr = 'frame=1\n[Parsed_loudnorm_0 @ 0x1]\n{\n "input_i" : "-21.30", "input_tp" : "-3.10",\n'
    stderr += ' "input_lra" : "4.20", "input_thresh" : "-31.60", "target_offset" : "0.10"\n}\n'
    measured = podcast.parse_measurement(stderr)
    assert measured["input_i"] == "-21.30"
    assert podcast.loudnorm().endswith(":print_format=json")
    command = podcast.encode_command("ffmpeg", Path("n.wav"), Path("n.mp3"), measured, {"title": "A: overview"})
    second = command[command.index("-af") + 1]
    assert (
        second.startswith("acompressor=")
        and "I=-16.0:TP=-1.5" in second
        and "measured_I=-21.30" in second
        and "linear=true" in second
    )
    assert command[-3:] == ["-metadata", "title=A: overview", "n.mp3"]
    with pytest.raises(ValueError, match="no loudnorm"):
        podcast.parse_measurement("no json here")


@pytest.mark.parametrize(
    ("meta", "problem"),
    [
        ({"subject.kind": "overview"}, ""),
        ({"subject.kind": "chapter", "subject.source": "manuscript/chapters/ch01.qmd"}, ""),
        ({"subject.kind": "case", "subject.companion": "bank-onboarding"}, ""),
        ({}, "subject.kind is missing"),
        ({"subject.kind": "trailer"}, "subject.kind is 'trailer'"),
        ({"subject.kind": "appendix"}, "needs subject.source"),
        ({"subject.kind": "document"}, "needs subject.companion"),
    ],
)
def test_every_script_says_what_it_covers(meta: dict[str, str], problem: str) -> None:
    problems = scriptmd.subject_problems(meta)
    assert (problem in problems[0]) if problem else problems == []


def test_nested_front_matter_reads_as_dotted_keys() -> None:
    text = "---\nbook: b\nsubject:\n  kind: chapter\n  source: ch01.qmd\nstatus: approved\n---\n\n## 1. A\n\nText.\n"
    assert scriptmd.parse(text).meta == {
        "book": "b",
        "subject.kind": "chapter",
        "subject.source": "ch01.qmd",
        "status": "approved",
    }
