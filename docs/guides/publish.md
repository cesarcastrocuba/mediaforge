# Publish

Publishing is the one step that leaves your machine, so it asks you to say so.

## 1. See what would be uploaded

```bash
uv run mediaforge publish solutions
```

`publish` validates the video again and lists the files it would upload and the files it would
write. Nothing is uploaded.

## 2. Upload

```bash
uv run mediaforge publish solutions --yes
```

With `--yes`, the MP4, poster, captions and MP3 go to the source repository's GitHub release
(`publish.release`, default the latest), with the GitHub CLI (`gh`). `media.lock.json` and the
podcast feed are written in the source repository, and `youtube.txt` next to the video. Commit those
two files in the source repository through a pull request.

## 3. YouTube

YouTube is the distribution copy and is uploaded by hand for now (`MF-DEC-008`): use the title and
description in `youtube.txt`, which carries the AI-voice note. The description lists the video's
chapters (`0:00 Introduction`, a name `publish.youtube_intro` changes, then one line per scene, named by the script's scene headings), which
YouTube turns into chapters. YouTube needs at least three chapters of 10 seconds or more: a chapter
that would start too soon after the one before starts a moment into its scene, a scene too short for
that stays in the chapter before, and a video with fewer than three chapters gets none.
`media.lock.json` has an optional `youtube` field for the copy's address.

## Before you publish

- The script is approved and the video passes `validate`.
- The release exists in the source repository.
- You are signed in with `gh auth login`.
