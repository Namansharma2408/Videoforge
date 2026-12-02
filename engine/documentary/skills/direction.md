# Direction skill

## Inputs
Screenplay beats and palette intent.

## Outputs
Style bible and storyboard shots with story function, action/end state, framing, lens intent, camera move, composition, light, continuity, engine, asset IDs, transition and sound cue.

## Activation
Load for every storyboard or visual revision. Resolve a shot-family recipe only when relevant to the scene.

## Production rules
One dominant move per shot; movement has an end state and story purpose. Establish object continuity, palette semantics, light direction and negative-space needs. Specify observable staging, not adjective piles.

## Examples
Bad: “cinematic dramatic camera, 8K.” Good: “slow macro push stops at die edge; warm rim separates the ceramic from black.”

## Quality checks
Shot has a story function; adjacent shots vary scale/purpose; continuity and safe margins persist; transition is motivated.

## Failure handling
If a renderer cannot execute a move, choose a supported move and record the compromise. Do not claim a recipe is rendered when it is only planned.

## Contract and references
storyboard.json / docs/documentary-shot-library.md. Native rules are independently written for VideoForge; comparative upstream reference notes and pinned commits are in [cinematic-references.md](../../../docs/cinematic-references.md).
