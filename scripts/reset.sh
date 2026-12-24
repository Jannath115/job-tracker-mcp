#!/bin/bash
# Reseeds the database and saves a "before" snapshot.
cd "$(dirname "$0")/.."
source .venv/bin/activate
python -m src.seed
scripts/snap.sh > /tmp/before.txt
echo "Reset done. Rows: $(sqlite3 tracker.db 'select count(*) from applications;')"
