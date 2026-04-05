# Agent Dashboard — Project Spec

## What It Is

A local web dashboard showing the agent team's real-time project status. Accessible at `http://[macmini]:3000` on the local network.

**Goal:** Wago opens the dashboard in the morning, sees at a glance what ran overnight, what's blocked, and what needs his attention — without digging through logs or Discord.

---

## Sections (Priority Order)

### 1. Blockers + Escalations ⚠️ [MOST IMPORTANT]
- All `[BLOCKED]` tasks across all projects
- Each card shows: project, task, who is blocked, since when, and the error or wait condition
- Escalations (things that needed human input) highlighted in red
- If no blockers: "All clear ✅"

### 2. Project Status Cards
- One card per active project
- Shows: project name, current phase, last agent activity (time + agent), overall status badge
- Status badges: 🟢 Active | 🟡 Blocked | 🔴 Escalated | ⚪ Paused

### 3. Overnight Activity Feed
- Chronological log of agent actions, newest first
- Groups by date, shows: timestamp, agent, project, action description
- Scrollable, filterable by project and agent

### 4. Agent Activity Timeline
- Horizontal timeline per agent showing what they worked on and when
- Useful for seeing agent utilization across projects

### 5. Next Actions [LOWER PRIORITY]
- Upcoming tasks queued per project
- Collapsed by default, expandable

---

## Data Sources

All data comes from existing project state files:

```
~/Desktop/Mira/projects/
├── [project]/
│   ├── TASKS.md         ← task status
│   ├── RUNLOG.md        ← activity log
│   ├── STATUS.md        ← project phase + status
│   └── DECISIONS.md     ← decisions made
└── _INDEX.md            ← project list + meta
```

**No new files.** The dashboard reads what agents already write.

---

## Tech Stack

- **Generator:** Python script (`~/Desktop/Mira/agent-dashboard/generate.py`)
- **Web server:** `nginx` on port 3000 (if already running) OR Python `http.server`
- **Regeneration:** `cron` job runs every 5 minutes + triggers on file change via `fswatch`
- **Static output:** `~/Desktop/Mira/agent-dashboard/index.html`

---

## Design Direction

- Dark theme (matches Discord / terminal aesthetic)
- Clean, scannable — information density without clutter
- Mobile-friendly (but browser-optimized per spec)
- Color-coded status indicators
- Last-updated timestamp visible on page

---

## Project Structure

```
~/Desktop/Mira/agent-dashboard/
├── generate.py          ← reads project files, outputs HTML
├── templates/
│   └── dashboard.html    ← HTML template
├── static/
│   └── style.css        ← styles
├── index.html           ← generated output (served)
└── README.md            ← run instructions
```

---

## Cron Jobs

| Schedule | Job |
|----------|-----|
| `*/5 * * * *` | Regenerate dashboard HTML |
| On file change | Trigger regenerate (via fswatch) |

---

## Out of Scope (Phase 1)

- Authentication (local network only)
- External access / Tailscale
- Interactive task editing from dashboard
- Real-time WebSocket updates

---

## Ownership

- **Magi:** builds the generator + web server
- **Mira:** owns cron + fswatch setup + project state conventions
- **Arie:** writes morning summaries to project state files (already in ops template)
- **Wago:** reviews dashboard in morning, approves blockers via Telegram (home)

---

## Success Criteria

- [ ] Dashboard loads at `http://[macmini]:3000`
- [ ] All active projects show correct status
- [ ] Blockers appear prominently without false positives
- [ ] Overnight activity feed is accurate and complete
- [ ] Page loads in < 1 second
- [ ] No manual intervention needed — cron handles regeneration
