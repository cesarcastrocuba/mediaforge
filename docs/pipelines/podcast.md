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

## The cover

Unless `publish.podcast_image` names a cover of your own, `publish` draws one at
`publish.podcast_cover` (default `podcast/cover.png`) in the source repository with DesignForge
(`designforge.social.podcast_cover`): a 3000 x 3000 square in the brand's theme with the source's title, `brand.series` above it,
`publish.podcast_subtitle` under it and `publish.author` at the foot (each left out when empty). The feed points podcast apps at that file on the repository's default
branch (`https://raw.githubusercontent.com/<owner>/<name>/HEAD/podcast/cover.png`), so commit it with
the feed. Spotify sends its ownership code to `publish.owner_email`, which the feed shows publicly.
[`media.lock.json`](../media-lock.md#podcast-feed) describes the feed.

The Owner registers each feed once with Apple Podcasts, Spotify for Creators and YouTube; nothing
is uploaded to them by hand ([Publish](../guides/publish.md#4-spotify-and-other-podcast-apps)). Serving the feed from a book's site is a HandbookForge decision.
