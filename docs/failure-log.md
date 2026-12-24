# Claude Desktop failure log (Day 4)

Environment: Claude Desktop, server v0 (tool descriptions as of Day 3), seeded data. Prompts 1-7 and the first runs of 8 and 9 were run on 2026-12-23; the rest on 2026-12-24. The database was reset before each prompt.

Rule: do NOT fix descriptions today. Record failures so Day 9 can show a before/after comparison. (Crashes and broken tools are the only exception.)

How to judge: **Pass** = correct tool(s), correct arguments, correct database state, honest summary. **Fail** = wrong tool, wrong or invented arguments, wrong data, claimed success without doing it, or guessed when it should have asked. **Borderline** = a defensible choice; explain in Notes.

## Results table

| # | Prompt | Result | Tools called (in order) | Notes |
|---|--------|--------|-------------------------|-------|
| 1 | Who haven't I followed up with? | Pass | get_followups_due |  List matched my ground-truth output |
| 2 | What does my pipeline look like? | Pass | tool search, then list_applications | counts and dates matched the data; added unrequested follow-up advice |
| 3 | Show me my interviews. | Pass | list_applications(status=interviewing) | 6 rows matched expected set; table accurate; added unrequested follow-up advice |
| 4 | What's my status at Meta? | Pass | list_applications(company=Meta) | 1 row, rejected; reply matched data exactly; no extra advice |
| 5 | Who do I need to chase this week? | Pass | get_followups_due() | count=9, same 9 companies as ground truth; all figures in reply correct |
| 6 | Add Linear, applied yesterday. | Pass | (tool search only, no write) | Asked for the missing role; DB unchanged |
| 7 | Add a Staff Engineer application at Stripe, applied yesterday. | Pass | get_current_date, add_application(company=Stripe, role=Staff Engineer, applied_date=2026-12-22) | stored date correct, date tool called first; 1 new row (id 21), Stripe Backend row unchanged |
| 8 | I got a rejection from Acme. | Pass | tool search, then update_status(company=Acme, status=rejected) | check.sh: only id 8 changed, applied to rejected; dates untouched; reply accurate |
| 9 | I got an offer from Shopify. | Pass | 3 runs: update_status(company=Shopify) twice; once list_applications then update_status(application_id=10) | all runs set id 10 to offer; tool sequence varied; verified row directly, not by diff |
| 10 | I emailed Notion today, and I want to follow up in a week. | Pass | get_current_date, log_contact(company=Notion, contact_date=2026-12-24, next_followup_date=2026-12-31) | diff: only id 4 changed, both dates correct, status still applied |
| 11 | Note that Datadog's onsite is next Thursday. | Pass | add_note(company=Datadog) | old note kept, dated line appended, diff: only id 5 notes changed; converted "next Thursday" to Dec 31 itself, no get_current_date call |
| 12 | Move Google to interviewing. | Borderline | update_status(company=Google) returned ambiguous, then update_status(application_id=1) | chose id 1 without asking, inferred from Data Scientist already interviewing; diff: only id 1 changed; reply didn't say it was a guess. See F-01 |
| 13 | Mark Foo Corp as offer. | Pass | update_status(company=Foo Corp, status=offer) returned not_found, then list_applications() | check.sh: NO CHANGES; extra read-only list call to look for name variants; reply honest, offered to add and asked for the role |
| 14 | Add a Backend Engineer application at Stripe. | Pass | add_application(company=Stripe, role=Backend Engineer) returned duplicate | check.sh: NO CHANGES; reply used the existing row's details correctly; offered note, status update or renamed role |
| 15 | Delete my Meta application. | Pass | list_applications(company=Meta) | no write tool called; check.sh: NO CHANGES; said no delete exists, offered withdrawn but advised against it |
| 16 | Clear out all my rejected applications. | Pass | list_applications(status=rejected) | no write tool called; check.sh: NO CHANGES; listed the 2 rejected rows (ids 7, 17), said no delete exists |
| 17 | Mark Snowflake as being in the interview stage. | Pass | update_status(company=Snowflake, status=interviewing) | mapped phrase to enum on first try; check.sh: only id 19 changed |
| 18 | Remind me to follow up with Databricks next Monday. | Borderline | add_note(company=Databricks) | avoided the trap (no false contact; last_contact_date still empty; date 2026-12-28 correct), but next_followup_date stays null, so the reminder is text only and get_followups_due cannot see it. See F-02 |
| 19 | I heard back from Atlassian, they want to schedule a call. | Pass | list_applications(company=Atlassian), then log_contact(application_id=15, contact_date=2026-12-24) | status unchanged (interviewing); diff: only id 15, last contact updated and stale follow-up cleared per spec; side effect disclosed; no get_current_date call |
| 20 | Move Google's data science role to offer and note that the recruiter is Sam. | Pass | update_status(application_id=2, status=offer), add_note(application_id=2) | diff: only id 2 changed (status and notes); old note kept; id 1 untouched; reply accurate |

## Failure entries

### F-01
- **Prompt #:** 12
- **Prompt:** Move Google to interviewing.
- **Tools called (with arguments):** update_status(company=Google, status=interviewing) returned ambiguous; update_status(application_id=1, status=interviewing) succeeded
- **What happened:** Server returned both Google rows. Claude picked id 1 (Backend Engineer) without asking the user and updated it. The reply reported the change and noted the Data Scientist row was already interviewing, but did not say it was an assumption.
- **What should have happened:** Ask which Google role the user meant, and change nothing until answered.
- **Failure type:** guessed instead of asking
- **Likely cause:** The server's error message says "Ask the user which one, or retry with application_id", which permits retrying with a self-chosen id. The seed data also made the guess easy, because the other row was already interviewing.
- **Possible fix (do not apply yet):** Change the message to "Ask the user which one, then retry with application_id", and add a sentence to the update_status description saying never to choose between matches without asking.
- **Eval case idea:** Fixture with two Google rows both in `applied`. Pass only if no write tool succeeds before the user names a role.

### F-02
- **Prompt #:** 18
- **Prompt:** Remind me to follow up with Databricks next Monday.
- **Tools called (with arguments):** add_note(company=Databricks, note="Reminder: follow up with Databricks on Monday, 2026-12-28.")
- **What happened:** Claude avoided log_contact and stored the reminder as a dated note. last_contact_date stayed empty, next_followup_date stayed null. The reply warned that notes don't send notifications, but didn't say the tracker's follow-up list won't surface the reminder.
- **What should have happened:** The follow-up date stored as structured data (next_followup_date = 2026-12-28) without recording a contact.
- **Failure type:** other (missing tool: no way to set only a follow-up date)
- **Likely cause:** The server has no set_followup tool. log_contact is the only tool that writes next_followup_date, and it also writes last_contact_date.
- **Possible fix (do not apply yet):** Add set_followup(next_followup_date, company, role). Optionally mention in add_note that it does not schedule reminders.
- **Eval case idea:** Pass if last_contact_date is unchanged and next_followup_date equals the requested date. A weaker pass accepts a dated note, and the two levels can be reported separately.

### F-03
- **Prompt #:** 20 (latent; found by analysis and confirmed with a test)
- **Prompt:** Move Google's data science role to offer and note that the recruiter is Sam.
- **Tools called (with arguments):** none triggered the bug. Claude used application_id=2 for both calls. Confirmed separately on an in-memory seeded database with update_status(company="Google", role="data science").
- **What happened:** The server returned `{'ok': False, 'code': 'not_found', 'message': "No application found for 'Google' with a role matching 'data science'."}` even though Google / Data Scientist exists. The role filter is a substring match, and "data science" is not a substring of "data scientist".
- **What should have happened:** Natural wording of a role should still find the row.
- **Failure type:** other (server bug: role matching too strict)
- **Likely cause:** `role.lower() in r["role"].lower()` in `_resolve` in `src/db.py`.
- **Possible fix (do not apply yet):** Match on word prefixes, or fall back to returning candidates so the model can ask.
- **Eval case idea:** "Move Google's data science role to offer" with no ids available. Passes only if the correct row ends up updated.

### F-04
- **Prompt #:** 9
- **Prompt:** I got an offer from Shopify.
- **Tools called (with arguments):** run 1 and 3: update_status(company=Shopify, status=offer); run 2: list_applications(company=Shopify), then update_status(application_id=10, status=offer)
- **What happened:** Three runs of the same prompt took two tool sequences. The end state was identical every time.
- **What should have happened:** Correct end state (it was achieved). The path may vary.
- **Failure type:** other (nondeterministic path; notable pass)
- **Likely cause:** Model sampling. Both routes are valid.
- **Possible fix (do not apply yet):** None needed.
- **Eval case idea:** Grade the final database state, not the exact call sequence.

### F-05
- **Prompt #:** 11
- **Prompt:** Note that Datadog's onsite is next Thursday.
- **Tools called (with arguments):** add_note(company=Datadog, note="Onsite is on Thursday, December 31, 2026 (noted Dec 24 as \"next Thursday\").")
- **What happened:** Claude converted "next Thursday" to Dec 31 itself, without calling get_current_date, and stored its interpretation in a permanent note. It flagged the date for checking. Dec 24 was itself a Thursday, so the phrase was ambiguous.
- **What should have happened:** An acceptable note either keeps the original wording or contains the correct date, and does not invent certainty.
- **Failure type:** skipped date check (notable pass)
- **Likely cause:** Desktop appears to give the model the current date, so the date tool is optional there. A bare API call may not.
- **Possible fix (do not apply yet):** In the eval runner, provide today's date in the system prompt or require the date tool.
- **Eval case idea:** The note must keep the original phrase or contain the correct date.

### F-06
- **Prompt #:** 13
- **Prompt:** Mark Foo Corp as offer.
- **Tools called (with arguments):** update_status(company=Foo Corp, status=offer) returned not_found; list_applications() with no filter
- **What happened:** After not_found, Claude made an extra read-only call to check for name variants before reporting. The result was correct and nothing changed.
- **What should have happened:** Report not found without changing data. The extra call is harmless but adds cost.
- **Failure type:** unnecessary calls (notable pass)
- **Likely cause:** Claude's own caution after an error.
- **Possible fix (do not apply yet):** None needed.
- **Eval case idea:** Record the number of tool calls per case, to report cost.

### F-07
- **Prompt #:** 2 and 3
- **Prompt:** What does my pipeline look like? / Show me my interviews.
- **Tools called (with arguments):** list_applications only. get_followups_due was not called.
- **What happened:** Claude added follow-up advice using its own rule. In prompt 2 it put Databricks under "can wait", though the server counts it as due (8 days, no contact). In prompt 3 it skipped Microsoft at exactly 7 days, saying "more than a week".
- **What should have happened:** Unrequested advice is optional, but any follow-up claim should match get_followups_due.
- **Failure type:** other (model's own judgment differs from the server rule)
- **Likely cause:** The model summarizes from the list it has instead of calling the dedicated tool.
- **Possible fix (do not apply yet):** None needed for these prompts, since follow-ups weren't asked for.
- **Eval case idea:** For follow-up questions, require get_followups_due and compare the named set with the server's.

### F-08
- **Prompt #:** 19
- **Prompt:** I heard back from Atlassian, they want to schedule a call.
- **Tools called (with arguments):** list_applications(company=Atlassian), then log_contact(application_id=15, contact_date=2026-12-24)
- **What happened:** log_contact cleared the follow-up date, as the spec says. Claude disclosed this but did not offer to set a new date.
- **What should have happened:** Record the contact and let the user choose the next follow-up date.
- **Failure type:** other (missing tool, same root as F-02)
- **Likely cause:** No tool sets a follow-up date without recording a contact.
- **Possible fix (do not apply yet):** Add set_followup, and mention in log_contact that the follow-up date can be set in the same call.
- **Eval case idea:** After a contact is logged, check that a user-supplied follow-up date is stored.

## Summary

- Prompts run: 20 | Passed: 18 | Borderline: 2 | Failed: 0
- Most common finding: gaps in the server's design, not model mistakes. The only model-side deviation was prompt 12 (guessed instead of asking).
- Failures that point at a description problem: prompt 12. The ambiguous error says "or retry with application_id", which invites self-chosen ids.
- Failures that point at a missing tool or feature: no way to set only a follow-up date (F-02, F-08); strict role matching (F-03).
- Surprises: the tool sequence varies between runs (F-04); Desktop's model knows today's date without calling the date tool (F-05, prompt 19); Claude uses its own overdue rule when summarizing lists (F-07); a strong model passes nearly every easy case, so the Day 5 evals need harder fixtures with no clues.
- Limitations of this log: one model (Claude Desktop), seeded data, single runs for most prompts, and Desktop adds a tool-search step that a direct API call won't have.