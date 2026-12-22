# FAQ

## Whose voice does it use?

The author's own, cloned from a reference recording they made. MediaForge does not narrate without
a consent statement (`voice.consent`), every output carries the PerTh watermark, and every video and
episode says that the voice is AI-generated. None of these can be turned off (`MF-DEC-013`).

## Do I need a GPU?

Narration wants an NVIDIA GPU with 8 GB or more and falls back to the CPU, much more slowly
(`MF-DEC-004`). Composition, rendering and validation run on the CPU.

## Can I use it outside the handbooks?

Yes. Any Git repository with a `mediaforge.yaml` and scripts at `video/<folder>/script.md` is a
source ([Use your own repository](../guides/use-your-own-repository.qmd), `MF-DEC-015`).

## Where are the videos published?

In the source repository's GitHub release, the reference copy. YouTube is the distribution copy,
uploaded by hand for now (`MF-DEC-008`). The podcast feed points at the release's MP3 files.

## Who writes the scripts?

An agent drafts each script from its content and the author approves it in a pull request of the
source repository (`MF-DEC-006`). `validate` fails on a `[TODO]` or on a script newer than its
video.

## How long is a video?

A chapter video lasts 60 to 90 seconds and an overview about two minutes (`MF-DEC-007`); `validate`
allows `quality.duration_tolerance` around the script's `target_seconds`.

## Is there an avatar?

No. An avatar is not considered before Phase 4 (`MF-DEC-009`).
