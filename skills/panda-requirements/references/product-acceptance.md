# Product acceptance

In the existing handoff bind the requirement ID to the chosen slice,
exclusions, source, owner and approval. Define cohort, window, baseline,
numerator, denominator, target, guardrail and ship/stop rule.

Example in `scripts/conversion.py`. Ship only on complete evidence meeting
both thresholds. Missing telemetry or zero denominator means unknown.
Ask the owner to verify counts. A known guardrail breach always stops shipment.

Keep unresolved scope inline and pending. Reuse the approved record. Require acceptance and
separate write permission for its exact preview. Preserve prior scope
until a replacement is approved.
