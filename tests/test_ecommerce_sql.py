"""Pytest regression tests for the SQLite e-commerce schema and analytics data."""

import sqlite3
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SQL_FILE = ROOT / "ecommerce.sql"


@pytest.fixture
def database():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.executescript(SQL_FILE.read_text(encoding="utf-8"))
    yield connection
    connection.close()


def test_seed_data_has_expected_row_counts(database):
    expected = {"customers": 5, "products": 8, "orders": 6, "order_items": 11}
    for table, count in expected.items():
        actual = database.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        assert actual == count


def test_order_items_use_composite_primary_key(database):
    columns = database.execute("PRAGMA table_info(order_items)").fetchall()
    primary_key_positions = {row["name"]: row["pk"] for row in columns if row["pk"]}
    assert primary_key_positions == {"order_id": 1, "product_id": 2}


def test_foreign_keys_reject_orphan_order_items(database):
    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            """
            INSERT INTO order_items (order_id, product_id, quantity, unit_price)
            VALUES (999, 999, 1, 100)
            """
        )


def test_check_constraints_reject_invalid_product_values(database):
    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            """
            INSERT INTO products
                (product_id, product_name, category, price, stock_quantity)
            VALUES (99, 'Invalid product', 'Test', -1, 1)
            """
        )
    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            """
            INSERT INTO products
                (product_id, product_name, category, price, stock_quantity)
            VALUES (100, 'Invalid stock', 'Test', 1, -1)
            """
        )


def test_order_status_and_quantity_constraints(database):
    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            """
            INSERT INTO orders (order_id, customer_id, order_date, status)
            VALUES (99, 1, '2026-11-01', 'Unknown')
            """
        )
    with pytest.raises(sqlite3.IntegrityError):
        database.execute(
            """
            INSERT INTO order_items (order_id, product_id, quantity, unit_price)
            VALUES (1, 2, 0, 500)
            """
        )


def test_delivered_order_revenue_uses_purchase_price(database):
    row = database.execute(
        """
        SELECT ROUND(SUM(oi.quantity * oi.unit_price), 2) AS revenue
        FROM orders AS o
        JOIN order_items AS oi ON oi.order_id = o.order_id
        WHERE o.status = 'Delivered'
        """
    ).fetchone()
    assert row["revenue"] == 63350.0


def test_common_query_indexes_exist(database):
    indexes = {
        row["name"]
        for row in database.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index'"
        )
    }
    assert {
        "idx_customers_city",
        "idx_products_category",
        "idx_orders_customer_id",
        "idx_order_items_product_id",
    }.issubset(indexes)
