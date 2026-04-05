# Agent Dashboard — Tasks

## Build Tasks

### Magi
- [ ] Read `PROJECT.md` for full spec
- [ ] `generate.py` — Python script that reads `~/Desktop/Mira/projects/*/{TASKS.md,RUNLOG.md,STATUS.md}` and outputs HTML
- [ ] `templates/dashboard.html` — HTML template with sections: Blockers, Project Cards, Activity Feed, Timeline, Next Actions
- [ ] `static/style.css` — dark theme, clean typography, mobile-friendly
- [ ] Web server setup — nginx config on port 3000 OR Python http.server if nginx unavailable
- [ ] Verify `http://localhost:3000` loads correctly

### Mira
- [ ] Cron job: `*/5 * * * *` → run `generate.py`
- [ ] fswatch on `~/Desktop/Mira/projects/` → trigger regenerate on file change
- [ ] Verify dashboard shows all active projects

---

## Definition of Done

- Dashboard accessible at `http://[macmini]:3000`
- Blockers section shows `[BLOCKED]` items from TASKS.md across all projects
- Activity feed reads from RUNLOG.md
- Page is dark-themed and loads in < 1 second
- Cron runs without manual intervention
