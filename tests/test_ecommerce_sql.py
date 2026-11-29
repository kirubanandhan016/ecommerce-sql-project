"""Regression tests for the SQLite e-commerce schema and sample analytics data."""

import sqlite3
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SQL_FILE = ROOT / "ecommerce.sql"


class EcommerceDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.connection = sqlite3.connect(":memory:")
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SQL_FILE.read_text(encoding="utf-8"))

    def tearDown(self):
        self.connection.close()

    def test_seed_data_has_expected_row_counts(self):
        expected = {
            "customers": 5,
            "products": 8,
            "orders": 6,
            "order_items": 11,
        }
        for table, count in expected.items():
            with self.subTest(table=table):
                actual = self.connection.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0]
                self.assertEqual(actual, count)

    def test_order_items_use_composite_primary_key(self):
        columns = self.connection.execute(
            "PRAGMA table_info(order_items)"
        ).fetchall()
        primary_key_positions = {
            row["name"]: row["pk"] for row in columns if row["pk"]
        }
        self.assertEqual(
            primary_key_positions,
            {"order_id": 1, "product_id": 2},
        )

    def test_foreign_keys_reject_orphan_order_items(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute(
                """
                INSERT INTO order_items (order_id, product_id, quantity, unit_price)
                VALUES (999, 999, 1, 100)
                """
            )

    def test_check_constraints_reject_invalid_product_values(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute(
                """
                INSERT INTO products
                    (product_id, product_name, category, price, stock_quantity)
                VALUES (99, 'Invalid product', 'Test', -1, 1)
                """
            )
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute(
                """
                INSERT INTO products
                    (product_id, product_name, category, price, stock_quantity)
                VALUES (100, 'Invalid stock', 'Test', 1, -1)
                """
            )

    def test_order_status_and_quantity_constraints(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute(
                """
                INSERT INTO orders (order_id, customer_id, order_date, status)
                VALUES (99, 1, '2026-11-01', 'Unknown')
                """
            )
        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute(
                """
                INSERT INTO order_items (order_id, product_id, quantity, unit_price)
                VALUES (1, 2, 0, 500)
                """
            )

    def test_delivered_order_revenue_is_calculated_from_purchase_price(self):
        row = self.connection.execute(
            """
            SELECT ROUND(SUM(oi.quantity * oi.unit_price), 2) AS revenue
            FROM orders AS o
            JOIN order_items AS oi ON oi.order_id = o.order_id
            WHERE o.status = 'Delivered'
            """
        ).fetchone()
        self.assertEqual(row["revenue"], 63350.0)

    def test_common_query_indexes_exist(self):
        indexes = {
            row["name"]
            for row in self.connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index'"
            )
        }
        self.assertTrue(
            {
                "idx_customers_city",
                "idx_products_category",
                "idx_orders_customer_id",
                "idx_order_items_product_id",
            }.issubset(indexes)
        )


if __name__ == "__main__":
    unittest.main()
