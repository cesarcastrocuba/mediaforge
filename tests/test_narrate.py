"""The narration tool reads a video script's spoken text and times its captions."""

from __future__ import annotations

import ast
import importlib.util
import json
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
    # Only the short sounds (breath and click) are noise-like; words are voiced.
    assert narrate.speech_span(levels, lambda start, end: end - start <= 25) == (35, 155)
    # A short loud word at the end is speech, not a stray noise.
    assert narrate.speech_span(speech * 50 + silence * 10 + speech * 8 + silence * 5) == (0, 68)
    # A quiet, short final syllable that is voiced, not noise, is kept.
    syllable = levels[:155] + silence * 4 + breath * 20 + silence * 10
    assert narrate.speech_span(syllable, lambda start, end: False) == (20, 179)
    assert narrate.speech_span(syllable, lambda start, end: end - start <= 25) == (35, 155)
    # A faint short sound is dropped even when it sounds voiced.
    faint = levels[:155] + silence * 4 + [-50.0] * 10 + silence * 10
    assert narrate.speech_span(faint, lambda start, end: False) == (20, 155)
    # A take that is only a quiet sound keeps it.
    assert narrate.speech_span(silence * 5 + breath * 5 + silence * 5) == (5, 10)


def test_speech_span_drops_a_loud_breath_after_the_last_word():
    narrate = _narrate()
    silence, speech, loud_breath = [-90.0], [-15.0], [-21.0]
    # The chapter 1 tail: the last word, half a second of silence, then 0.35 s of breath as loud as speech.
    levels = speech * 80 + silence * 50 + loud_breath * 35 + silence * 2
    assert narrate.speech_span(levels, lambda start, end: True) == (0, 80)
    # Faint leftovers between the word and the breath do not shorten the silence (chapter 1 scene 5).
    leftovers = speech * 80 + silence * 30 + [-55.0] * 10 + silence * 8 + loud_breath * 39 + silence * 2
    assert narrate.speech_span(leftovers, lambda start, end: True) == (0, 80)
    # A voiced sound there is a word and stays.
    assert narrate.speech_span(levels, lambda start, end: False) == (0, 165)
    # A noise-like sound right after the word (a final "s") is no breath.
    assert narrate.speech_span(speech * 80 + silence * 5 + loud_breath * 20, lambda start, end: True) == (0, 105)
    # A long sound after the pause is speech, whatever it sounds like.
    assert narrate.speech_span(speech * 80 + silence * 50 + loud_breath * 70, lambda start, end: True) == (0, 200)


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


def test_script_words_take_the_heard_times_and_fill_the_gaps() -> None:
    expected = "We record 180 decisions, then review them.".split()
    heard = [("we", 0.0, 0.2), ("record", 0.25, 0.6), ("one", 0.7, 0.8), ("hundred", 0.8, 1.0), ("eighty", 1.0, 1.3)]
    heard += [("decisions,", 1.35, 1.9), ("then", 2.4, 2.6), ("reviews", 2.65, 3.0), ("them.", 3.05, 3.3)]
    words = scriptmd.align_words(expected, heard)
    assert [w for w, _, _ in words] == expected
    assert words[0] == ("We", 0.0, 0.2) and words[3] == ("decisions,", 1.35, 1.9)
    assert words[2][1] == 0.6 and words[2][2] == 1.35  # "180" spans the unmatched words
    assert words[5][1] == 2.6 and words[5][2] == 3.05  # "review" heard as "reviews"
    sentences = ["We record 180 decisions, then review them."]
    assert scriptmd.sentence_times(sentences, words) == [(sentences[0], 0.0, 3.3)]
    assert scriptmd.align_words(["Hello."], []) == [("Hello.", 0.0, 0.0)]


def test_word_captions_start_on_their_first_word() -> None:
    sentence = "One two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen"
    words = [(w, i * 0.5, i * 0.5 + 0.4) for i, w in enumerate(sentence.split())]
    vtt = scriptmd.webvtt_words([sentence], words)
    cues = [block.splitlines() for block in vtt.split("\n\n")[1:] if block.strip()]
    first = len(scriptmd.caption_chunks(sentence)[0].split())
    assert len(cues) == 2
    second_start = scriptmd.timestamp(first * 0.5)
    assert cues[0][0] == f"00:00:00.000 --> {second_start}"  # ends where the next cue starts
    assert cues[1][0] == f"{second_start} --> 00:00:08.300"  # the last word ends at 7.9 s and lingers 0.4 s


def test_check_puts_sentences_and_captions_on_the_heard_words(tmp_path: Path) -> None:
    check = _check()
    timings = {
        "seconds": 4.0,
        "scenes": [
            {
                "scene": 1,
                "start": 1.0,
                "end": 4.0,
                "sentences": [
                    {"text": "Hello there.", "start": 1.0, "end": 2.0},
                    {"text": "Bye.", "start": 2.5, "end": 4.0},
                ],
            }
        ],
    }
    check.retime(timings["scenes"][0], [("hello", 1.1, 1.4), ("there", 1.5, 1.8), ("bye", 3.2, 3.5)])
    scene = timings["scenes"][0]
    assert [(s["start"], s["end"]) for s in scene["sentences"]] == [(1.1, 1.8), (3.2, 3.5)]
    check.write_word_timings(tmp_path, timings)
    assert json.loads((tmp_path / "timings.json").read_text())["scenes"][0]["words"][2]["text"] == "Bye."
    assert "00:00:03.200 --> 00:00:03.900\nBye." in (tmp_path / "captions.vtt").read_text()
    check.retime(timings["scenes"][0], [])  # nothing heard: the times stay
    assert scene["sentences"][0]["start"] == 1.1


def test_captions_share_words_evenly_instead_of_leaving_one_word_alone():
    text = "It is written to be consulted during real design work and reviews, not read once and forgotten."
    chunks = scriptmd.caption_chunks(text)
    assert all(len(line) <= scriptmd.CAPTION_LINE for chunk in chunks for line in chunk.split("\n"))
    assert min(len(line.split()) for chunk in chunks for line in chunk.split("\n")) >= 3
    assert " ".join(" ".join(chunks).split()) == text
    assert scriptmd.caption_chunks("Short.") == ["Short."]
    assert scriptmd.caption_chunks("") == []
    assert scriptmd.caption_chunks("x" * 50) == ["x" * 50]  # a word longer than a line stays whole


def test_speech_span_drops_a_mouth_click_parted_from_the_words():
    narrate = _narrate()
    silence, speech, click = [-90.0], [-15.0], [-29.0]
    # The chapter 4 tail: the last word, 0.58 s of near silence, then a tonal click of 0.05 s.
    levels = speech * 150 + silence * 58 + click * 5 + silence * 20
    assert narrate.speech_span(levels, lambda start, end: False) == (0, 150)
    # The same click before the first word.
    assert narrate.speech_span(silence * 10 + click * 5 + silence * 40 + speech * 100) == (55, 155)
    # The card-format chapter 2 tail: "it.", 0.37 s of near silence, a loud voiced sound of 0.11 s.
    levels = speech * 150 + silence * 37 + [-5.0] * 11 + silence * 10
    assert narrate.speech_span(levels, lambda start, end: False) == (0, 150)
    # A short final word, 0.2 s long, after the same pause stays.
    levels = speech * 150 + silence * 37 + speech * 20 + silence * 10
    assert narrate.speech_span(levels, lambda start, end: False) == (0, 207)
    # A short word after a short pause stays.
    assert narrate.speech_span(speech * 150 + silence * 10 + speech * 8, lambda start, end: False) == (0, 168)
