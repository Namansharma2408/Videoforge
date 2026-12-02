# Sound skill

## Inputs
Timeline, semantic events, licensed/generated sound assets.

## Outputs
Independent stems and cues: source/license, event mapping, gain/pan/cooldown, fades, mix/master metrics and report.

## Activation
Load when score, ambience, foley, sonification or final mix is requested.

## Production rules
Sound follows story arc and meaningful visible events. Use silence and restrained sonification; duck under speech; keep all assets traceable and stems separate.

## Examples
Bad: a loud click on every moving dot. Good: one quiet pulse per completed task wave, capped by event-density rules.

## Quality checks
No unresolved rights, duplicate IDs, clipping, unintelligible speech, excessive event density or unmeasured encoded loudness.

## Failure handling
Rights ambiguity blocks final; missing stems or mismatch produces per-stem QC failure, not a guessed mix.

## Contract and references
audio_manifest.json / event schema / mix report. Native rules are independently written for VideoForge; comparative upstream reference notes and pinned commits are in [cinematic-references.md](../../../docs/cinematic-references.md).
