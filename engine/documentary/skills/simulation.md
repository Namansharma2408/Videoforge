# Simulation skill

## Inputs
Simulation parameters and claimed mechanism.

## Outputs
Deterministic simulation plan, seed, inputs, fixed-step rule, output measurements, event IDs/timestamps, invariants, and simplifications.

## Activation
Load whenever an animated technical mechanism or chart is presented as evidence.

## Production rules
Model the mechanism in code; use seeded randomness and fixed steps; derive visuals and sound events from the same state. Keep display state separate from simulation state. Label simplifications.

## Examples
Bad: decorative moving dots labeled “GPU speed.” Good: 64 jobs assigned without duplication; wave count computed from tasks and workers.

## Quality checks
Repeatable state/frame checks; numerical reference agrees; event IDs deduplicate; claims do not exceed model scope.

## Failure handling
If the real system cannot be modeled faithfully, reduce the claim and visibly label the simulation as a simplified illustration.

## Contract and references
simulation contract / renderer event schema / verified_values.json. Native rules are independently written for VideoForge; comparative upstream reference notes and pinned commits are in [cinematic-references.md](../../../docs/cinematic-references.md).
