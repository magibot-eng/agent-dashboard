# Agent Dashboard — Project Spec

## What It Is

A lightweight web dashboard for visualizing multi-agent project operations from structured project-state files.

**Goal:** give an operator a clear at-a-glance view of what ran recently, what is blocked, what changed, and what needs attention — without digging through logs.

---

## Sections

### 1. Blockers + Escalations
- blocked tasks across projects
- each card shows: project, task, owner, age, and wait/error condition
- escalations highlighted clearly
- if no blockers: "All clear"

### 2. Project Status Cards
- one card per active project
- shows current phase, last activity, and overall health badge

### 3. Activity Feed
- chronological log of operations, newest first
- filterable by project and agent/team

### 4. Agent Activity / Service Health
- current agent/service status indicators
- useful for spotting idle, blocked, or unhealthy components

### 5. Next Actions
- upcoming queued work per project

---

## Data Sources

The dashboard is driven by structured project-state files such as:

- `TASKS.md`
- `RUNLOG.md`
- `STATUS.md`
- `DECISIONS.md`

---

## Tech Stack

- Python generator
- static HTML/CSS output
- optional cron or file-watch regeneration
- optional local bridge/service health polling

---

## Design Direction

- dark theme
- scannable information density
- color-coded status indicators
- mobile-friendly but desktop-optimized

---

## Status

Prototype / early reference implementation.

Main near-term improvements:
- path configuration cleanup
- sample data/demo mode
- more portable setup instructions
- cleaner separation of reusable vs environment-specific logic
