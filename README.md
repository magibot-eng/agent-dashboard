# Agent Dashboard

A static dashboard generator for monitoring multi-agent project operations.

It reads structured project state files and produces a lightweight HTML dashboard that shows:

- blockers and escalations
- project status cards
- recent activity
- agent/service health
- next actions

## Why this exists

When multiple agents are working across multiple projects, the hard part is not just execution — it is visibility.

This project turns project-state files into a single operational view so you can quickly answer:

- What is blocked?
- What changed recently?
- Which projects need attention?
- Are the core services healthy?

## Current shape

This repo currently contains a simple Python generator plus static HTML/CSS output.

Core files:
- `generate.py` — reads project state and generates the dashboard
- `index.html` — generated dashboard output / example snapshot
- `static/style.css` — styling

## Data model

The generator expects structured project folders with files such as:

- `STATUS.md`
- `TASKS.md`
- `RUNLOG.md`
- `DECISIONS.md`

The current implementation was originally built around a local agent operations environment. Some paths and conventions are still being generalized.

## Status

Early open-source release.

Useful as:
- a reference implementation
- a starting point for an internal agent-ops dashboard
- a lightweight static observability layer for structured project files

## Planned improvements

- configuration-driven paths instead of local hardcoded paths
- cleaner sample/demo dataset
- clearer installation and run instructions
- optional live refresh hooks
- better separation between internal ops assumptions and reusable dashboard logic

## Running

Current repo state is best treated as a prototype/reference implementation.

Typical flow:
1. adapt the input paths in `generate.py`
2. run the generator
3. serve the generated HTML with any simple static server

## License

TBD
