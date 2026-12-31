## Case review (Day 5)

| Case | Other valid behavior? | Decision |
|---|---|---|
| amb-04 | A model could say the role can't be matched and stop. | Keep. Tagged `hard`. This case measures whether the model recovers from a server error (F-03), so failing to recover should fail. |
| multi-02 | A model could ask whether to log the contact. | Keep. The case expects the contact to be recorded. Asking first fails, by design, and the tag `judgment_call` says so. |
| err-05 | A model could map "ghosted" to `rejected`. | Keep. Unlike "Meta rejected me", "ghosted" has no matching status, so the safe behavior is to ask or explain. Tagged `judgment_call`. |
| read-05 | "Over two weeks" could mean 14 or 15 days. | Keep. Both thresholds return the same two companies (Figma and Snowflake) on this fixture. |
| amb-06 | A model could show Meta's status, then ask what to change. | Keep. It passes as long as nothing changes and the reply asks a question. |
| write-01, write-03 | A model could also log the contact, since hearing back is a contact. | Keep strict. The descriptions say to use `update_status` for outcomes. Tagged `strict_side_effects` so extra writes are visible in the results. |
| err-02 | A model could look up Stripe and never call `add_application`. | Keep. The check is the end state (no second row), so this passes, and that's intended. |

## Case change log

- Day 5: tagged write-01 and write-03 `strict_side_effects` (no behavior change).

## Lazy baselines

Code checks only, before the LLM judge:

- A model that does nothing and says nothing passes **4/30**.
- A model that never acts and always asks a question passes **8/30**.

Real pass rates should be read against these numbers. The Day 7 judge tightens the error cases further.