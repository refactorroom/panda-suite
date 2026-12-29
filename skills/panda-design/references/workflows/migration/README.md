# Reversible MUI to shadcn pilot

Record original and pilot imports, providers, API calls, keyboard trace, permissions and approved screenshots. Isolate both versions at one reversible entry.

| Surface | Pilot check |
| --- | --- |
| Props | Map selected IDs and disabled state. Keep public types |
| Events | One parent callback per action, unchanged payload and network request |
| Portal | Compare dialog container, stacking and dismissal |
| Provider | Original theme outside, semantic variables inside |
| Permission | Same server decision for permitted and denied fixtures |
| Focus | Same trigger return and visible ring after dismissal |

On identical fixture mismatch stop rollout. Call restore(before,current,pilot). Missing pilot (including two arguments) or intervening provider/import edits return conflict. Stop there. Otherwise review proposal, preserve unrelated edits and replay. Verify all consumers before library removal. Data writes persist.
