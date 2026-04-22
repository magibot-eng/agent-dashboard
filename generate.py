#!/usr/bin/env python3
"""
Agent Dashboard Generator
Reads project state files and generates a static HTML dashboard.
"""

import os
import re
import json
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

PROJECTS_DIR = Path(os.getenv("AGENT_DASHBOARD_PROJECTS_DIR", str(Path.home() / "Desktop" / "Mira" / "projects"))).expanduser()
DASHBOARD_DIR = Path(__file__).parent
OUTPUT_FILE = DASHBOARD_DIR / "index.html"
TEMPLATE_FILE = DASHBOARD_DIR / "templates" / "dashboard.html"
CSS_FILE = DASHBOARD_DIR / "static" / "style.css"
INDEX_META_FILE = PROJECTS_DIR / "_INDEX.md"
QUEUE_DIR = Path(os.getenv("AGENT_DASHBOARD_QUEUE_DIR", str(Path.home() / ".hermes" / "bridge-queue"))).expanduser()
BRIDGE_HEALTH_URL = os.getenv("AGENT_DASHBOARD_BRIDGE_HEALTH_URL", "http://127.0.0.1:8787/health")

# Skip these directories
SKIP_DIRS = {"_template", "_archived", ".git", "assets", "logs", "specs", "engineering"}

# Process names to track
TRACKED_PROCESSES = {
    "worker": "Hermes Worker",
    "mira_api": "Mira Bridge",
    "dashboard": "Dashboard Server",
}


def read_file(path: Path) -> str:
    """Read a file, return empty string if missing."""
    try:
        return path.read_text(encoding="utf-8")
    except (FileNotFoundError, IOError):
        return ""


def get_agent_status() -> tuple:
    """Collect agent and service status. Returns (agents_list, services_list)."""
    agents = []
    services = []

    # 1. Process status via ps
    try:
        ps_output = subprocess.check_output(
            ["ps", "aux"], text=True, timeout=5
        )
    except Exception:
        ps_output = ""

    # 2. Bridge health check
    bridge_health = None
    try:
        req = urllib.request.Request(
            BRIDGE_HEALTH_URL,
            headers={"User-Agent": "dashboard-agent-check"}
        )
        with urllib.request.urlopen(req, timeout=3) as resp:
            bridge_health = json.loads(resp.read().decode())
    except Exception:
        pass

    # 3. Queue state
    queue_depth = 0
    pending_tasks = []
    if QUEUE_DIR.exists():
        try:
            for f in QUEUE_DIR.glob("*.json"):
                try:
                    d = json.loads(f.read_text())
                    if d.get("status") in ("queued", "processing"):
                        queue_depth += 1
                        pending_tasks.append(d)
                except Exception:
                    pass
        except Exception:
            pass

    now = datetime.now(timezone.utc)

    # ── Services ──────────────────────────────────────────────────────────────
    # Worker
    worker_alive = "worker.py" in ps_output
    services.append({
        "name": "Worker",
        "state": "running" if worker_alive else "error",
        "detail": "PID active" if worker_alive else "DEAD",
        "light": "green" if worker_alive else "red",
    })

    # Bridge
    bridge_alive = bridge_health is not None
    q_depth = bridge_health.get("queue_depth", queue_depth) if bridge_health else queue_depth
    services.append({
        "name": "Bridge",
        "state": "running" if bridge_alive else "error",
        "detail": f"queue: {q_depth} pending" if bridge_alive else "DEAD",
        "light": "yellow" if q_depth > 0 else "green" if bridge_alive else "red",
    })

    # Dashboard
    dash_alive = "dashboard-server.py" in ps_output
    services.append({
        "name": "Dashboard",
        "state": "running" if dash_alive else "error",
        "detail": "http://localhost:3000" if dash_alive else "DEAD",
        "light": "green" if dash_alive else "red",
    })

    # ── Agents ─────────────────────────────────────────────────────────────────
    # Arie (last Telegram interaction via queue)
    arie_tasks = [t for t in pending_tasks if "arie" in t.get("source", "").lower()]
    if not arie_tasks and QUEUE_DIR.exists():
        for f in QUEUE_DIR.glob("*.json"):
            try:
                d = json.loads(f.read_text())
                if "arie" in d.get("source", "").lower():
                    arie_tasks.append(d)
            except Exception:
                pass
    last_arie = sorted(arie_tasks, key=lambda x: x.get("created_at", ""), reverse=True)[0] if arie_tasks else None
    if last_arie:
        try:
            created = datetime.fromisoformat(last_arie["created_at"].replace("Z", "+00:00"))
            age_min = int((now - created).total_seconds() / 60)
            if last_arie.get("status") == "done":
                arie_state, arie_light = "idle", "green"
                arie_detail = f"last task {age_min}m ago"
            elif last_arie.get("status") in ("queued", "processing"):
                arie_state, arie_light = "working", "blue"
                arie_detail = f"task running ({age_min}m)"
            else:
                arie_state, arie_light = "idle", "green"
                arie_detail = f"last {age_min}m ago"
        except Exception:
            arie_state, arie_light, arie_detail = "idle", "green", "unknown"
    else:
        arie_state, arie_light, arie_detail = "unknown", "gray", "no recent activity"
    agents.append({
        "name": "Arie",
        "state": arie_state,
        "detail": arie_detail,
        "light": arie_light,
    })

    # Mira (Hermes core — always running as CLI sessions)
    mira_sessions_dir = Path.home() / ".hermes" / "sessions"
    mira_recent = False
    if mira_sessions_dir.exists():
        for f in mira_sessions_dir.glob("session_*.json"):
            try:
                mtime = f.stat().st_mtime
                age_min = int((now.timestamp() - mtime) / 60)
                if age_min < 60:
                    mira_recent = True
                    break
            except Exception:
                pass
    agents.append({
        "name": "Mira",
        "state": "idle" if mira_recent else "idle",
        "detail": "Hermes core" if mira_recent else "idle",
        "light": "green" if mira_recent else "gray",
    })

    # Magi (stateless — shows last active via queue source)
    magi_tasks = [t for t in pending_tasks if "magi" in t.get("source", "").lower()]
    if not magi_tasks and QUEUE_DIR.exists():
        for f in QUEUE_DIR.glob("*.json"):
            try:
                d = json.loads(f.read_text())
                if "magi" in d.get("source", "").lower():
                    magi_tasks.append(d)
            except Exception:
                pass
    if magi_tasks:
        agents.append({
            "name": "Magi",
            "state": "working",
            "detail": f"{len(magi_tasks)} task(s) queued",
            "light": "blue",
        })
    else:
        agents.append({
            "name": "Magi",
            "state": "idle",
            "detail": "spawned by Arie",
            "light": "gray",
        })

    # Biju (stateless — same)
    agents.append({
        "name": "Biju",
        "state": "idle",
        "detail": "spawned by Arie",
        "light": "gray",
    })

    return agents, services


def parse_status_md(content: str) -> dict:
    """Parse STATUS.md to extract project metadata."""
    result = {
        "phase": "unknown",
        "health": "unknown",
        "last_updated": "",
        "updated_by": "",
        "blockers": [],
        "recent_changes": [],
    }

    lines = content.split("\n")
    in_blockers = False
    in_recent = False

    for line in lines:
        line = line.strip()
        lower = line.lower()

        if lower.startswith("## current phase") or lower.startswith("## snapshot"):
            continue
        elif "phase" in lower and ":" in line:
            result["phase"] = line.split(":", 1)[-1].strip()
        elif "health" in lower and ":" in line:
            result["health"] = line.split(":", 1)[-1].strip().replace("**", "")
        elif "last updated" in lower and ":" in line:
            result["last_updated"] = line.split(":", 1)[-1].strip().replace("**", "")
        elif "updated by" in lower and ":" in line:
            result["updated_by"] = line.split(":", 1)[-1].strip().replace("**", "")
        elif "## current blockers" in lower or "## blockers" == lower:
            in_blockers = True
            in_recent = False
        elif "## recent changes" in lower or "## activity" in lower:
            in_recent = True
            in_blockers = False
        elif line.startswith("## ") and line != "## Blockers":
            in_blockers = False
            in_recent = False
        elif line.startswith("- "):
            text = line[2:].strip()
            if text.startswith("[ ]") or text.startswith("- [ ]"):
                continue  # skip unchecked tasks
            if in_blockers:
                result["blockers"].append(text)
            elif in_recent:
                result["recent_changes"].append(text)

    return result


def parse_tasks_md(content: str) -> dict:
    """Parse TASKS.md to extract tasks and blockers."""
    result = {
        "active": [],
        "completed": [],
        "blocked": [],
    }

    current_section = None
    for line in content.split("\n"):
        line = line.strip()
        lower = line.lower()

        if lower.startswith("## active"):
            current_section = "active"
        elif lower.startswith("## completed"):
            current_section = "completed"
        elif lower.startswith("## blocked"):
            current_section = "blocked"
        elif lower.startswith("## "):
            current_section = None
        elif line.startswith("- [") or line.startswith("- "):
            text = line
            if text.startswith("- ["):
                # Extract checkbox content
                match = re.match(r"^-\s*\[.\]\s*(.+)", text)
                if match:
                    text = match.group(1).strip()
                else:
                    text = text[2:].strip()
            else:
                text = text[2:].strip()

            # Check for BLOCKED marker
            if "[BLOCKED]" in text.upper() or "🔴" in text:
                result["blocked"].append(text.replace("[BLOCKED]", "").replace("🔴", "").strip())
            elif current_section == "active":
                result["active"].append(text)
            elif current_section == "completed":
                result["completed"].append(text)
            elif current_section == "blocked":
                result["blocked"].append(text)

    return result


def parse_runlog_md(content: str) -> list:
    """Parse RUNLOG.md to extract activity entries."""
    entries = []
    current_date = None

    for line in content.split("\n"):
        line = line.strip()

        # Date headers: ## YYYY-MM-DD or ## Mon Apr 04 2026
        date_match = re.match(r"^##\s+(\d{4}-\d{2}-\d{2})", line)
        if date_match:
            current_date = date_match.group(1)
            continue

        # Entry format: `- **HH:MM** | @agent | project | action`
        entry_match = re.match(r"^-\s*\*\*(\d{2}:\d{2})\*\*\s*\|\s*@(\w+)\s*\|\s*([^\|]+)\s*\|\s*(.+)", line)
        if entry_match:
            time, agent, project, action = entry_match.groups()
            entries.append({
                "time": time,
                "date": current_date or "unknown",
                "agent": agent.strip(),
                "project": project.strip(),
                "action": action.strip(),
            })
            continue

        # Fallback: plain bullet points as generic activity
        if line.startswith("- ") and current_date:
            text = line[2:].strip()
            entries.append({
                "time": "",
                "date": current_date,
                "agent": "agent",
                "project": "",
                "action": text,
            })

    return entries


def parse_index_md(content: str) -> list:
    """Parse _INDEX.md to get project list with metadata."""
    projects = []

    # Find the Current Projects table
    in_table = False
    for line in content.split("\n"):
        line = line.strip()
        if line.startswith("|| Project |"):
            in_table = True
            continue
        if in_table and line.startswith("||---"):
            continue
        if in_table and line.startswith("||") and "||" not in line[2:]:
            in_table = False
            continue
        if in_table and line.startswith("||"):
            parts = [p.strip() for p in line.split("|")[1:-1]]
            if len(parts) >= 5:
                projects.append({
                    "name": parts[0].strip("`"),
                    "status": parts[1],
                    "owner": parts[2],
                    "phase": parts[3],
                    "next_action": parts[4],
                })

    return projects


def load_project(name: str, path: Path) -> dict:
    """Load all state files for a project."""
    status_content = read_file(path / "STATUS.md")
    tasks_content = read_file(path / "TASKS.md")
    runlog_content = read_file(path / "RUNLOG.md")

    status = parse_status_md(status_content)
    tasks = parse_tasks_md(tasks_content)
    runlog = parse_runlog_md(runlog_content)

    # Combine blockers from status and tasks
    all_blockers = []
    for b in status["blockers"]:
        all_blockers.append({"type": "status", "text": b, "project": name})
    for b in tasks["blocked"]:
        all_blockers.append({"type": "task", "text": b, "project": name})

    return {
        "name": name,
        "path": str(path),
        "phase": status.get("phase", "unknown"),
        "health": status.get("health", "unknown"),
        "last_updated": status.get("last_updated", ""),
        "updated_by": status.get("updated_by", ""),
        "blockers": all_blockers,
        "active_tasks": tasks.get("active", []),
        "completed_tasks": tasks.get("completed", []),
        "runlog": runlog,
        "recent_changes": status.get("recent_changes", []),
    }


def get_all_projects() -> list:
    """Scan projects directory and load all project data."""
    projects = []

    if not PROJECTS_DIR.exists():
        return projects

    for entry in sorted(PROJECTS_DIR.iterdir()):
        if not entry.is_dir():
            continue
        if entry.name in SKIP_DIRS:
            continue
        if entry.name.startswith("."):
            continue

        # Check if project has at least one state file
        has_state = any((entry / f).exists() for f in ["STATUS.md", "TASKS.md", "RUNLOG.md"])
        if not has_state:
            continue

        project_data = load_project(entry.name, entry)
        projects.append(project_data)

    return projects


def status_badge(health: str) -> str:
    """Return emoji badge for health status."""
    health = health.lower()
    if health in ["green", "active", "🟢", "on track"]:
        return "🟢 Active"
    elif health in ["yellow", "blocked", "🟡", "waiting"]:
        return "🟡 Blocked"
    elif health in ["red", "escalated", "🔴", "stuck"]:
        return "🔴 Escalated"
    elif health in ["paused", "⚪"]:
        return "⚪ Paused"
    else:
        return "⚪ Unknown"


def generate_html(projects: list, index_projects: list) -> str:
    """Generate the HTML dashboard."""

    # Load template
    if TEMPLATE_FILE.exists():
        template = read_file(TEMPLATE_FILE)
    else:
        template = get_default_template()

    # Load CSS for inline injection
    css_content = ""
    if CSS_FILE.exists():
        css_content = read_file(CSS_FILE)

    # --- Build Blockers HTML ---
    all_blockers = []
    for p in projects:
        for b in p["blockers"]:
            all_blockers.append(b)

    blockers_html = ""
    if all_blockers:
        for b in all_blockers:
            blockers_html += f"""
        <div class="blocker-card escalated">
          <div class="blocker-project">{b['project']}</div>
          <div class="blocker-text">{escape_html(b['text'])}</div>
        </div>"""
    else:
        blockers_html = '<div class="all-clear">All clear ✅ — no blockers detected</div>'

    # --- Build Project Cards HTML ---
    project_cards_html = ""
    for p in projects:
        badge = status_badge(p.get("health", "unknown"))
        last_up = p.get("last_updated", "")
        updated_by = p.get("updated_by", "")
        agent_info = f" by {updated_by}" if updated_by else ""
        phase = p.get("phase", "unknown")

        project_cards_html += f"""
        <div class="project-card">
          <div class="project-header">
            <span class="project-name">{escape_html(p['name'])}</span>
            <span class="status-badge {p.get('health', 'unknown').lower()}">{badge}</span>
          </div>
          <div class="project-phase">Phase: {escape_html(phase)}</div>
          <div class="project-updated">Last updated: {escape_html(last_up)}{escape_html(agent_info)}</div>
        </div>"""

    if not project_cards_html:
        project_cards_html = '<div class="empty-state">No active projects found</div>'

    # --- Build Activity Feed HTML ---
    all_activities = []
    for p in projects:
        for entry in p.get("runlog", []):
            entry["project_name"] = p["name"]
            all_activities.append(entry)
        for change in p.get("recent_changes", []):
            all_activities.append({
                "date": p.get("last_updated", ""),
                "time": "",
                "agent": p.get("updated_by", "agent"),
                "project_name": p["name"],
                "action": change,
            })

    # Sort by date descending, then time descending
    def sort_key(a):
        date_str = a.get("date", "")
        time_str = a.get("time", "")
        return (date_str, time_str)

    all_activities.sort(key=sort_key, reverse=True)

    activity_feed_html = ""
    current_date = None
    for entry in all_activities[:100]:  # cap at 100 entries
        entry_date = entry.get("date", "unknown")
        if entry_date != current_date:
            if current_date is not None:
                activity_feed_html += '</div></div>'
            activity_feed_html += f'<div class="activity-date-group"><div class="activity-date">{escape_html(entry_date)}</div><div class="activity-entries">'
            current_date = entry_date

        agent = escape_html(entry.get("agent", "agent"))
        proj = escape_html(entry.get("project_name", ""))
        action = escape_html(entry.get("action", ""))
        time = escape_html(entry.get("time", ""))

        time_str = f'<span class="activity-time">{time}</span>' if time else ""
        activity_feed_html += f"""
          <div class="activity-entry">
            {time_str}
            <span class="activity-agent">@{agent}</span>
            <span class="activity-project">[{proj}]</span>
            <span class="activity-action">{action}</span>
          </div>"""

    if current_date is not None:
        activity_feed_html += '</div></div>'

    if not activity_feed_html:
        activity_feed_html = '<div class="empty-state">No recent activity — cron will populate this as agents run</div>'

    # --- Build Agent Timeline HTML ---
    # Group by agent
    agent_timeline = {}
    for p in projects:
        for entry in p.get("runlog", []):
            agent = entry.get("agent", "unknown")
            if agent not in agent_timeline:
                agent_timeline[agent] = []
            agent_timeline[agent].append(entry)

    timeline_html = ""
    for agent, entries in sorted(agent_timeline.items()):
        timeline_html += f'<div class="timeline-agent"><div class="timeline-agent-name">@{escape_html(agent)}</div><div class="timeline-entries">'
        for entry in entries[:20]:  # cap at 20 per agent
            date = escape_html(entry.get("date", ""))
            time = escape_html(entry.get("time", ""))
            proj = escape_html(entry.get("project_name", ""))
            action = escape_html(entry.get("action", ""))
            timeline_html += f'<div class="timeline-entry"><span class="tl-time">{date} {time}</span> <span class="tl-project">[{proj}]</span> <span class="tl-action">{action}</span></div>'
        timeline_html += '</div></div>'

    if not timeline_html:
        timeline_html = '<div class="empty-state">No agent timeline data yet</div>'

    # --- Build Next Actions HTML ---
    next_actions_html = ""
    for p in projects:
        active = p.get("active_tasks", [])
        if not active:
            continue
        next_actions_html += f'<div class="next-actions-project"><div class="next-actions-project-name">{escape_html(p["name"])}</div><ul class="next-actions-list">'
        for task in active:
            next_actions_html += f'<li class="next-action-item">{escape_html(task)}</li>'
        next_actions_html += '</ul></div>'

    if not next_actions_html:
        next_actions_html = '<div class="empty-state">No upcoming tasks queued</div>'

    # --- Stats ---
    total_projects = len(projects)
    active_projects = len([p for p in projects if p.get("health", "").lower() in ["green", "active", "on track"]])
    blocked_projects = len([p for p in projects if p.get("health", "").lower() in ["yellow", "blocked", "waiting"]])
    escalated_projects = len([p for p in projects if p.get("health", "").lower() in ["red", "escalated", "stuck"]])
    total_blockers = len(all_blockers)

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # --- Agent Status ---
    agent_status, service_status = get_agent_status()
    agent_panel_html = ""
    for agent in agent_status:
        light = agent.get("light", "gray")
        agent_panel_html += f"""<div class="agent-card">
  <div class="agent-header">
    <div class="agent-light {light}"></div>
    <span class="agent-name">{agent["name"]}</span>
  </div>
  <div class="agent-detail">{agent["detail"]}</div>
</div>"""
    service_panel_html = ""
    for svc in service_status:
        light = svc.get("light", "gray")
        service_panel_html += f"""<div class="agent-card">
  <div class="agent-header">
    <div class="agent-light {light}"></div>
    <span class="agent-name">{svc["name"]}</span>
  </div>
  <div class="agent-detail">{svc["detail"]}</div>
</div>"""

    # Inject values into template
    html = template
    html = html.replace("{{CSS_INLINE}}", css_content)
    html = html.replace("{{AGENT_PANEL}}", agent_panel_html)
    html = html.replace("{{SERVICE_PANEL}}", service_panel_html)
    html = html.replace("{{BLOCKERS}}", blockers_html)
    html = html.replace("{{PROJECT_CARDS}}", project_cards_html)
    html = html.replace("{{ACTIVITY_FEED}}", activity_feed_html)
    html = html.replace("{{TIMELINE}}", timeline_html)
    html = html.replace("{{NEXT_ACTIONS}}", next_actions_html)
    html = html.replace("{{GENERATED_AT}}", now)
    html = html.replace("{{TOTAL_PROJECTS}}", str(total_projects))
    html = html.replace("{{ACTIVE_PROJECTS}}", str(active_projects))
    html = html.replace("{{BLOCKED_PROJECTS}}", str(blocked_projects))
    html = html.replace("{{ESCALATED_PROJECTS}}", str(escalated_projects))
    html = html.replace("{{TOTAL_BLOCKERS}}", str(total_blockers))

    return html


def escape_html(text: str) -> str:
    """Basic HTML escaping."""
    if not text:
        return ""
    return (text
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#39;"))


def get_default_template() -> str:
    """Fallback minimal template if template file is missing."""
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Agent Dashboard</title>
<style>{{CSS_INLINE}}</style>
</head>
<body>
<header class="dashboard-header">
  <h1>🤖 Agent Dashboard</h1>
  <div class="header-stats">
    <span>{{TOTAL_PROJECTS}} projects</span>
    <span class="stat-active">🟢 {{ACTIVE_PROJECTS}} active</span>
    <span class="stat-blocked">🟡 {{BLOCKED_PROJECTS}} blocked</span>
    <span class="stat-escalated">🔴 {{ESCALATED_PROJECTS}} escalated</span>
  </div>
  <div class="generated-at">Generated: {{GENERATED_AT}}</div>
</header>
<main>
<section class="agent-section">
  <h2>🤖 Agents</h2>
  {{AGENT_PANEL}}
</section>
<section class="service-section">
  <h2>⚙️ Systems</h2>
  {{SERVICE_PANEL}}
</section>
<section class="blockers-section">
  <h2>⚠️ Blockers &amp; Escalations</h2>
  {{BLOCKERS}}
</section>
<section class="projects-section">
  <h2>📋 Project Status</h2>
  <div class="project-cards">{{PROJECT_CARDS}}</div>
</section>
<section class="activity-section">
  <h2>📜 Overnight Activity Feed</h2>
  <div class="activity-filters">
    <input type="text" id="activity-search" placeholder="Filter by agent or project...">
  </div>
  {{ACTIVITY_FEED}}
</section>
<section class="timeline-section">
  <h2>📊 Agent Timeline</h2>
  {{TIMELINE}}
</section>
<section class="next-actions-section">
  <h2>🔜 Next Actions</h2>
  {{NEXT_ACTIONS}}
</section>
</main>
<script>{{JS_INLINE}}</script>
</body>
</html>"""


def main():
    print(f"Generating dashboard from {PROJECTS_DIR}...")

    projects = get_all_projects()
    print(f"Found {len(projects)} projects: {[p['name'] for p in projects]}")

    # Load index for project metadata
    index_content = read_file(INDEX_META_FILE)
    index_projects = parse_index_md(index_content)

    html = generate_html(projects, index_projects)
    OUTPUT_FILE.write_text(html, encoding="utf-8")

    size = OUTPUT_FILE.stat().st_size
    print(f"Dashboard written to {OUTPUT_FILE} ({size} bytes)")


if __name__ == "__main__":
    main()
