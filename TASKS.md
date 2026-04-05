# Agent Dashboard — Tasks

## Build Tasks

### Magi
- [x] Read `PROJECT.md` for full spec
- [x] `generate.py` — Python script that reads `~/Desktop/Mira/projects/*/{TASKS.md,RUNLOG.md,STATUS.md}` and outputs HTML
- [x] `static/style.css` — dark theme, clean typography, mobile-friendly
- [x] CSS loading fix — inline CSS injection into template
- [ ] Web server setup — nginx config on port 3000 OR Python http.server fallback
- [ ] Verify `http://localhost:3000` loads correctly

### Mira
- [x] Cron job: `*/5 * * * *` → run `generate.py`
- [x] Server running at http://localhost:3000 (background process)
- [ ] fswatch on `~/Desktop/Mira/projects/` → trigger regenerate on file change
- [ ] Verify dashboard shows all active projects

---

## Definition of Done

- [ ] Dashboard accessible at `http://[macmini]:3000`
- [ ] Blockers section shows `[BLOCKED]` items from TASKS.md across all projects
- [ ] Activity feed reads from RUNLOG.md
- [ ] Page is dark-themed and loads in < 1 second
- [ ] Cron runs without manual intervention
