import random
import sys
from datetime import UTC, datetime, timedelta

from faker import Faker

from app.db.connection import get_rw_connection, resolve_db_path
from app.db.migrate import migrate

CATEGORIES = [
    ("Electronics", "Gadgets, audio, and computer accessories"),
    ("Books", "Fiction, non-fiction, and reference titles"),
    ("Home & Kitchen", "Cookware, appliances, and home goods"),
    ("Apparel", "Clothing and accessories"),
    ("Sports & Outdoors", "Fitness gear and outdoor equipment"),
]

# (name, category, sku, price, cost)
PRODUCTS = [
    ("Wireless Noise-Cancelling Headphones", "Electronics", "ELEC-001", 249.99, 120),
    ("4K Streaming Media Player", "Electronics", "ELEC-002", 49.99, 22),
    ("Mechanical Keyboard", "Electronics", "ELEC-003", 89.99, 40),
    ("Portable Bluetooth Speaker", "Electronics", "ELEC-004", 39.99, 18),
    ("The Pragmatic Programmer", "Books", "BOOK-001", 34.99, 14),
    ("A Brief History of Time", "Books", "BOOK-002", 18.5, 7),
    ("Atomic Habits", "Books", "BOOK-003", 16.99, 6.5),
    ("Stand Mixer", "Home & Kitchen", "HOME-001", 329.99, 180),
    ("Non-Stick Cookware Set", "Home & Kitchen", "HOME-002", 129.99, 60),
    ("French Press Coffee Maker", "Home & Kitchen", "HOME-003", 27.99, 11),
    ("Merino Wool Sweater", "Apparel", "APRL-001", 79.99, 32),
    ("Running Shoes", "Apparel", "APRL-002", 109.99, 45),
    ("Rain Jacket", "Apparel", "APRL-003", 8.99, 3.5),
    ("Yoga Mat", "Sports & Outdoors", "SPRT-001", 24.99, 9),
    ("Camping Tent (4-Person)", "Sports & Outdoors", "SPRT-002", 189.99, 90),
]

ORDER_STATUS_WEIGHTS = [
    ("completed", 80),
    ("pending", 10),
    ("cancelled", 5),
    ("refunded", 5),
]

CUSTOMER_COUNT = 25
ORDER_COUNT = 45
SEED_WINDOW_MONTHS = 6


def already_seeded() -> bool:
    conn = get_rw_connection()
    row = conn.execute("SELECT COUNT(*) as count FROM customers").fetchone()
    return row["count"] > 0


def wipe_existing_data() -> None:
    conn = get_rw_connection()
    conn.executescript(
        """
        DELETE FROM order_items;
        DELETE FROM orders;
        DELETE FROM products;
        DELETE FROM categories;
        DELETE FROM customers;
        DELETE FROM sqlite_sequence;
        """
    )
    conn.commit()


def seed(force: bool) -> None:
    migrate()

    if already_seeded() and not force:
        print(f"Database at {resolve_db_path()} already has data. Pass --force to reseed.")
        return
    if force:
        wipe_existing_data()

    Faker.seed(42)
    random.seed(42)
    fake = Faker("en_US")

    conn = get_rw_connection()

    category_id_by_name: dict[str, int] = {}
    for name, description in CATEGORIES:
        cur = conn.execute("INSERT INTO categories (name, description) VALUES (?, ?)", (name, description))
        category_id_by_name[name] = cur.lastrowid

    product_ids: list[tuple[int, float]] = []
    for name, category, sku, price, cost in PRODUCTS:
        category_id = category_id_by_name.get(category)
        if category_id is None:
            raise ValueError(f'Unknown category "{category}" for product "{name}"')
        created_at = fake.date_time_between(start_date="-1y", end_date="now", tzinfo=UTC).isoformat()
        cur = conn.execute(
            "INSERT INTO products (name, category_id, sku, price, cost, description, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (name, category_id, sku, price, cost, f"{name} — {category}", created_at),
        )
        product_ids.append((cur.lastrowid, price))

    customer_ids: list[int] = []
    used_emails: set[str] = set()
    for i in range(CUSTOMER_COUNT):
        first_name = fake.first_name()
        last_name = fake.last_name()
        email = f"{first_name}.{last_name}{i}@example.com".lower()
        while email in used_emails:
            email = f"{first_name}.{last_name}{i}.{fake.random_int(0, 9999)}@example.com".lower()
        used_emails.add(email)
        signup_date = fake.date_between(start_date="-2y", end_date="today").isoformat()
        cur = conn.execute(
            "INSERT INTO customers (first_name, last_name, email, city, state, country, signup_date) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (first_name, last_name, email, fake.city(), fake.state_abbr(), "USA", signup_date),
        )
        customer_ids.append(cur.lastrowid)

    # Weight some customers as "regulars" so aggregate/top-N questions are interesting.
    weighted_customer_pool: list[int] = []
    for customer_id in customer_ids:
        weight = random.randint(1, 5)
        weighted_customer_pool.extend([customer_id] * weight)

    now = datetime.now(UTC)
    window_start = now - timedelta(days=30 * SEED_WINDOW_MONTHS)

    status_names = [s for s, _ in ORDER_STATUS_WEIGHTS]
    status_weights = [w for _, w in ORDER_STATUS_WEIGHTS]

    for _ in range(ORDER_COUNT):
        customer_id = random.choice(weighted_customer_pool)
        order_date = fake.date_time_between(start_date=window_start, end_date=now, tzinfo=UTC).isoformat()
        status = random.choices(status_names, weights=status_weights, k=1)[0]
        cur = conn.execute(
            "INSERT INTO orders (customer_id, order_date, status, shipping_city, shipping_state) "
            "VALUES (?, ?, ?, ?, ?)",
            (customer_id, order_date, status, fake.city(), fake.state_abbr()),
        )
        order_id = cur.lastrowid

        item_count = random.randint(2, 5)
        chosen_products = random.sample(product_ids, min(item_count, len(product_ids)))
        for product_id, price in chosen_products:
            quantity = random.randint(1, 4)
            conn.execute(
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
                (order_id, product_id, quantity, price),
            )

    conn.commit()
    print(
        f"Seeded {resolve_db_path()}: {len(CATEGORIES)} categories, {len(PRODUCTS)} products, "
        f"{CUSTOMER_COUNT} customers, {ORDER_COUNT} orders."
    )


if __name__ == "__main__":
    seed(force="--force" in sys.argv)
