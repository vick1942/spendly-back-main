# Spec: Quarterly Expense Report

## Overview
Add a per-quarter view of the logged-in user's spending. Where the analytics
dashboard (step 10) shows an all-time category breakdown, the quarterly report
structures the same expense data by calendar quarter (Q1 Jan–Mar, Q2 Apr–Jun,
Q3 Jul–Sep, Q4 Oct–Dec) for a chosen year, so users can spot seasonal trends
and compare one quarter against another. The page shows a year selector, four
quarter cards (each with total spent, transaction count, and a category
breakdown), and a year total. All figures come from the user's own `expenses`
rows via a new read-only helper in `database/queries.py`; there is no schema
change. This rounds out Spendly's reporting: analytics answers "where does my
money go?", the quarterly report answers "when does my money go?".

## Depends on
- Step 01 — Database setup (`get_db()`, `expenses` table with `date TEXT` as `YYYY-MM-DD`)
- Step 03 — Login & logout (route is logged-in only; relies on `session["user_id"]`)
- Step 05 — Backend routes for profile page (established the `database/queries.py`
  helper pattern this feature extends)
- Step 10 — Analytics (reuses the shared category colour tokens now in `style.css`
  and the stat-card / legend visual language)

## Routes
- `GET /reports/quarterly` — render the quarterly report for the logged-in user;
  optional `?year=YYYY` query parameter selects the reporting year (defaults to
  the current year) — logged-in only.

Access guard reuses the existing pattern:
`if not session.get("user_id"): return redirect(url_for("login"))`.

## Database changes
No schema changes — no new tables, columns, or constraints. The existing
`expenses` table (`user_id`, `amount`, `category`, `date`) covers every
requirement.

Two new **read-only** helpers are added to `database/queries.py` (this is app
logic, not a schema change — DB logic stays out of `app.py` per CLAUDE.md):

- `get_expense_years(user_id)` — returns a descending list of distinct years
  (ints) the user has expenses in, for the year selector. Derived with
  `strftime('%Y', date)` over the user's rows.
- `get_quarterly_report(user_id, year)` — returns the four quarters for `year`,
  each as `{ "label": "Q1", "range": "Jan–Mar", "total": "1,234.00",
  "count": 7, "categories": [ {name, amount, percent}, ... ] }`, plus a
  `year_total` string. Selects the year's rows with a bounded, parameterised
  date range (`date >= ? AND date < ?`, i.e. `YYYY-01-01` to `(YYYY+1)-01-01`)
  and buckets them by quarter in Python. Every quarter is always present
  (quarters with no spend return `total = "0.00"`, `count = 0`,
  `categories = []`) so the template can render a stable 4-card grid.

Amounts are pre-formatted with `"{:,.2f}".format(...)` and category percentages
are integer-rounded the same way `get_category_breakdown` does, for visual
consistency with the analytics page.

## Templates
- **Create:** `templates/quarterly_report.html`
  - Extends `base.html`; links `static/css/quarterly_report.css` via `{% block head %}`.
  - Header with title and the reporting year.
  - A year selector (`<form method="get">` with a `<select name="year">` that
    auto-submits, or a Go button) populated from `get_expense_years`; falls back
    to just the current year when the user has no expenses.
  - A four-card grid (Q1–Q4), each card showing the quarter label + month range,
    total spent, transaction count, and a per-category breakdown list reusing the
    analytics legend markup (`.cat-swatch--{{ name|lower }}`, amount, percent).
  - A year-total summary line.
  - Empty state: if the selected year has zero expenses across all quarters, show
    a friendly "No expenses in <year>" message with a link to
    `url_for('add_expense')`.
- **Modify:** `templates/base.html`
  - Add a logged-in-only "Reports" nav link to `url_for('quarterly_report')`,
    with the active-state pattern already used for Analytics/Dashboard
    (`{{ 'nav-link-active' if request.endpoint == 'quarterly_report' else '' }}`).

## Files to change
- `app.py` — add the `quarterly_report()` route (login guard, parse/validate the
  optional `year` arg, call the two helpers, render the template). One
  responsibility only: fetch data and render — no SQL inline.
- `database/queries.py` — add `get_expense_years()` and
  `get_quarterly_report()`.
- `templates/base.html` — add the "Reports" nav link.

## Files to create
- `templates/quarterly_report.html` — the report page.
- `static/css/quarterly_report.css` — page-specific styles (quarter grid, cards),
  using existing CSS variables only.

## New dependencies
No new dependencies. Quarter bucketing uses the Python standard library and
existing helpers; `calendar` is already imported in `app.py` if needed.

## Rules for implementation
- **Flask only, SQLite only** — no SQLAlchemy, no ORM, no external DB.
- **No new pip packages** — keep `requirements.txt` unchanged.
- **Vanilla JS only** — the report is server-rendered; if any interactivity is
  added (e.g. auto-submitting the year selector) it must be plain JS in
  `main.js`, no libraries.
- **Parameterised queries only** — use `?` placeholders; never build SQL with
  f-strings or string interpolation of user input. The `year` value must be
  validated to an int and passed as a bound parameter (or used only to compute
  bounded date-range parameters).
- Passwords hashed with werkzeug (unchanged — no auth work here, but the rule
  stands for the codebase).
- **No DB logic in `app.py`** — all SQL lives in `database/queries.py`.
- Route uses `abort()` for HTTP errors, not bare string returns; the logged-out
  case redirects to `login` per the existing guard pattern.
- **Use CSS variables from `style.css`** — never hardcode hex values in
  `quarterly_report.css`; reuse the shared `--cat-*` category tokens.
- **Use `url_for()` for every internal link and static asset** — never hardcode URLs.
- **All templates extend `base.html`.**
- Handle a year with zero expenses (and a user with zero expenses overall)
  without an error or a broken/empty grid.

## Definition of done
- [ ] `GET /reports/quarterly` while logged in renders a page with four quarter
      cards (Q1–Q4) for the current year by default
- [ ] Each quarter card shows the correct total spent, transaction count, and a
      per-category breakdown whose amounts and percentages match the underlying
      expenses
- [ ] The sum of the four quarter totals equals the displayed year total, and
      matches the user's actual spend for that year
- [ ] `?year=YYYY` selects a different year; the year selector lists exactly the
      years the user has expenses in and switching years reloads the report
- [ ] A year with no expenses (and a user with no expenses at all) shows the
      "No expenses in <year>" empty state with a working link to add an expense —
      no server error, no broken grid
- [ ] An invalid or out-of-range `year` value (non-numeric, missing) falls back
      to the current year rather than erroring
- [ ] Visiting `/reports/quarterly` while logged out redirects to `/login`
- [ ] A "Reports" nav link appears for logged-in users and shows its active state
      on this page
- [ ] No external JS/CSS libraries are loaded; no hardcoded hex values in
      `quarterly_report.css`; all internal links use `url_for()`
- [ ] App still starts cleanly on port 5001 with `python app.py`, and existing
      pages (profile, analytics) are unaffected
