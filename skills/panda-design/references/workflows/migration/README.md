# Reversible MUI to shadcn pilot

Record the current imports, provider boundaries, API calls, keyboard trace, authorization responses and approved screenshots. Keep both implementations available only inside the scoped migration. Use one reversible entry point.

| Surface | Pilot check |
| --- | --- |
| Props | Translate selected IDs and disabled state without changing public types |
| Events | One parent callback per action, unchanged payload and network request |
| Portal | Compare dialog container, stacking and dismissal |
| Provider | Keep original theme outside the pilot, scope semantic variables inside |
| Permission | Same server decision for permitted and denied fixtures |
| Focus | Same trigger return and visible ring after dismissal |

Compare identical fixtures. On any mismatch stop expansion and restore only owned imports and provider changes after checking intervening edits. Repeat the original trace. Preserve unrelated updates. Do not remove the old library until all consumers are verified. A provider reversal cannot undo data writes.
