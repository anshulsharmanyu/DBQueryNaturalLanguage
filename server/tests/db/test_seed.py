from datetime import UTC, datetime, timedelta

from app.db.connection import get_rw_connection


def _row_count(table: str) -> int:
    conn = get_rw_connection()
    return conn.execute(f"SELECT COUNT(*) AS count FROM {table}").fetchone()["count"]


def test_seed_populates_expected_row_counts(seeded_db):
    assert _row_count("categories") == 5
    assert _row_count("products") == 15
    assert _row_count("customers") == 25
    assert _row_count("orders") == 45
    assert _row_count("order_items") > 0  # 2-5 per order, exact count is randomized


def test_seed_order_dates_fall_within_trailing_six_months(seeded_db):
    conn = get_rw_connection()
    rows = conn.execute("SELECT order_date FROM orders").fetchall()

    now = datetime.now(UTC)
    window_start = now - timedelta(days=30 * 6 + 1)  # small buffer for test execution time

    for row in rows:
        order_date = datetime.fromisoformat(row["order_date"])
        assert order_date <= now
        assert order_date >= window_start


def test_seed_is_idempotent_without_force(seeded_db):
    from app.db.seed import seed

    seed(force=False)  # should be a no-op since data already exists

    assert _row_count("customers") == 25
    assert _row_count("orders") == 45


def test_seed_force_reseeds_deterministically(seeded_db):
    from app.db.seed import seed

    first_customer_emails = {
        row["email"] for row in get_rw_connection().execute("SELECT email FROM customers").fetchall()
    }

    seed(force=True)

    second_customer_emails = {
        row["email"] for row in get_rw_connection().execute("SELECT email FROM customers").fetchall()
    }

    # Faker.seed(42) inside seed() makes this reproducible across runs.
    assert first_customer_emails == second_customer_emails
    assert _row_count("customers") == 25
