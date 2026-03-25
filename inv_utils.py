"""
Store database utilities — inventory, transactions, schema, and helpers.
Uses TinyDB for lightweight JSON-backed storage.
"""

from typing import Any
import random
from datetime import datetime
from tinydb import TinyDB

# Module-level TinyDB instance
db = TinyDB("store_db.json")
inventory_table = db.table("inventory")
transactions_table = db.table("transactions")


def create_inventory():
    """Populate the inventory table with the sunglasses product catalog."""
    random.seed(42)

    catalog = [
        {
            "item_id": "SG001",
            "name": "Aviator",
            "description": "Teardrop-shaped lenses with thin metal frames. Timeless pilot-inspired design with excellent coverage and lightweight comfort.",
            "quantity_in_stock": random.randint(3, 25),
            "price": 80,
        },
        {
            "item_id": "SG002",
            "name": "Wayfarer",
            "description": "Thick, angular acetate frames combining retro charm with modern edge. Rectangular lenses with sturdy construction.",
            "quantity_in_stock": random.randint(3, 25),
            "price": 95,
        },
        {
            "item_id": "SG003",
            "name": "Mystique",
            "description": "Upswept cat-eye frames with elegant feminine silhouette. Subtle curves and embellished temples for a sophisticated look.",
            "quantity_in_stock": random.randint(3, 25),
            "price": 70,
        },
        {
            "item_id": "SG004",
            "name": "Sport",
            "description": "Wraparound design with curved lens for maximum coverage and wind protection. Lightweight flexible frames with rubber grips.",
            "quantity_in_stock": random.randint(3, 25),
            "price": 110,
        },
        {
            "item_id": "SG005",
            "name": "Classic",
            "description": "Classic round profile with minimalist metal frames. Timeless and versatile style for both casual and formal wear.",
            "quantity_in_stock": random.randint(3, 25),
            "price": 60,
        },
        {
            "item_id": "SG006",
            "name": "Moon",
            "description": "Oversized round style with bold plastic frames. Retro aesthetics with a modern twist.",
            "quantity_in_stock": random.randint(3, 25),
            "price": 120,
        },
    ]

    inventory_table.truncate()
    inventory_table.insert_multiple(catalog)
    return catalog


def create_transactions(opening_balance: float = 500.00):
    """Initialize the transaction log with the daily opening balance."""
    opening = {
        "transaction_id": "TXN001",
        "customer_name": "OPENING_BALANCE",
        "transaction_summary": "Daily opening register balance",
        "transaction_amount": opening_balance,
        "balance_after_transaction": opening_balance,
        "timestamp": datetime.now().isoformat(),
    }
    transactions_table.truncate()
    transactions_table.insert(opening)
    return opening


def seed_db(db_path: str = "store_db.json"):
    """Initialize the store database with fresh inventory and transactions."""
    db = TinyDB(db_path)
    inv_tbl = db.table("inventory")
    txn_tbl = db.table("transactions")
    create_inventory()
    create_transactions()
    return db, inv_tbl, txn_tbl


# ── Schema introspection ────────────────────────────────
def build_schema_for_table(tbl, table_name: str, k: int = 3) -> str:
    """Generate a text schema description from a TinyDB table."""
    rows = tbl.all()
    if not rows:
        return f"TABLE: {table_name} (empty)"

    schema = {}
    for r in rows:
        for col, val in r.items():
            if col not in schema:
                schema[col] = {"type": type(val).__name__, "examples": []}
            if len(schema[col]["examples"]) < k and val not in schema[col]["examples"]:
                schema[col]["examples"].append(str(val))

    lines = [f"TABLE: {table_name}", "COLUMNS:"]
    for col, info in schema.items():
        ex = f" | examples: {info['examples']}" if info["examples"] else ""
        lines.append(f"  - {col}: {info['type']}{ex}")
    lines.append(f"ROWS: {len(rows)}")
    lines.append(f"PREVIEW (first 3 rows): {rows[:3]}")
    return "\n".join(lines)


def build_schema_block(inventory_tbl, transactions_tbl) -> str:
    """Build the full schema description used in the AI prompt."""
    inv = build_schema_for_table(inventory_tbl, "inventory_tbl")
    tx = build_schema_for_table(transactions_tbl, "transactions_tbl")
    notes = (
        "NOTES:\n"
        "- inventory_tbl.price is in USD.\n"
        "- inventory_tbl.quantity_in_stock > 0 means available stock.\n"
        "- inventory_tbl.name describes the style (e.g., 'Classic', 'Moon').\n"
        "- transactions_tbl.timestamp is ISO-8601.\n"
    )
    return f"{inv}\n\n{tx}\n\n{notes}"


# ── Transaction helpers ──────────────────────────────────
def get_current_balance(transactions_tbl, default: float = 0.0) -> float:
    """Return the current register balance from the last transaction."""
    txns = transactions_tbl.all()
    return txns[-1].get("balance_after_transaction", default) if txns else default


def next_transaction_id(transactions_tbl, prefix: str = "TXN") -> str:
    """Generate the next sequential transaction ID."""
    return f"{prefix}{len(transactions_tbl) + 1:03d}"
