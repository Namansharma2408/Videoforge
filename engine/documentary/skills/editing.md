# Editing skill

## Inputs
Resolved timeline, shot manifests, narration and stems.

## Outputs
Edit plan and compiled frame/sample timeline with transitions, handles, overlays, A/V offsets, chapter/caption markers and export settings.

## Activation
Load after shot planning and narration alignment, before rendering, compositing, or selective rerender.

## Production rules
Quantize each cut once to integer frames; use actual narration samples; transitions need handles; preserve intentional gaps and J/L cuts; render approved previews first.

## Examples
Bad: sum floating-point clip seconds and hope audio stays aligned. Good: compile exact start/end frames and sample offsets once.

## Quality checks
No accidental gaps/overlaps, lost frames, drift, missing handles or unintentional black; selective rerender follows dependency hashes.

## Failure handling
If a source clip lacks handles or a renderer cannot match frame rate, use explicit retiming/padding and report it.

## Contract and references
timeline.json / render_manifest.json. Native rules are independently written for VideoForge; comparative upstream reference notes and pinned commits are in [cinematic-references.md](../../../docs/cinematic-references.md).
