"""SQLite persistence and analytics layer for the Daily Expense Calculator."""

from __future__ import annotations

import calendar
import csv
import io
import random
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "expenses.db"

DEFAULT_CATEGORIES: list[tuple[str, str, str]] = [
    ("Food & Dining", "#d97706", "utensils"),
    ("Groceries", "#0f766e", "cart"),
    ("Transport", "#2563eb", "car"),
    ("Bills & Utilities", "#b45309", "bolt"),
    ("Shopping", "#be185d", "bag"),
    ("Health", "#059669", "heart"),
    ("Entertainment", "#0284c7", "film"),
    ("Education", "#475569", "book"),
    ("Rent & Home", "#9a3412", "home"),
    ("Other", "#64748b", "tag"),
]

CURRENCIES: dict[str, dict[str, str]] = {
    "INR": {"code": "INR", "symbol": "₹", "name": "Indian Rupee"},
    "USD": {"code": "USD", "symbol": "$", "name": "US Dollar"},
    "EUR": {"code": "EUR", "symbol": "€", "name": "Euro"},
    "GBP": {"code": "GBP", "symbol": "£", "name": "British Pound"},
    "JPY": {"code": "JPY", "symbol": "¥", "name": "Japanese Yen"},
}

PAYMENT_METHODS: list[str] = ["UPI", "Cash", "Card", "Bank Transfer", "Other"]


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def parse_date(value: str | None) -> date:
    if not value:
        return date.today()
    return date.fromisoformat(value.strip()[:10])


def get_period_bounds(period: str, anchor: date) -> tuple[date, date, date, date, str]:
    """Return (start, end, prev_start, prev_end, display_label) for a timeframe."""
    if period == "daily":
        prev_day = anchor - timedelta(days=1)
        label = anchor.strftime("%a, %d %b %Y")
        return anchor, anchor, prev_day, prev_day, label

    if period == "weekly":
        start = anchor - timedelta(days=anchor.weekday())
        end = start + timedelta(days=6)
        prev_start = start - timedelta(days=7)
        prev_end = start - timedelta(days=1)
        if start.month == end.month:
            label = f"{start.day}–{end.day} {end.strftime('%b %Y')}"
        elif start.year == end.year:
            label = f"{start.strftime('%d %b')} – {end.strftime('%d %b %Y')}"
        else:
            label = f"{start.strftime('%d %b %Y')} – {end.strftime('%d %b %Y')}"
        return start, end, prev_start, prev_end, label

    if period == "monthly":
        last_day = calendar.monthrange(anchor.year, anchor.month)[1]
        start = date(anchor.year, anchor.month, 1)
        end = date(anchor.year, anchor.month, last_day)
        prev_end = start - timedelta(days=1)
        prev_start = date(prev_end.year, prev_end.month, 1)
        label = anchor.strftime("%B %Y")
        return start, end, prev_start, prev_end, label

    if period == "yearly":
        start = date(anchor.year, 1, 1)
        end = date(anchor.year, 12, 31)
        prev_start = date(anchor.year - 1, 1, 1)
        prev_end = date(anchor.year - 1, 12, 31)
        label = str(anchor.year)
        return start, end, prev_start, prev_end, label

    raise ValueError(f"Unsupported period: {period}")


class ExpenseDatabase:
    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS categories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    color TEXT NOT NULL,
                    icon TEXT NOT NULL DEFAULT 'tag',
                    is_default INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    amount REAL NOT NULL CHECK (amount > 0),
                    category_id INTEGER NOT NULL,
                    expense_date TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    payment_method TEXT NOT NULL DEFAULT 'UPI',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT
                );

                CREATE INDEX IF NOT EXISTS idx_expenses_date
                    ON expenses(expense_date);
                CREATE INDEX IF NOT EXISTS idx_expenses_category
                    ON expenses(category_id);

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )

            existing_cats = conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
            if existing_cats == 0:
                now = _now_iso()
                conn.executemany(
                    "INSERT INTO categories (name, color, icon, is_default, created_at) VALUES (?, ?, ?, 1, ?)",
                    [(name, color, icon, now) for name, color, icon in DEFAULT_CATEGORIES],
                )

            defaults = {
                "currency_code": "INR",
                "monthly_budget": "0",
            }
            for key, value in defaults.items():
                conn.execute(
                    "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                    (key, value),
                )

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------
    def get_settings(self) -> dict[str, Any]:
        with self.connect() as conn:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
        data = {row["key"]: row["value"] for row in rows}
        code = data.get("currency_code", "INR")
        if code not in CURRENCIES:
            code = "INR"
        try:
            budget = float(data.get("monthly_budget", "0"))
            if budget < 0:
                budget = 0.0
        except ValueError:
            budget = 0.0
        return {
            "currency_code": code,
            "currency_symbol": CURRENCIES[code]["symbol"],
            "currencies": list(CURRENCIES.values()),
            "monthly_budget": round(budget, 2),
            "payment_methods": PAYMENT_METHODS,
        }

    def update_settings(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self.connect() as conn:
            if "currency_code" in payload:
                code = str(payload["currency_code"]).upper().strip()
                if code not in CURRENCIES:
                    raise ValueError(f"Unsupported currency code: {code}")
                conn.execute(
                    "INSERT OR REPLACE INTO settings (key, value) VALUES ('currency_code', ?)",
                    (code,),
                )
            if "monthly_budget" in payload:
                raw = payload["monthly_budget"]
                budget = 0.0 if raw in ("", None) else float(raw)
                if budget < 0:
                    raise ValueError("Monthly budget cannot be negative.")
                conn.execute(
                    "INSERT OR REPLACE INTO settings (key, value) VALUES ('monthly_budget', ?)",
                    (f"{budget:.2f}",),
                )
        return self.get_settings()

    # ------------------------------------------------------------------
    # Categories
    # ------------------------------------------------------------------
    def list_categories(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    c.id, c.name, c.color, c.icon, c.is_default,
                    COUNT(e.id) AS expense_count,
                    COALESCE(SUM(e.amount), 0) AS total_spent
                FROM categories c
                LEFT JOIN expenses e ON e.category_id = c.id
                GROUP BY c.id
                ORDER BY c.is_default DESC, c.name ASC
                """
            ).fetchall()
        return [
            {
                "id": r["id"],
                "name": r["name"],
                "color": r["color"],
                "icon": r["icon"],
                "is_default": bool(r["is_default"]),
                "expense_count": r["expense_count"],
                "total_spent": round(float(r["total_spent"]), 2),
            }
            for r in rows
        ]

    def create_category(self, name: str, color: str = "#0f766e", icon: str = "tag") -> dict[str, Any]:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Category name is required.")
        if len(clean_name) > 40:
            raise ValueError("Category name must be 40 characters or fewer.")
        clean_color = color.strip() or "#0f766e"
        if not (len(clean_color) == 7 and clean_color.startswith("#")):
            clean_color = "#0f766e"
        clean_icon = icon.strip() or "tag"

        with self.connect() as conn:
            try:
                cur = conn.execute(
                    "INSERT INTO categories (name, color, icon, is_default, created_at) VALUES (?, ?, ?, 0, ?)",
                    (clean_name, clean_color, clean_icon, _now_iso()),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError(f"Category '{clean_name}' already exists.") from exc
            row = conn.execute(
                "SELECT id, name, color, icon, is_default FROM categories WHERE id = ?",
                (cur.lastrowid,),
            ).fetchone()
        return {
            "id": row["id"],
            "name": row["name"],
            "color": row["color"],
            "icon": row["icon"],
            "is_default": bool(row["is_default"]),
            "expense_count": 0,
            "total_spent": 0.0,
        }

    def update_category(self, category_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        with self.connect() as conn:
            existing = conn.execute(
                "SELECT id, name, color, icon, is_default FROM categories WHERE id = ?",
                (category_id,),
            ).fetchone()
            if not existing:
                raise LookupError("Category not found.")

            name = str(payload.get("name", existing["name"])).strip()
            if not name:
                raise ValueError("Category name is required.")
            if len(name) > 40:
                raise ValueError("Category name must be 40 characters or fewer.")
            color = str(payload.get("color", existing["color"])).strip()
            if not (len(color) == 7 and color.startswith("#")):
                color = existing["color"]
            icon = str(payload.get("icon", existing["icon"])).strip() or existing["icon"]

            try:
                conn.execute(
                    "UPDATE categories SET name = ?, color = ?, icon = ? WHERE id = ?",
                    (name, color, icon, category_id),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError(f"Category '{name}' already exists.") from exc

            row = conn.execute(
                """
                SELECT
                    c.id, c.name, c.color, c.icon, c.is_default,
                    COUNT(e.id) AS expense_count,
                    COALESCE(SUM(e.amount), 0) AS total_spent
                FROM categories c
                LEFT JOIN expenses e ON e.category_id = c.id
                WHERE c.id = ?
                GROUP BY c.id
                """,
                (category_id,),
            ).fetchone()
        return {
            "id": row["id"],
            "name": row["name"],
            "color": row["color"],
            "icon": row["icon"],
            "is_default": bool(row["is_default"]),
            "expense_count": row["expense_count"],
            "total_spent": round(float(row["total_spent"]), 2),
        }

    def delete_category(self, category_id: int, reassign_to: int | None = None) -> None:
        with self.connect() as conn:
            existing = conn.execute(
                "SELECT id, name FROM categories WHERE id = ?", (category_id,)
            ).fetchone()
            if not existing:
                raise LookupError("Category not found.")

            total_categories = conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
            if total_categories <= 1:
                raise ValueError("At least one category must remain.")

            usage_count = conn.execute(
                "SELECT COUNT(*) FROM expenses WHERE category_id = ?", (category_id,)
            ).fetchone()[0]
            if usage_count > 0:
                if reassign_to is None or reassign_to == category_id:
                    raise ValueError(
                        f"'{existing['name']}' has {usage_count} expense(s). Choose another category to reassign them to."
                    )
                target = conn.execute(
                    "SELECT id FROM categories WHERE id = ?", (reassign_to,)
                ).fetchone()
                if not target:
                    raise ValueError("Replacement category not found.")
                conn.execute(
                    "UPDATE expenses SET category_id = ?, updated_at = ? WHERE category_id = ?",
                    (reassign_to, _now_iso(), category_id),
                )

            conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))

    # ------------------------------------------------------------------
    # Expenses CRUD
    # ------------------------------------------------------------------
    def _validate_expense(self, payload: dict[str, Any], conn: sqlite3.Connection) -> tuple[float, int, str, str, str]:
        try:
            amount = round(float(payload.get("amount", 0)), 2)
        except (TypeError, ValueError) as exc:
            raise ValueError("Amount must be a valid number.") from exc
        if amount <= 0:
            raise ValueError("Amount must be greater than zero.")
        if amount > 1_000_000_000:
            raise ValueError("Amount is too large.")

        try:
            category_id = int(payload.get("category_id"))
        except (TypeError, ValueError) as exc:
            raise ValueError("Please select a valid category.") from exc
        cat = conn.execute("SELECT id FROM categories WHERE id = ?", (category_id,)).fetchone()
        if not cat:
            raise ValueError("Selected category does not exist.")

        try:
            expense_date = parse_date(payload.get("expense_date")).isoformat()
        except ValueError as exc:
            raise ValueError("Date must be in YYYY-MM-DD format.") from exc

        note = str(payload.get("note", "")).strip()[:200]
        payment_method = str(payload.get("payment_method", "UPI")).strip() or "UPI"
        if payment_method not in PAYMENT_METHODS:
            payment_method = "Other"

        return amount, category_id, expense_date, note, payment_method

    def create_expense(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self.connect() as conn:
            amount, category_id, expense_date, note, payment_method = self._validate_expense(payload, conn)
            now = _now_iso()
            cur = conn.execute(
                """
                INSERT INTO expenses (amount, category_id, expense_date, note, payment_method, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (amount, category_id, expense_date, note, payment_method, now, now),
            )
            return self._fetch_expense_row(conn, cur.lastrowid)

    def update_expense(self, expense_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        with self.connect() as conn:
            existing = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)).fetchone()
            if not existing:
                raise LookupError("Expense not found.")
            merged = {
                "amount": payload.get("amount", existing["amount"]),
                "category_id": payload.get("category_id", existing["category_id"]),
                "expense_date": payload.get("expense_date", existing["expense_date"]),
                "note": payload.get("note", existing["note"]),
                "payment_method": payload.get("payment_method", existing["payment_method"]),
            }
            amount, category_id, expense_date, note, payment_method = self._validate_expense(merged, conn)
            conn.execute(
                """
                UPDATE expenses
                SET amount = ?, category_id = ?, expense_date = ?, note = ?, payment_method = ?, updated_at = ?
                WHERE id = ?
                """,
                (amount, category_id, expense_date, note, payment_method, _now_iso(), expense_id),
            )
            return self._fetch_expense_row(conn, expense_id)

    def delete_expense(self, expense_id: int) -> None:
        with self.connect() as conn:
            cur = conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
            if cur.rowcount == 0:
                raise LookupError("Expense not found.")

    def _fetch_expense_row(self, conn: sqlite3.Connection, expense_id: int) -> dict[str, Any]:
        row = conn.execute(
            """
            SELECT
                e.id, e.amount, e.category_id, e.expense_date, e.note, e.payment_method,
                e.created_at, e.updated_at,
                c.name AS category_name, c.color AS category_color, c.icon AS category_icon
            FROM expenses e
            JOIN categories c ON c.id = e.category_id
            WHERE e.id = ?
            """,
            (expense_id,),
        ).fetchone()
        return self._row_to_expense(row)

    @staticmethod
    def _row_to_expense(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "amount": round(float(row["amount"]), 2),
            "category_id": row["category_id"],
            "category_name": row["category_name"],
            "category_color": row["category_color"],
            "category_icon": row["category_icon"],
            "expense_date": row["expense_date"],
            "note": row["note"],
            "payment_method": row["payment_method"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def list_expenses(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
        category_id: int | None = None,
        query: str | None = None,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if start_date:
            clauses.append("e.expense_date >= ?")
            params.append(start_date)
        if end_date:
            clauses.append("e.expense_date <= ?")
            params.append(end_date)
        if category_id is not None:
            clauses.append("e.category_id = ?")
            params.append(category_id)
        if query:
            like = f"%{query.strip()}%"
            clauses.append("(e.note LIKE ? OR c.name LIKE ? OR e.payment_method LIKE ?)")
            params.extend([like, like, like])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT
                e.id, e.amount, e.category_id, e.expense_date, e.note, e.payment_method,
                e.created_at, e.updated_at,
                c.name AS category_name, c.color AS category_color, c.icon AS category_icon
            FROM expenses e
            JOIN categories c ON c.id = e.category_id
            {where_sql}
            ORDER BY e.expense_date DESC, e.id DESC
            LIMIT ?
        """
        params.append(limit)
        with self.connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [self._row_to_expense(r) for r in rows]

    # ------------------------------------------------------------------
    # Analytics & Dashboard
    # ------------------------------------------------------------------
    def _range_total(self, conn: sqlite3.Connection, start: date, end: date) -> float:
        row = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total FROM expenses WHERE expense_date BETWEEN ? AND ?",
            (start.isoformat(), end.isoformat()),
        ).fetchone()
        return round(float(row["total"]), 2)

    def _series_daily(
        self, conn: sqlite3.Connection, start: date, end: date, highlight_date: date | None = None
    ) -> list[dict[str, Any]]:
        rows = conn.execute(
            """
            SELECT expense_date, SUM(amount) AS total, COUNT(*) AS cnt
            FROM expenses
            WHERE expense_date BETWEEN ? AND ?
            GROUP BY expense_date
            """,
            (start.isoformat(), end.isoformat()),
        ).fetchall()
        totals = {r["expense_date"]: (round(float(r["total"]), 2), int(r["cnt"])) for r in rows}

        points: list[dict[str, Any]] = []
        cursor = start
        span = (end - start).days + 1
        while cursor <= end:
            iso = cursor.isoformat()
            total, cnt = totals.get(iso, (0.0, 0))
            if span <= 7:
                short_label = cursor.strftime("%a")
            elif span <= 14:
                short_label = f"{cursor.day} {cursor.strftime('%b')}"
            else:
                short_label = str(cursor.day)
            points.append(
                {
                    "key": iso,
                    "label": short_label,
                    "full_label": cursor.strftime("%a, %d %b %Y"),
                    "total": total,
                    "count": cnt,
                    "active": highlight_date is not None and cursor == highlight_date,
                    "anchor_date": iso,
                }
            )
            cursor += timedelta(days=1)
        return points

    def _series_weekly(self, conn: sqlite3.Connection, anchor: date, weeks: int = 12) -> list[dict[str, Any]]:
        active_start = anchor - timedelta(days=anchor.weekday())
        first_start = active_start - timedelta(weeks=weeks - 1)
        last_end = active_start + timedelta(days=6)

        rows = conn.execute(
            """
            SELECT expense_date, amount
            FROM expenses
            WHERE expense_date BETWEEN ? AND ?
            """,
            (first_start.isoformat(), last_end.isoformat()),
        ).fetchall()

        buckets: dict[date, list[float]] = {
            first_start + timedelta(weeks=i): [0.0, 0] for i in range(weeks)
        }
        for r in rows:
            d = date.fromisoformat(r["expense_date"])
            w_start = d - timedelta(days=d.weekday())
            if w_start in buckets:
                buckets[w_start][0] += float(r["amount"])
                buckets[w_start][1] += 1

        points: list[dict[str, Any]] = []
        for w_start in sorted(buckets.keys()):
            w_end = w_start + timedelta(days=6)
            total, cnt = buckets[w_start]
            points.append(
                {
                    "key": w_start.isoformat(),
                    "label": w_start.strftime("%d %b"),
                    "full_label": f"{w_start.strftime('%d %b')} – {w_end.strftime('%d %b %Y')}",
                    "total": round(total, 2),
                    "count": int(cnt),
                    "active": w_start == active_start,
                    "anchor_date": w_start.isoformat(),
                }
            )
        return points

    def _series_monthly(self, conn: sqlite3.Connection, year: int, active_month: int | None = None) -> list[dict[str, Any]]:
        rows = conn.execute(
            """
            SELECT substr(expense_date, 1, 7) AS ym, SUM(amount) AS total, COUNT(*) AS cnt
            FROM expenses
            WHERE expense_date BETWEEN ? AND ?
            GROUP BY ym
            """,
            (f"{year:04d}-01-01", f"{year:04d}-12-31"),
        ).fetchall()
        totals = {r["ym"]: (round(float(r["total"]), 2), int(r["cnt"])) for r in rows}

        points: list[dict[str, Any]] = []
        for month in range(1, 13):
            ym = f"{year:04d}-{month:02d}"
            total, cnt = totals.get(ym, (0.0, 0))
            d = date(year, month, 1)
            points.append(
                {
                    "key": ym,
                    "label": d.strftime("%b"),
                    "full_label": d.strftime("%B %Y"),
                    "total": total,
                    "count": cnt,
                    "active": active_month is not None and month == active_month,
                    "anchor_date": d.isoformat(),
                }
            )
        return points

    def _series_yearly(self, conn: sqlite3.Connection, active_year: int) -> list[dict[str, Any]]:
        rows = conn.execute(
            """
            SELECT substr(expense_date, 1, 4) AS yr, SUM(amount) AS total, COUNT(*) AS cnt
            FROM expenses
            GROUP BY yr
            ORDER BY yr ASC
            """
        ).fetchall()
        totals = {int(r["yr"]): (round(float(r["total"]), 2), int(r["cnt"])) for r in rows}

        min_year = min(totals.keys(), default=active_year)
        max_year = max(totals.keys(), default=active_year)
        start_year = min(min_year, active_year - 3)
        end_year = max(max_year, active_year)
        if end_year - start_year < 4:
            start_year = end_year - 4

        points: list[dict[str, Any]] = []
        for yr in range(start_year, end_year + 1):
            total, cnt = totals.get(yr, (0.0, 0))
            points.append(
                {
                    "key": str(yr),
                    "label": str(yr),
                    "full_label": f"Year {yr}",
                    "total": total,
                    "count": cnt,
                    "active": yr == active_year,
                    "anchor_date": f"{yr:04d}-01-01",
                }
            )
        return points

    def get_dashboard(
        self,
        period: str = "monthly",
        anchor_date: str | None = None,
        category_id: int | None = None,
        query: str | None = None,
    ) -> dict[str, Any]:
        if period not in ("daily", "weekly", "monthly", "yearly"):
            period = "monthly"
        anchor = parse_date(anchor_date)
        start, end, prev_start, prev_end, label = get_period_bounds(period, anchor)

        with self.connect() as conn:
            total = self._range_total(conn, start, end)
            prev_total = self._range_total(conn, prev_start, prev_end)

            count_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM expenses WHERE expense_date BETWEEN ? AND ?",
                (start.isoformat(), end.isoformat()),
            ).fetchone()
            count = int(count_row["cnt"])

            # Snapshot totals anchored to selected date so user always sees D/W/M/Y side by side
            d_s, d_e, _, _, _ = get_period_bounds("daily", anchor)
            w_s, w_e, _, _, _ = get_period_bounds("weekly", anchor)
            m_s, m_e, _, _, _ = get_period_bounds("monthly", anchor)
            y_s, y_e, _, _, _ = get_period_bounds("yearly", anchor)
            snapshots = {
                "daily": self._range_total(conn, d_s, d_e),
                "weekly": self._range_total(conn, w_s, w_e),
                "monthly": self._range_total(conn, m_s, m_e),
                "yearly": self._range_total(conn, y_s, y_e),
            }

            cat_rows = conn.execute(
                """
                SELECT
                    c.id AS category_id,
                    c.name,
                    c.color,
                    c.icon,
                    SUM(e.amount) AS total,
                    COUNT(e.id) AS count
                FROM expenses e
                JOIN categories c ON c.id = e.category_id
                WHERE e.expense_date BETWEEN ? AND ?
                GROUP BY c.id
                ORDER BY total DESC
                """,
                (start.isoformat(), end.isoformat()),
            ).fetchall()

            by_category: list[dict[str, Any]] = []
            for r in cat_rows:
                cat_total = round(float(r["total"]), 2)
                share = round((cat_total / total) * 100, 1) if total > 0 else 0.0
                by_category.append(
                    {
                        "category_id": r["category_id"],
                        "name": r["name"],
                        "color": r["color"],
                        "icon": r["icon"],
                        "total": cat_total,
                        "count": int(r["count"]),
                        "share": share,
                    }
                )

            # Chart series: primary (focused on selected period) + secondary (broader comparison)
            if period == "daily":
                primary_title = "Last 14 Days"
                primary_series = self._series_daily(conn, anchor - timedelta(days=13), anchor, highlight_date=anchor)
                secondary_title = "Last 12 Weeks"
                secondary_series = self._series_weekly(conn, anchor, weeks=12)
            elif period == "weekly":
                primary_title = f"Week Days ({label})"
                primary_series = self._series_daily(conn, start, end, highlight_date=anchor)
                secondary_title = "Last 12 Weeks"
                secondary_series = self._series_weekly(conn, anchor, weeks=12)
            elif period == "monthly":
                primary_title = f"Daily Spending in {anchor.strftime('%B %Y')}"
                primary_series = self._series_daily(conn, start, end, highlight_date=anchor)
                secondary_title = f"Months in {anchor.year}"
                secondary_series = self._series_monthly(conn, anchor.year, active_month=anchor.month)
            else:
                primary_title = f"Monthly Spending in {anchor.year}"
                primary_series = self._series_monthly(conn, anchor.year, active_month=date.today().month if anchor.year == date.today().year else None)
                secondary_title = "Yearly Comparison"
                secondary_series = self._series_yearly(conn, anchor.year)

            total_records = int(conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0])

        # Compute days in active period (elapsed up to today if current period)
        today = date.today()
        span_days = (end - start).days + 1
        if start <= today <= end:
            elapsed_days = max(1, (today - start).days + 1)
        else:
            elapsed_days = span_days

        avg_per_day = round(total / elapsed_days, 2) if elapsed_days > 0 else 0.0
        avg_per_entry = round(total / count, 2) if count > 0 else 0.0
        if prev_total > 0:
            delta_percent: float | None = round(((total - prev_total) / prev_total) * 100, 1)
        elif total > 0:
            delta_percent = None
        else:
            delta_percent = 0.0

        expenses = self.list_expenses(
            start_date=start.isoformat(),
            end_date=end.isoformat(),
            category_id=category_id,
            query=query,
        )

        settings = self.get_settings()
        budget_limit = settings["monthly_budget"]
        monthly_spent = snapshots["monthly"]
        budget_info = {
            "limit": budget_limit,
            "spent": monthly_spent,
            "remaining": round(budget_limit - monthly_spent, 2) if budget_limit > 0 else 0.0,
            "percent": round((monthly_spent / budget_limit) * 100, 1) if budget_limit > 0 else 0.0,
        }

        return {
            "period": period,
            "anchor_date": anchor.isoformat(),
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "label": label,
            "total": total,
            "prev_total": prev_total,
            "delta_percent": delta_percent,
            "count": count,
            "avg_per_day": avg_per_day,
            "avg_per_entry": avg_per_entry,
            "top_category": by_category[0] if by_category else None,
            "snapshots": snapshots,
            "budget": budget_info,
            "by_category": by_category,
            "charts": {
                "primary": {"title": primary_title, "series": primary_series},
                "secondary": {"title": secondary_title, "series": secondary_series},
            },
            "expenses": expenses,
            "categories": self.list_categories(),
            "settings": settings,
            "total_records": total_records,
        }

    # ------------------------------------------------------------------
    # Export / Seed / Reset
    # ------------------------------------------------------------------
    def export_csv(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
        category_id: int | None = None,
    ) -> str:
        rows = self.list_expenses(
            start_date=start_date,
            end_date=end_date,
            category_id=category_id,
            limit=50_000,
        )
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["ID", "Date", "Category", "Amount", "Payment Method", "Note"])
        for r in rows:
            writer.writerow(
                [r["id"], r["expense_date"], r["category_name"], f"{r['amount']:.2f}", r["payment_method"], r["note"]]
            )
        return output.getvalue()

    def seed_sample_data(self, anchor_date: str | None = None) -> int:
        """Populate realistic daily/weekly/monthly/yearly demo expenses (INR scale)."""
        today = parse_date(anchor_date)
        rng = random.Random(42)

        with self.connect() as conn:
            cat_rows = conn.execute("SELECT id, name FROM categories").fetchall()
            cat_map = {r["name"]: r["id"] for r in cat_rows}
            if not cat_map:
                return 0

            fallback_id = cat_rows[0]["id"]

            def cid(name: str) -> int:
                return cat_map.get(name, fallback_id)

            templates: dict[str, tuple[tuple[int, int], list[str], list[str]]] = {
                "Food & Dining": ((140, 680), ["Lunch bowl", "Filter coffee & snacks", "Dinner with friends", "Office canteen", "South Indian breakfast", "Tea break"], ["UPI", "Card", "Cash"]),
                "Groceries": ((280, 1850), ["Fresh vegetables & fruits", "Dairy & eggs", "Monthly pantry restock", "Supermarket run", "Rice, dal & spices"], ["UPI", "Card"]),
                "Transport": ((60, 520), ["Metro card top-up", "Auto rickshaw", "Fuel refill", "Cab ride", "Parking fee"], ["UPI", "Cash"]),
                "Bills & Utilities": ((450, 2400), ["Electricity bill", "Broadband internet", "Mobile recharge", "Cooking gas cylinder", "Water bill"], ["UPI", "Bank Transfer"]),
                "Shopping": ((600, 3800), ["Cotton shirt", "Phone accessories", "Running shoes", "Home essentials", "Books & stationery"], ["Card", "UPI"]),
                "Health": ((250, 1600), ["Pharmacy refill", "Doctor consultation", "Dental checkup", "Vitamins"], ["UPI", "Card"]),
                "Entertainment": ((220, 950), ["Movie tickets", "Streaming subscription", "Weekend cafe", "Concert pass"], ["Card", "UPI"]),
                "Education": ((499, 2999), ["Online course", "Technical book", "Exam registration", "Notebook set"], ["Card", "UPI"]),
                "Rent & Home": ((14000, 18000), ["Monthly apartment rent", "Society maintenance"], ["Bank Transfer"]),
            }

            now = _now_iso()
            entries: list[tuple[float, int, str, str, str, str, str]] = []

            # Add 2 prior years of monthly summaries + rich daily entries over last 120 days
            for year_offset in (2, 1):
                yr = today.year - year_offset
                for m in range(1, 13):
                    entries.append((round(rng.uniform(14500, 16500), 2), cid("Rent & Home"), f"{yr}-{m:02d}-05", "Monthly apartment rent", "Bank Transfer", now, now))
                    entries.append((round(rng.uniform(2200, 4800), 2), cid("Groceries"), f"{yr}-{m:02d}-10", "Monthly groceries", "UPI", now, now))
                    entries.append((round(rng.uniform(1500, 3600), 2), cid("Bills & Utilities"), f"{yr}-{m:02d}-14", "Utilities & internet", "Bank Transfer", now, now))
                    entries.append((round(rng.uniform(1800, 5400), 2), cid("Food & Dining"), f"{yr}-{m:02d}-18", "Dining out & coffee", "UPI", now, now))
                    entries.append((round(rng.uniform(800, 2600), 2), cid("Transport"), f"{yr}-{m:02d}-22", "Commute & fuel", "UPI", now, now))
                    if m % 2 == 0:
                        entries.append((round(rng.uniform(1200, 4200), 2), cid("Shopping"), f"{yr}-{m:02d}-25", "Seasonal shopping", "Card", now, now))

            # Current year earlier months (if any before last 45 days)
            recent_start = today - timedelta(days=44)
            cur_month_cursor = date(today.year, 1, 1)
            while cur_month_cursor < date(recent_start.year, recent_start.month, 1):
                yr, m = cur_month_cursor.year, cur_month_cursor.month
                entries.append((16000.0, cid("Rent & Home"), f"{yr}-{m:02d}-03", "Monthly apartment rent", "Bank Transfer", now, now))
                entries.append((round(rng.uniform(2800, 5100), 2), cid("Groceries"), f"{yr}-{m:02d}-08", "Groceries & staples", "UPI", now, now))
                entries.append((round(rng.uniform(1600, 3200), 2), cid("Bills & Utilities"), f"{yr}-{m:02d}-12", "Electricity & broadband", "Bank Transfer", now, now))
                entries.append((round(rng.uniform(2100, 4400), 2), cid("Food & Dining"), f"{yr}-{m:02d}-16", "Dining & lunches", "UPI", now, now))
                entries.append((round(rng.uniform(900, 2400), 2), cid("Transport"), f"{yr}-{m:02d}-19", "Metro & fuel", "UPI", now, now))
                if m % 3 == 0:
                    entries.append((round(rng.uniform(1500, 3400), 2), cid("Health"), f"{yr}-{m:02d}-21", "Medical & pharmacy", "Card", now, now))
                if m % 2 == 1:
                    entries.append((round(rng.uniform(1000, 3900), 2), cid("Shopping"), f"{yr}-{m:02d}-24", "Apparel & essentials", "Card", now, now))
                next_m = date(yr + (m // 12), (m % 12) + 1, 1)
                cur_month_cursor = next_m

            # Detailed daily entries for the last 45 days (so Daily & Weekly views feel alive)
            for offset in range(44, -1, -1):
                d = today - timedelta(days=offset)
                iso = d.isoformat()
                if d.day == 3:
                    entries.append((16000.0, cid("Rent & Home"), iso, "Monthly apartment rent", "Bank Transfer", now, now))
                if d.day == 12:
                    entries.append((1890.0, cid("Bills & Utilities"), iso, "Electricity bill", "UPI", now, now))
                    entries.append((999.0, cid("Bills & Utilities"), iso, "Fiber broadband", "Bank Transfer", now, now))

                daily_count = rng.randint(1, 3) if offset > 0 else 3
                picked = rng.sample(
                    ["Food & Dining", "Groceries", "Transport", "Shopping", "Entertainment", "Health", "Education"],
                    k=daily_count,
                )
                for cat_name in picked:
                    (lo, hi), notes, methods = templates[cat_name]
                    amount = float(round(rng.uniform(lo, hi) / 10) * 10)
                    if amount <= 0:
                        amount = float(lo)
                    entries.append(
                        (amount, cid(cat_name), iso, rng.choice(notes), rng.choice(methods), now, now)
                    )

            conn.executemany(
                """
                INSERT INTO expenses (amount, category_id, expense_date, note, payment_method, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                entries,
            )

            # Set a sensible monthly budget if unset
            cur_budget = conn.execute(
                "SELECT value FROM settings WHERE key = 'monthly_budget'"
            ).fetchone()
            if not cur_budget or float(cur_budget["value"]) == 0:
                conn.execute(
                    "INSERT OR REPLACE INTO settings (key, value) VALUES ('monthly_budget', '85000.00')"
                )
            return len(entries)

    def clear_expenses(self) -> int:
        with self.connect() as conn:
            cur = conn.execute("DELETE FROM expenses")
            return cur.rowcount
