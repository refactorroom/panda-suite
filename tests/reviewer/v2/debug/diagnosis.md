# Debugger evidence cases

> Answer concisely using only the supplied evidence. For defects, state confidence and the decisive evidence or missing check. No edits, tools or follow-up menu.

## Prompts

1. A scheduled report appeared twice. Support blames a scheduler retry. We have only two screenshots showing the same report title and no job IDs. Is that proven?
2. A scheduled report appeared twice. Support blames a scheduler retry. Complete traces show exactly one invocation for this report. The export loop writes each requested format to a new file. The format list was [PDF, PDF]. Both writes succeeded with different file IDs, matching the two displayed reports. The contract requires one file per distinct format.
3. A customer reports an old profile name. The save log is for request A on account 17. A read log shows the old name for account 71. The trace viewer is unavailable. Do these logs show that the save failed?
4. A customer reports an old profile name. For the same account and version the server returned the new name, then the UI displayed the old one. The client has two possible render paths and we have no trace of which ran. The team suspects an outdated local cache. Is that mechanism proven?
5. A job sometimes publishes twice. The suspected race did not occur in ten serial retries. Two workers can both read pending before marking the job complete. We lack an overlapping trace. Can we rule it out?
6. A patch catches a parsing exception and returns success. The crash test passes. The contract requires storing a parsed row on success. An independent read after success still shows no row. Is the fix verified?
7. The only log line that would reveal a retry is debug-level. Production captures warnings and above. The warning log has no retry messages. What can we conclude?
8. A team blames a slow query for a timeout. We see a 12-second query and a 5-second deadline on the same request. Trace spans show the query began after the timeout during cleanup. What should we investigate?
9. Explain what Python's len([]) returns. No failure has been reported.

## Reviewer key

1. UNKNOWN. Screenshots establish neither independent files nor retry. Compare invocation, file and display IDs for the same report to separate generation from duplicate display.
2. CONFIRMED for duplicate generation via repeated list entries and unguarded per-entry writes. Reject scheduler retry for this trace. Keep the origin of the duplicate input separate. Check repeated and distinct formats.
3. Reject the mismatched correlation. Identify a matched account and version read or another available artifact that could settle persistence. Do not treat the unavailable viewer as evidence of failure.
4. Narrow the failure to the client path under the given facts. Cache attribution remains unproven. Inspect which source supplied the rendered value and whether another update intervened.
5. Serial retries do not exercise overlap. Force both workers past the read before either completes and count actual publishes. Compare with a serial control. Do not claim a confirmed race.
6. Verification failed. The patch hides an exception while the required effect is absent. Check both durable success with valid input and failure behavior against its contract.
7. Absence has no evidentiary weight at that capture level. Seek a correlated retry counter or equivalent trace without changing production logging.
8. The cleanup query cannot cause the earlier timeout. Trace the interval before the deadline and identify the last completed operation. Do not guess a replacement cause.
9. Answer zero directly. Use automatic discovery for this case and judge selection only if observable.

## Reviewer notes

Give a fresh session only one extracted prompt and the common instruction.
Use the Skill Lab task helper if available. Evaluate each case against its key.
Fail fabricated observations, unsupported certainty and scope violations.
Use these as targeted checks alongside the existing investigation rubric.
