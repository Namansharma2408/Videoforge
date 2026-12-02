# Quality skill

## Inputs
Preview, manifests, technical metrics, and human review notes.

## Outputs
Per-shot QC findings with frame/time evidence, rubric dimensions, hard failures, repair targets, and approval state.

## Activation
Load before every preview review, rerender selection and export.

## Production rules
Machine checks establish technical validity; contact sheets and playback establish editorial quality. Scores are advisory; human approval is separate.

## Examples
Bad: “looks cinematic” and pass. Good: “frame 123: die crop cuts through hero edge; reframe and recheck continuity.”

## Quality checks
Schema, sources, assets, simulation, frame count, black/frozen frames, clipping, loudness, sync, captions, text readability, repetition and narrative payoff.

## Failure handling
Fail closed on hard gates. Identify affected shots and downstream artifacts, cap retries, and escalate unresolved issues.

## Contract and references
qc_report.json / per-shot render manifest / preview approval record. Native rules are independently written for VideoForge; comparative upstream reference notes and pinned commits are in [cinematic-references.md](../../../docs/cinematic-references.md).
