# Contextual vocabulary

Use the existing glossary. Offer docs/glossary.md only with document authorization.
One row per context and stable ID. Record unknown translations or ownership as unknown.

| ID | Bounded context | Owner | English | ไทย | Avoid (locale) | Definition | Source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ORD | Commerce | unknown | Order | คำสั่งซื้อ | request (en) | Purchase awaiting fulfillment | Example |

Compare touched names only within the applicable context. Report the conflicting use,
row and compatibility effect. Keep an external API spelling with an explicit mapping.
Unsettled meanings block the affected interface only. Never create a glossary by default.
