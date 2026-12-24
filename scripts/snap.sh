#!/bin/bash
# Prints every application as one line, with notes flattened.
DB="$(dirname "$0")/../tracker.db"
sqlite3 -header -separator ' | ' "$DB" "select id, company, role, status, applied_date, last_contact_date, next_followup_date, replace(notes, char(10), ' // ') as notes from applications order by id;"
