# `media.lock.json`

The index of a repository's published videos and audio (`MF-DEC-012`), the counterpart of
`xrefs.lock.json`. `mediaforge publish` writes it at the root of the book (or DocForge)
repository; HandbookForge and DocForge read it to show the video and audio buttons on the page a
video covers, and show nothing where there is no entry. It holds links and checksums only: the
files stay in the repository's GitHub release (`MF-DEC-008`).

```json
{
  "schema": "mediaforge.media-lock/1",
  "videos": [
    {
      "id": "en/overview",
      "subject": {"kind": "overview"},
      "language": "en",
      "title": "Solutions Architecture Handbook: overview",
      "seconds": 120.3,
      "files": {
        "mp4": "https://github.com/OWNER/REPO/releases/download/TAG/en-overview.mp4",
        "poster": "https://github.com/OWNER/REPO/releases/download/TAG/en-overview.jpg",
        "vtt": "https://github.com/OWNER/REPO/releases/download/TAG/en-overview.vtt",
        "mp3": "https://github.com/OWNER/REPO/releases/download/TAG/en-overview.mp3"
      },
      "sha256": {"mp4": "…", "poster": "…", "vtt": "…", "mp3": "…"},
      "script_commit": "40-character commit of video/overview/script.md",
      "bytes": {"mp4": 5242880, "poster": 120000, "vtt": 9000, "mp3": 1400000},
      "published": "2026-12-20T10:00:00+00:00",
      "youtube": "https://www.youtube.com/watch?v=…"
    }
  ],
  "links": {
    "feed": "https://raw.githubusercontent.com/OWNER/REPO/HEAD/podcast/en.xml",
    "spotify": "https://open.spotify.com/show/…"
  }
}
```

| Field | Meaning |
| --- | --- |
| `id` | `<language>/<folder under video/>`: `en/overview`, `en/ch03-quality-attributes`, `en/cases/bank-onboarding` |
| `subject` | `kind`: `overview`, `chapter`, `appendix`, `topic`, `case` or `document`; `source`: the file a chapter, appendix or topic covers; `companion`: the slug of a case or document in `xrefs.lock.json` |
| `language`, `title`, `seconds` | From the script and its narration |
| `files` | `https` release URLs of `mp4`, `poster`, `vtt` and `mp3`; a video has at least an MP4 or an MP3 |
| `sha256` | The SHA-256 of each file listed |
| `script_commit` | The commit of the approved script the files were made from |
| `bytes` | The size of each file, for the podcast feed's enclosures |
| `published` | When `publish` uploaded the files (ISO 8601, UTC) |
| `youtube` | Optional: the YouTube copy, once uploaded |

`links` is optional: where else the repository's audio and video can be followed, shown beside the
overview (HandbookForge `HF-DEC-021`). `feed` is the podcast feed of the repository's language,
set by `publish`; `spotify`, `apple` (Apple Podcasts) and `youtube` (the playlist) exist only once
the owner has registered the feed or made the playlist public, so they are set with
`mediaforge links`. HandbookForge links a video's own `youtube` address only when `links.youtube` is
set, because uploads start private. Every link is an `https` address.

`publish` also copies each video's captions next to its script, `video/<folder>/captions.vtt`: a
site shows captions only from its own address, and release downloads send no CORS headers.

Entries are sorted by `id`; publishing a video again replaces its entry. A reader ignores fields
it does not know, and a new `schema` version means a breaking change.

## Podcast feed

`publish` also writes the RSS 2.0 feed of each language (`MF-DEC-011`) to `publish.podcast_feed`
(default `podcast/<language>.xml`) in the same repository: one episode per video with an MP3,
enclosures pointing at the release, titles and descriptions from the templates of `MF-DEC-019`
(with `itunes:episode`, `itunes:episodeType` and `itunes:type`), and the iTunes tags of
`[publish]` (`author`, `owner_email`, `podcast_image`, `podcast_category`), and the cover `publish`
draws next to it (`publish.podcast_cover`) unless `podcast_image` is set. Serving it from the
book's site is part of the HandbookForge decision.
