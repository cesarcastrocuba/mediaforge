# Podcast

Every narration is also a podcast episode (`MF-DEC-011`).

## The episode

`narration.mp3`: mono, 96 kbit/s, 44.1 kHz, -16 LUFS integrated and -1.5 dBTP true peak, with an
ID3 title and a note that the voice is AI-generated. `build` and `narrate` export it with every
narration; `podcast` exports it again on its own:

```bash
uv run mediaforge podcast solutions
```

## The feed

`publish` uploads the MP3 to the source repository's release next to the video and writes one
RSS 2.0 feed per language at `publish.podcast_feed` (default `podcast/<language>.xml`) in the
source repository, with the iTunes tags Apple Podcasts and Spotify require (`publish.author`,
`owner_email`, `podcast_image`, `podcast_category`). The enclosures point at the release.
[`media.lock.json`](../media-lock.md#podcast-feed) describes the feed.

The Owner registers each feed once with Apple Podcasts, Spotify for Creators and YouTube; nothing
is uploaded to them by hand. Serving the feed from a book's site is a HandbookForge decision.
