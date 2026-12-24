#!/bin/bash
# Usage: scripts/show.sh Acme     (one company)
#        scripts/show.sh          (everything)
DB="$(dirname "$0")/../tracker.db"
COLS="id, company, role, status, applied_date, last_contact_date, next_followup_date"
if [ -n "$1" ]; then
  sqlite3 -header -column "$DB" "select $COLS from applications where lower(company)=lower('$1');"
else
  sqlite3 -header -column "$DB" "select $COLS from applications order by id;"
fi
