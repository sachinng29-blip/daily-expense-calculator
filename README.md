# Daily Expense Calculator

A clean, zero-dependency **Python 3** daily expense tracker that stores all records locally in SQLite and displays interactive spending graphs across **Daily**, **Weekly**, **Monthly**, and **Yearly** timeframes.

## Features

- **Quick Daily Expense Entry**: Add or edit expenses with amount (plus quick `+50` / `+100` / `+500` / `+1000` shortcuts), category picker, date, payment method (`UPI`, `Cash`, `Card`, `Bank Transfer`, `Other`), and optional note.
- **Custom Categories**: Manage built-in or custom categories with custom colors and icons. Deleting a category that has expenses automatically reassigns them safely.
- **Daily, Weekly, Monthly & Yearly Storage**: All transactions persist locally in `expenses.db` (SQLite) with instant rollups, period-over-period comparisons (`↑/↓ % vs prev`), average daily spending, entry count, and top category.
- **Interactive Graphs**:
  - **Spending Trend Chart** (`Bars` and `Line` modes) with hover tooltips and click-to-jump-to-date navigation across daily, 12-week, 12-month, and multi-year histories.
  - **Category Usage Donut Chart & Ranked Bars** with click-to-filter ledger integration.
- **Optional Monthly Budget Tracker**: Set a monthly spending limit in Settings to see live remaining budget and pacing status.
- **Search, Filter & CSV Export**: Filter entries by category or search term and export the active timeframe directly to CSV.
- **Zero External Dependencies**: Uses only the Python standard library (`http.server`, `sqlite3`, `csv`, `json`) and offline-ready HTML/CSS/JS + Canvas/SVG charts.

## Run Locally

Requires Python 3.10+.

```bash
cd expense-tracker
python3 app.py
```

Open `http://127.0.0.1:8000` in your browser.

### Optional CLI Flags

```bash
python3 app.py --host 127.0.0.1 --port 8080 --db ./my_expenses.db
```

## Project Structure

- [app.py](app.py) — Zero-dependency HTTP server & REST API endpoints (`/api/dashboard`, `/api/expenses`, `/api/categories`, `/api/settings`, `/api/export`, `/api/seed`, `/api/reset`)
- [database.py](database.py) — SQLite schema, CRUD validation, daily/weekly/monthly/yearly analytics, CSV export, and sample data generator
- [static/index.html](static/index.html) — Semantic HTML5 layout
- [static/styles.css](static/styles.css) — Warm paper-ledger CSS design system & responsive breakpoints
- [static/app.js](static/app.js) — Client state management, Canvas bar/line chart engine, SVG donut chart, and CRUD interactions
- [test_app.py](test_app.py) — Automated unit & HTTP API integration tests

## Run Tests

```bash
cd expense-tracker
python3 -m unittest -v test_app.py
```
