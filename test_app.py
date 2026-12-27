"""Automated tests for the Daily Expense Calculator backend and HTTP API."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from app import create_server
from database import ExpenseDatabase


class ExpenseDatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test.db"
        self.db = ExpenseDatabase(self.db_path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_defaults_initialized(self) -> None:
        cats = self.db.list_categories()
        self.assertGreaterEqual(len(cats), 8)
        settings = self.db.get_settings()
        self.assertEqual(settings["currency_code"], "INR")
        self.assertEqual(settings["currency_symbol"], "₹")

    def test_expense_crud_and_validation(self) -> None:
        cat_id = self.db.list_categories()[0]["id"]
        created = self.db.create_expense(
            {
                "amount": 250.5,
                "category_id": cat_id,
                "expense_date": "2026-12-27",
                "note": "Breakfast",
                "payment_method": "UPI",
            }
        )
        self.assertEqual(created["amount"], 250.5)
        self.assertEqual(created["note"], "Breakfast")

        updated = self.db.update_expense(created["id"], {"amount": 300, "note": "Brunch"})
        self.assertEqual(updated["amount"], 300.0)
        self.assertEqual(updated["note"], "Brunch")

        with self.assertRaises(ValueError):
            self.db.create_expense({"amount": -10, "category_id": cat_id, "expense_date": "2026-12-27"})

        self.db.delete_expense(created["id"])
        self.assertEqual(self.db.list_expenses(), [])

    def test_daily_weekly_monthly_yearly_rollups(self) -> None:
        cats = {c["name"]: c["id"] for c in self.db.list_categories()}
        # Anchor: Sunday 2026-12-27 (week Mon 2026-12-21 .. Sun 2026-12-27)
        self.db.create_expense({"amount": 100, "category_id": cats["Food & Dining"], "expense_date": "2026-12-27", "note": "today"})
        self.db.create_expense({"amount": 200, "category_id": cats["Groceries"], "expense_date": "2026-12-22", "note": "this week"})
        self.db.create_expense({"amount": 500, "category_id": cats["Bills & Utilities"], "expense_date": "2026-12-05", "note": "this month"})
        self.db.create_expense({"amount": 1000, "category_id": cats["Shopping"], "expense_date": "2026-06-15", "note": "this year"})
        self.db.create_expense({"amount": 2500, "category_id": cats["Rent & Home"], "expense_date": "2025-11-10", "note": "last year"})

        daily = self.db.get_dashboard(period="daily", anchor_date="2026-12-27")
        self.assertEqual(daily["snapshots"]["daily"], 100.0)
        self.assertEqual(daily["snapshots"]["weekly"], 300.0)
        self.assertEqual(daily["snapshots"]["monthly"], 800.0)
        self.assertEqual(daily["snapshots"]["yearly"], 1800.0)
        self.assertEqual(len(daily["charts"]["primary"]["series"]), 14)

        weekly = self.db.get_dashboard(period="weekly", anchor_date="2026-12-27")
        self.assertEqual(weekly["total"], 300.0)
        self.assertEqual(len(weekly["charts"]["primary"]["series"]), 7)
        self.assertEqual(len(weekly["charts"]["secondary"]["series"]), 12)

        monthly = self.db.get_dashboard(period="monthly", anchor_date="2026-12-27")
        self.assertEqual(monthly["total"], 800.0)
        self.assertEqual(len(monthly["charts"]["primary"]["series"]), 31)
        self.assertEqual(len(monthly["charts"]["secondary"]["series"]), 12)
        self.assertEqual(monthly["top_category"]["name"], "Bills & Utilities")

        yearly = self.db.get_dashboard(period="yearly", anchor_date="2026-12-27")
        self.assertEqual(yearly["total"], 1800.0)
        self.assertEqual(yearly["prev_total"], 2500.0)
        self.assertEqual(yearly["delta_percent"], -28.0)

    def test_custom_category_and_reassignment(self) -> None:
        custom = self.db.create_category("Pets", "#0284c7", "heart")
        with self.assertRaises(ValueError):
            self.db.create_category("pets", "#000000", "tag")

        other = [c for c in self.db.list_categories() if c["id"] != custom["id"]][0]
        exp = self.db.create_expense(
            {"amount": 450, "category_id": custom["id"], "expense_date": "2026-12-27", "note": "Vet"}
        )

        with self.assertRaises(ValueError):
            self.db.delete_category(custom["id"])

        self.db.delete_category(custom["id"], reassign_to=other["id"])
        rows = self.db.list_expenses()
        self.assertEqual(rows[0]["id"], exp["id"])
        self.assertEqual(rows[0]["category_id"], other["id"])

    def test_seed_export_and_reset(self) -> None:
        seeded = self.db.seed_sample_data(anchor_date="2026-12-27")
        self.assertGreater(seeded, 50)
        csv_text = self.db.export_csv()
        self.assertTrue(csv_text.startswith("ID,Date,Category,Amount,Payment Method,Note"))
        removed = self.db.clear_expenses()
        self.assertEqual(removed, seeded)


class ExpenseApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "api_test.db"
        self.server = create_server(host="127.0.0.1", port=0, db_path=self.db_path)
        self.port = self.server.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def _req(self, method: str, path: str, body: dict | None = None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            f"{self.base}{path}",
            data=data,
            method=method,
            headers={"Content-Type": "application/json"} if data else {},
        )
        with urllib.request.urlopen(req) as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read()

    def test_full_api_flow(self) -> None:
        status, ctype, html = self._req("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        self.assertIn(b"Daily Expense Calculator", html)

        status, _, body = self._req("GET", "/api/categories")
        self.assertEqual(status, 200)
        cat_id = json.loads(body)["categories"][0]["id"]

        status, _, body = self._req(
            "POST",
            "/api/expenses",
            {"amount": 420, "category_id": cat_id, "expense_date": "2026-12-27", "note": "Dinner", "payment_method": "Card"},
        )
        self.assertEqual(status, 201)
        exp_id = json.loads(body)["id"]

        status, _, body = self._req("GET", "/api/dashboard?period=monthly&date=2026-12-27")
        dash = json.loads(body)
        self.assertEqual(dash["total"], 420.0)
        self.assertEqual(dash["count"], 1)

        status, _, body = self._req("PUT", "/api/settings", {"currency_code": "USD", "monthly_budget": 1000})
        self.assertEqual(status, 200)
        settings = json.loads(body)
        self.assertEqual(settings["currency_symbol"], "$")
        self.assertEqual(settings["monthly_budget"], 1000.0)

        status, ctype, csv_bytes = self._req("GET", "/api/export?start=2026-12-01&end=2026-12-31")
        self.assertEqual(status, 200)
        self.assertIn("text/csv", ctype)
        self.assertIn(b"Dinner", csv_bytes)

        status, _, _ = self._req("DELETE", f"/api/expenses/{exp_id}")
        self.assertEqual(status, 200)

        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._req("GET", "/../database.py")
        self.assertIn(ctx.exception.code, (403, 404))


if __name__ == "__main__":
    unittest.main()
