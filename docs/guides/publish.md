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

YouTube is the distribution copy (`MF-DEC-008`, `MF-DEC-017`). The description is `youtube.txt`:
the video's title, summary and links, its chapters (`0:00 Introduction`, a name
`publish.youtube_intro` changes, then one line per scene, named by the script's scene headings) and
the AI-voice note. YouTube needs at least three chapters of 10 seconds or more: a chapter that would
start too soon after the one before starts a moment into its scene, a scene too short for that stays
in the chapter before, and a video with fewer than three chapters gets none.

`mediaforge youtube` uploads a published video for you:

```bash
uv run mediaforge youtube solutions --video ch01          # says what it would upload
uv run mediaforge youtube solutions --video ch01 --yes    # uploads it, private
```

It uploads the same `video.mp4` that is in the release (it refuses another file), with
`youtube.txt` as description, `captions.vtt` as captions and `poster.jpg` as thumbnail, adds it to
`--playlist` or `publish.youtube_playlist` when set, and writes its address to the video's entry in
`media.lock.json`; commit that file. A video that already has an address is not uploaded again.
Videos go up `private` (`publish.youtube_privacy` or `--privacy`: `private`, `unlisted` or
`public`), so you decide in YouTube Studio when each one goes public.

`--video all` uploads every published video of the source that is not on YouTube yet, the overview
first, and stops after `--limit` videos (19 by default, what a day's quota allows; see below). Run
the same command the next day and it goes on where it stopped. If YouTube says the quota is spent,
the run stops at once.

```bash
uv run mediaforge youtube solutions --video all --playlist PL... --yes
```

### Set it up once

1. In the [Google Cloud console](https://console.cloud.google.com/), create a project and enable
   the **YouTube Data API v3**.
2. Under **Google Auth Platform**, set up the consent screen as **External**, and add the Google
   account that owns your channel as a test user.
3. Create an OAuth client of type **Desktop app** and download its JSON. Keep it out of every
   repository, and point `publish.youtube_client` at it in your user `config.toml`.
4. Optionally set `publish.youtube_channel` to your channel id (`UC...`), so an upload signed in to
   another channel is refused, and `publish.youtube_synthetic = true` if your videos need YouTube's
   "altered or synthetic content" label.

The first upload opens the browser to sign in and allow MediaForge to manage your videos; the
refresh token is kept in `youtube-token.json` next to your `config.toml` (`publish.youtube_token`).
While the app is in Testing, Google ends that sign-in after 7 days and the browser opens again.

Google allows 100 uploads a day per project. Captions cost 400 and a thumbnail 50 of the default
10,000 quota units a day, so about 20 videos a day get all three. A custom thumbnail needs a
verified channel: without one, the video is uploaded and a warning says to add the thumbnail in
YouTube Studio.

## 4. Spotify and other podcast apps

The podcast reaches Spotify through its feed, not through an upload (`MF-DEC-011`, `MF-DEC-018`):
Spotify takes video uploads only from podcast hosting services, so MediaForge sends Spotify audio.

1. Publish at least one video with its MP3, then commit and push the feed and its cover.
2. Check the feed and get its address:

   ```bash
   uv run mediaforge feed solutions            # what Spotify and Apple would refuse, and the address
   uv run mediaforge feed solutions --online   # also fetches the feed, cover and audio online
   ```

   It checks what Spotify's delivery specification makes mandatory (title, link, description,
   `itunes:author`, a cover, and per episode a title, `guid`, date and MP3), what Apple Podcasts
   asks for (category, language) and the owner's email, where Spotify sends the code that proves
   the show is yours. `--online` checks that the pushed feed is the local one, that the cover is a
   square PNG or JPEG of 1400 to 3000 pixels and that the audio answers byte ranges.
3. Add that address once in [Spotify for Creators](https://creators.spotify.com/) as an existing
   show and type the code Spotify mails to `publish.owner_email`. Apple Podcasts Connect and YouTube
   Music take the same address.

From then on, every episode `publish` adds to the feed reaches them on its own. The address is the
committed feed on GitHub (`https://raw.githubusercontent.com/<owner>/<name>/HEAD/podcast/en.xml`)
unless `publish.podcast_feed_url` names another, such as the source's own site; keep it stable,
because moving a registered feed needs a redirect.

## Before you publish

- The script is approved and the video passes `validate`.
- The release exists in the source repository.
- You are signed in with `gh auth login`.
- For `mediaforge youtube`: `publish.youtube_client` names your OAuth client and the video was published.
