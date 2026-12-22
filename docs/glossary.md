# Glossary

**Consent.** The statement in `voice.consent` that the voice is the user's, or that its owner allowed
its use. MediaForge does not narrate without it.

**Cue.** In a reveal plan, the spoken word after `@` at which a step of the figure appears.

**Descriptor.** The file that describes a source: `mediaforge.yaml`, or a handbook's `book.yaml`.

**Disclosure.** The note that the voice is AI-generated, on every video and episode. It cannot be
turned off.

**Figure scene.** A scene that shows one of the source's Graphviz figures and reveals its parts as
the narration names them.

**`media.lock.json`.** The index of a repository's published videos and audio: links and checksums,
written by `publish`.

**Narration.** The spoken text of a script, generated scene by scene with the voice profile and
checked with Whisper.

**Reference recording.** A clean WAV of the author's own voice that the clone is made from. It never
goes in a repository.

**Scene.** A `## N. Title` section of a script: its bullets say what it shows, its paragraphs what
is said.

**Script.** `video/<folder>/script.md` in a source repository: front matter and scenes.

**Source.** A Git repository that holds video scripts.

**Voice profile.** The settings of the `[voice]` section: engine, reference recording, consent,
language and seed.

**Watermark.** PerTh, the mark Chatterbox puts in every output it generates.

**Word error rate.** How far Whisper's transcript of a scene is from its script; a scene above
`quality.max_wer` is narrated again.
