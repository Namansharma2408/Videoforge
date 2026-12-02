# Research skill

## Inputs
Topic brief, source links, and claims.

## Outputs
Validated research artifact with source locators, access dates, uncertainty, claim IDs, and provenance records.

## Activation
Research and review only. Load whenever claims or historical/context footage are introduced.

## Production rules
Prefer papers, specifications, official documentation, primary records, then reputable secondary sources. Preserve excerpts/locators; label inference and disagreement. Never invent a citation.

## Examples
Bad: “GPUs are 100× faster” with no benchmark. Good: “This model schedules N equal tasks in ceil(N/workers) waves; it does not predict device speedup.”

## Quality checks
Every factual line resolves to a source; disputed and unsupported claims stay flagged.

## Failure handling
If evidence is missing or conflicts, downgrade confidence, request review, or remove the claim. Never silently promote a source.

## Contract and references
DocumentarySpec.claims / Source and source_license_manifest.json. Native rules are independently written for VideoForge; comparative upstream reference notes and pinned commits are in [cinematic-references.md](../../../docs/cinematic-references.md).
