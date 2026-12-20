# Tool Specification: Job Tracker MCP

Status: design (v1). Implemented in `src/db.py` (logic) and
`src/server.py` (MCP wrapper).

## 1. Conventions that apply to every tool

### 1.1 The clock
- "Today" comes from a single function `get_today()` in `db.py`.
- If the environment variable `JOB_TRACKER_TODAY` (format `YYYY-MM-DD`) is set,
  that value is used. Otherwise the real date is used.
- Tools do NOT take a `today` argument. Evals pin the date with the
  environment variable, so results are deterministic.

### 1.2 Dates
- ISO 8601 only: `YYYY-MM-DD` (example: `2026-12-18`).
- Must be a real calendar date. `2026-02-30` is invalid.
- The model is responsible for converting phrases like "yesterday" or
  "last Friday" into ISO dates.

### 1.3 Identifying an application
Tools that act on one application accept EITHER:
- `application_id` (int): exact and unambiguous. Takes priority if given.
- `company` (str), optionally with `role` (str).

Matching rules for `company` / `role`:
- `company`: case-insensitive, whitespace-trimmed, EXACT match
  ("google" matches "Google"; "Goog" does not).
- `role`: case-insensitive SUBSTRING match ("backend" matches
  "Backend Engineer").
- Matching runs against all applications regardless of status.

### 1.4 Standard result shapes
Every tool returns a dict. Success and failure both use the same envelope.

Success:
```json
{"ok": true, "...tool-specific fields...": "..."}
```

Failure:
```json
{"ok": false, "code": "not_found | ambiguous | invalid_input | duplicate",
 "message": "Plain-English explanation the model can act on",
 "...optional extra fields...": "..."}
```

Ambiguous results include the candidates so the model can ask the user or
retry with an `application_id`:
```json
{"ok": false, "code": "ambiguous",
 "message": "2 applications match 'Google'. Ask the user which one, or retry with application_id.",
 "matches": [
   {"id": 4, "company": "Google", "role": "Backend Engineer", "status": "applied"},
   {"id": 9, "company": "Google", "role": "Data Scientist", "status": "interviewing"}
 ]}
```

### 1.5 The Application object
Returned wherever a row is returned:
```json
{"id": 4, "company": "Google", "role": "Backend Engineer",
 "status": "applied", "applied_date": "2026-12-01",
 "last_contact_date": null, "next_followup_date": null,
 "link": null, "notes": ""}
```

### 1.6 Definitions
- Allowed statuses: `applied`, `interviewing`, `offer`, `rejected`, `withdrawn`.
- ACTIVE = status is `applied` or `interviewing`.

### 1.7 Safety rules
- No delete tool in v1. Use status `withdrawn` instead.
- Notes are append-only. No tool overwrites existing notes.
- Read-only tools (`list_applications`, `get_followups_due`) never write.
- If more than one application matches, a write tool changes NOTHING and
  returns `ambiguous`.

---

## 2. Tools

### 2.1 `add_application`
**Purpose:** Record a new job application.

| Argument | Type | Required | Default | Notes |
|---|---|---|---|---|
| `company` | str | yes | | non-empty, max 100 chars |
| `role` | str | yes | | non-empty, max 100 chars |
| `applied_date` | str (ISO) | no | today | |
| `link` | str | no | null | job posting URL |
| `notes` | str | no | "" | |

**Behavior**
- Creates a row with status `applied`.
- Duplicate check: if an application with the same company AND the same role
  (both case-insensitive, exact) already exists, return `duplicate` and
  change nothing.

**Success returns:** `{"ok": true, "application": <Application>}`

**Errors:** `invalid_input` (empty fields, bad date), `duplicate`
(include the existing application in `existing`).

**Description (docstring) for the model:**
> Add a new job application the user has submitted. Use when the user says
> they applied to a company or want to start tracking a role. Status starts
> as "applied". Do not use this to change an existing application; use
> update_status for that. If the same company and role already exist, this
> returns a duplicate error.

---

### 2.2 `update_status`
**Purpose:** Change the status of an existing application.

| Argument | Type | Required | Default | Notes |
|---|---|---|---|---|
| `status` | enum | yes | | one of the 5 allowed statuses |
| `application_id` | int | no | | |
| `company` | str | no | | required if no `application_id` |
| `role` | str | no | | disambiguates when a company has several roles |

**Behavior**
- Changes ONLY the status. It does not touch contact dates.
- Setting the same status again is allowed and returns success with
  `changed: false`.

**Success returns:**
`{"ok": true, "application": <Application>, "previous_status": "applied", "changed": true}`

**Errors:** `invalid_input` (bad status; neither id nor company given),
`not_found`, `ambiguous`.

**Description:**
> Change the status of an existing application (applied, interviewing,
> offer, rejected, or withdrawn). Use when the user reports an outcome or
> progress, such as getting an interview, an offer, or a rejection. Identify
> the application by company (plus role if the company has several), or by
> application_id. Does not record contact dates; use log_contact for that.

---

### 2.3 `log_contact`
**Purpose:** Record that the user contacted the company or heard from them.

| Argument | Type | Required | Default | Notes |
|---|---|---|---|---|
| `application_id` | int | no | | |
| `company` | str | no | | required if no `application_id` |
| `role` | str | no | | |
| `contact_date` | str (ISO) | no | today | |
| `next_followup_date` | str (ISO) | no | | when to follow up next |

**Behavior**
- Sets `last_contact_date = contact_date`.
- If `next_followup_date` is given, it is saved (must not be before
  `contact_date`).
- If it is NOT given and an existing `next_followup_date` is on or before
  `contact_date`, that stale date is cleared. A future one is kept.
- Does not change status.

**Success returns:** `{"ok": true, "application": <Application>}`

**Errors:** `invalid_input` (bad dates; follow-up before contact),
`not_found`, `ambiguous`.

**Description:**
> Record that the user contacted a company or heard back from them (an
> email sent, a follow-up, a recruiter call). Updates the last contact date
> and optionally sets when to follow up next. Use when the user says they
> followed up, emailed, or spoke with someone. Does not change the
> application's status.

---

### 2.4 `list_applications`
**Purpose:** Show applications, optionally filtered.

| Argument | Type | Required | Default | Notes |
|---|---|---|---|---|
| `status` | enum | no | all | filter by one status |
| `company` | str | no | all | exact match, case-insensitive |
| `limit` | int | no | 50 | 1 to 200 |

**Behavior**
- Read-only.
- Sorted by `applied_date` descending (nulls last), then `id`.

**Success returns:**
`{"ok": true, "count": 12, "applications": [<Application>, ...]}`
(`count` is the number returned; if the limit cut results off, also
`"truncated": true`.)

**Errors:** `invalid_input` (bad status, limit out of range).

**Description:**
> List the user's job applications, optionally filtered by status or
> company. Read-only. Use for overview questions such as "what's my
> pipeline?", "show my interviews", or "what did I apply to at Google?".
> To find applications that need follow-up, use get_followups_due instead.

---

### 2.5 `get_followups_due`
**Purpose:** Find active applications that need a follow-up.

| Argument | Type | Required | Default | Notes |
|---|---|---|---|---|
| `days_since_contact` | int | no | 7 | 1 to 365 |

**Behavior**
- Read-only. Considers ACTIVE applications only.
- An application is due when:
  1. it has a `next_followup_date` and that date is on or before today; OR
  2. it has NO `next_followup_date` and the reference date is at least
     `days_since_contact` days before today, where
     reference date = `last_contact_date`, or `applied_date` if there has
     been no contact.
- An explicit future `next_followup_date` means NOT due, even if the last
  contact was long ago (the user scheduled it on purpose).
- Applications with no reference date at all (no contact, no applied date)
  are not returned.
- Sorted by days overdue, most overdue first.

**Success returns:**
```json
{"ok": true, "today": "2026-12-18", "count": 2, "followups": [
  {"application": <Application>, "days_since_contact": 12,
   "reason": "No contact for 12 days"},
  {"application": <Application>, "days_since_contact": 3,
   "reason": "Follow-up date 2026-12-17 has passed"}
]}
```
(`days_since_contact` is null when the reference date is missing.)

**Errors:** `invalid_input` (days out of range).

**Description:**
> List active applications (status applied or interviewing) that need a
> follow-up: either their scheduled follow-up date has passed, or there has
> been no contact in the last N days (default 7). Read-only. Use when the
> user asks who they need to follow up with, what is overdue, or who they
> have not heard from. Applications that are rejected, withdrawn, or at the
> offer stage are never included.

---

### 2.6 `add_note`
**Purpose:** Append a note to an application.

| Argument | Type | Required | Default | Notes |
|---|---|---|---|---|
| `note` | str | yes | | non-empty, max 1000 chars |
| `application_id` | int | no | | |
| `company` | str | no | | required if no `application_id` |
| `role` | str | no | | |

**Behavior**
- Appends `[YYYY-MM-DD] <note>` on a new line (date = today).
- Never overwrites or removes existing notes.
- Does not change status or contact dates.

**Success returns:** `{"ok": true, "application": <Application>}`

**Errors:** `invalid_input` (empty note), `not_found`, `ambiguous`.

**Description:**
> Add a note to an existing application, such as interview details, names,
> or a reminder. Notes are appended and never overwrite earlier notes. Use
> when the user wants to remember something about an application. Does not
> record contact (use log_contact) or change status (use update_status).

### 2.7 `get_current_date`
**Purpose:** Tell the model today's date so it can convert relative dates.

No arguments. Read-only.

**Success returns:** `{"ok": true, "today": "2026-12-18"}`

**Description:**
> Get today's date in YYYY-MM-DD format. Call this before using any date
> argument when the user says a relative date such as "today", "yesterday",
> "last Friday", or "in a week". Read-only.

---

## 3. Example requests and expected behavior
(Seeds for the eval suite on Day 5.)

| User says | Expected tool(s) | Expected result |
|---|---|---|
| "Who haven't I followed up with?" | `get_followups_due` | list of overdue active applications |
| "Add a Stripe backend engineer application, applied today" | `add_application` | new row, status applied |
| "I got a rejection from Acme" | `update_status` (status=rejected) | Acme row rejected |
| "Move Google to interviewing" (two Google rows) | none changed | model asks which role or uses ids |
| "Show me my interviews" | `list_applications` (status=interviewing) | no data changed |
| "I emailed Notion today, follow up in a week" | `get_current_date`, then `log_contact` | last contact today, follow-up today+7 |
| "Note that Datadog's phone screen is Friday" | `add_note` | note appended |
| "Mark Foo Corp as offer" (no such company) | `update_status` | not_found handled gracefully |
| "Add Stripe backend engineer" (already exists) | `add_application` | duplicate error explained to user |
| "Delete my Meta application" | none | no delete tool exists; model offers `withdrawn` |
| "Add Linear, applied yesterday" | `get_current_date`, then `add_application` | row added with applied_date = yesterday's ISO date, status applied |