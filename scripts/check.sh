#!/bin/bash
# Saves an "after" snapshot and shows what changed (< before, > after).
cd "$(dirname "$0")/.."
scripts/snap.sh > /tmp/after.txt
diff /tmp/before.txt /tmp/after.txt && echo "NO CHANGES"
