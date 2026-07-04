# Spec: Analytics

## Overview
Replace the static "Coming Soon" analytics placeholder with a working analytics dashboard that visualises the logged-in user's spending. The page shows summary stats (total spent, transaction count, top category) alongside a category-breakdown chart drawn in vanilla JavaScript on a `<canvas>`, plus a labelled legend. All figures are derived from the user's own expenses using the DB helpers that already power the profile page, so no new SQL logic is required. This gives users a single at-a-glance view of *where* their money goes, completing the core Spendly experience after add/edit/delete are in place.

## Depends on
- Step 01 — Database setup (`get_db()`, `expenses` table)
- Step 05 — Backend routes for profile page (`get_summary_stats`, `get_category_breakdown` in `database/queries.py`)
- Step 03 — Login & logout (route is logged-in only; relies on `session["user_id"]`)

## Routes
- `GET /analytics` — render the analytics dashboard for the logged-in user — logged-in only (already exists as a placeholder-rendering route; upgrade it to pass real data)

No new routes are added.

## Database changes
No database changes. The existing `expenses` table and the existing helpers in `database/queries.py` cover every requirement:
- `get_summary_stats(user_id)` — total, count, top_category
- `get_category_breakdown(user_id)` — list of `{name, amount, percent}` ordered by spend descending

No new DB helper is required. If a date range is later wanted, both helpers already accept optional `date_from` / `date_to`, but this step keeps the analytics view all-time (no filter) to stay focused.

## Templates
- **Modify:** `templates/analytics.html`
  - Remove the "Coming Soon" placeholder card.
  - Add a stats row reusing the profile page's stat-card markup/classes (total spent, transactions, top category).
  - Add a `<canvas id="category-chart">` for the chart plus a legend list rendered server-side from `categories`.
  - Guard the empty state: if there are no expenses, show a friendly "No spending data yet" message with a link to `url_for('add_expense')` instead of an empty chart.
  - Keep extending `base.html`; keep the existing analytics nav link active state working.

## Files to change
- `app.py` — upgrade `analytics()` to fetch `get_summary_stats` and `get_category_breakdown` for `session["user_id"]` and pass them to the template (keep the existing login guard: redirect to `login` if not authenticated).
- `templates/analytics.html` — replace placeholder with stats row, canvas, and legend.
- `static/css/analytics.css` — replace the "Coming Soon" styles with dashboard/chart/legend styles using existing CSS variables.
- `static/js/main.js` — add vanilla-JS canvas drawing that reads the category data and renders a bar (or donut) chart; no external libraries.

## Files to create
None. (Category chart data is passed to JS via a `data-*` attribute or an inline `<script type="application/json">` block in `analytics.html`, so no new JS file is needed — `main.js` already exists.)

## New dependencies
No new dependencies. Chart is drawn with the native Canvas 2D API — no Chart.js, no npm, no CDN scripts.

## Rules for implementation
- **Flask only, SQLite only** — reuse existing `database/queries.py` helpers; do not add an ORM or new SQL for stats already available.
- **No new pip packages.**
- **Vanilla JS only** — no React, no jQuery, no Chart.js or other charting libraries. Draw on `<canvas>` with the 2D context.
- Parameterised queries only (already satisfied by existing helpers) — never build SQL with f-strings.
- Route function keeps one responsibility: fetch data, render template. No DB logic inline in `app.py` — it stays in `database/queries.py`.
- Analytics route is logged-in only — reuse the existing `if not session.get("user_id"): return redirect(url_for("login"))` guard pattern.
- Use CSS variables from `style.css` — never hardcode hex values in `analytics.css`.
- Use `url_for()` for every internal link (add-expense link, static assets) — never hardcode URLs.
- All templates extend `base.html`.
- Pass chart data to JS safely (e.g. `tojson`) — do not interpolate raw values into a JS string.
- Handle the empty-data case (user with zero expenses) without a JS error or a blank chart.

## Definition of done
- [ ] `GET /analytics` while logged in renders a dashboard with real total spent, transaction count, and top category matching the profile page figures
- [ ] The category-breakdown chart renders on a `<canvas>` using vanilla JS, one segment/bar per category, sized by that category's share of spending
- [ ] A legend lists each category with its amount and percentage, matching the chart
- [ ] A user with zero expenses sees a "No spending data yet" empty state (with a link to add an expense), and no JavaScript error in the console
- [ ] Visiting `/analytics` while logged out redirects to `/login`
- [ ] No external JS/CSS libraries are loaded — chart is pure Canvas 2D
- [ ] All internal links and static assets use `url_for()`; no hardcoded hex values in `analytics.css`
- [ ] App still starts cleanly on port 5001 with `python app.py`
