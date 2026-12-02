# Asset Presentation skill

## Inputs
Shot plan and local asset registry.

## Outputs
Asset presentation record: asset IDs, visible role, provenance, framing, motion, grade, continuity anchors, reconstruction label, and rights status.

## Activation
Load when footage, generated reconstructions, typography, props, charts, fonts, or 3D models appear.

## Production rules
Present one hero subject at a time; prioritize readable texture and silhouette over clutter. Keep generated reconstructions visibly identified. Check rights separately from factual evidence.

## Examples
Bad: anonymous stock data-center footage presented as the cited facility. Good: licensed generic rack footage described as illustrative context.

## Quality checks
Required assets exist; hash/provenance/license are recorded; placeholders are blocked from final; no misleading archival treatment.

## Failure handling
On missing rights or files, keep a marked draft placeholder or fail final validation. Never scrape or substitute silently.

## Contract and references
source_license_manifest.json / asset registry contract. Native rules are independently written for VideoForge; comparative upstream reference notes and pinned commits are in [cinematic-references.md](../../../docs/cinematic-references.md).
