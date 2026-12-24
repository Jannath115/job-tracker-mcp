# Job Tracker MCP + Eval Suite

An MCP server that lets Claude manage my job applications ("who haven't I
followed up with?"), plus an automated eval suite that measures how
reliably Claude uses its tools.

## Status
- [x] Design: schema and tool specification
- [x] Database layer with unit tests (`src/db.py`)
- [x] MCP server with 7 tools and protocol-level tests (`src/server.py`)
- [x] Claude Desktop integration (20-prompt failure log in docs/failure-log.md)
- [ ] Eval suite (30 cases, code graders, LLM judge)
- [ ] CI with GitHub Actions
Helper scripts for manual testing: `scripts/reset.sh` (reseed and snapshot), `scripts/check.sh` (diff against the snapshot), `scripts/show.sh` (print rows).

## Planned stack
Python, FastMCP, SQLite, Claude Desktop, Claude API, pytest, GitHub Actions

## Design
See [docs/tools.md](docs/tools.md) and [src/schema.sql](src/schema.sql).

## Results
(coming: pass rate, cost per run, judge agreement)