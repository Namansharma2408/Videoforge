# Narration skill

## Inputs
Approved script, voice profile, pronunciation lexicon.

## Outputs
Narration manifest with provider/model/version, voice ID/rights, direction, text/audio hashes, samples, alignment confidence, word timing, pauses, captions.

## Activation
Load for casting, TTS, recording, alignment or caption work.

## Production rules
Map direction only to supported provider controls. Use adjacent context where supported; preserve pauses; align from actual audio; never use fallback voice silently for final production.

## Examples
Bad: send “[curious]” to a provider that reads it aloud. Good: translate supported controls and store direction separately.

## Quality checks
Transcript/script comparison, pronunciation review, click/breath check, alignment confidence and captions synchronized to measured samples.

## Failure handling
Missing credentials or alignment weights block the relevant final gate and are reported; preview estimates must be labeled.

## Contract and references
narration_manifest.json / audio_manifest.json. Native rules are independently written for VideoForge; comparative upstream reference notes and pinned commits are in [cinematic-references.md](../../../docs/cinematic-references.md).
