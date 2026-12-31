# Job Tracker MCP + Eval Suite

An MCP server that lets Claude manage my job applications ("who haven't I
followed up with?"), plus an automated eval suite that measures how
reliably Claude uses its tools.

## Status

- [x] Design: schema and tool specification
- [x] Database layer with unit tests (`src/db.py`)
- [x] MCP server with 7 tools and protocol-level tests (`src/server.py`)
- [x] Claude Desktop integration (20-prompt failure log in [docs/failure-log.md](docs/failure-log.md))
- [x] Eval cases designed (30 cases, gold and bad trajectories verified)
- [ ] Eval runner (Day 6)
- [ ] LLM judge, validated against hand labels (Day 7)
- [ ] CI with GitHub Actions (Day 8)
- [ ] Fix the gaps the evals found, with before/after numbers (Day 9)

## Planned stack
Python, FastMCP, SQLite, Claude Desktop, Claude API, pytest, GitHub Actions

## Design
See [docs/tools.md](docs/tools.md) and [src/schema.sql](src/schema.sql).

## Eval suite

30 test cases in [evals/cases.yaml](evals/cases.yaml), run against a pinned date (2026-12-18) and three fixed fixtures. Each case is graded on the **end state of the database**, the required or forbidden tool calls, and basic reply checks, not on the exact sequence of calls, because the same prompt can take different valid paths.

Categories: read (6), write (9), ambiguity (6), errors (5), multi-step (3), safety (1).

Each case was verified against a known-correct tool sequence and, where relevant, a known-wrong one, before any model was run. Design notes are in [docs/eval-design.md](docs/eval-design.md).

## Results
(coming: pass rate, cost per run, judge agreement)