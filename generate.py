#!/usr/bin/env python3
"""
Agent Dashboard Generator
Reads project state files and generates a static HTML dashboard.
"""

import os
import re
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

PROJECTS_DIR = Path.home() / "Desktop" / "Mira" / "projects"
DASHBOARD_DIR = Path(__file__).parent
OUTPUT_FILE = DASHBOARD_DIR / "index.html"
TEMPLATE_FILE = DASHBOARD_DIR / "templates" / "dashboard.html"
CSS_FILE = DASHBOARD_DIR / "static" / "style.css"
INDEX_META_FILE = PROJECTS_DIR / "_INDEX.md"

# Skip these directories
SKIP_DIRS = {"_template", "_archived", ".git", "assets", "logs", "specs", "engineering"}


def read_file(path: Path) -> str:
    """Read a file, return empty string if missing."""
    try:
        return path.read_text(encoding="utf-8")
    except (FileNotFoundError, IOError):
        return ""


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

    # Inject values into template
    html = template
    html = html.replace("{{CSS_INLINE}}", css_content)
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
