import sqlite3
import os
from datetime import datetime

DB_PATH = "shelfsense.db"

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            category TEXT,
            cost_price REAL,
            selling_price REAL,
            units_in_stock INTEGER,
            expiry_date TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sales_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku TEXT NOT NULL,
            date TEXT NOT NULL,
            units_sold INTEGER NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS campaigns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku TEXT NOT NULL,
            product_name TEXT,
            discount_percent REAL,
            campaign_copy TEXT,
            flyer_path TEXT,
            status TEXT DEFAULT 'draft',
            platform TEXT DEFAULT 'instagram',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()
    print("Database initialized successfully.")

def seed_sample_data():
    conn = get_connection()
    cursor = conn.cursor()

    products = [
        # Dairy
        ("SKU001", "Organic Whole Milk",         "Dairy",      1.50, 3.99,  200, "2026-04-17"),
        ("SKU002", "Greek Yogurt Strawberry",    "Dairy",      0.80, 2.49,  150, "2026-04-15"),
        ("SKU003", "Cheddar Cheese Block",       "Dairy",      2.00, 6.99,  120, "2026-04-30"),
        ("SKU004", "Butter Unsalted",            "Dairy",      1.20, 4.49,   90, "2026-04-28"),
        ("SKU005", "Sour Cream",                 "Dairy",      0.70, 2.29,   80, "2026-04-18"),
        ("SKU006", "Cream Cheese",               "Dairy",      0.90, 3.49,   75, "2026-04-20"),
        ("SKU007", "Mozzarella Shredded",        "Dairy",      1.80, 5.49,  110, "2026-04-22"),

        # Bakery
        ("SKU008", "Sourdough Bread",            "Bakery",     1.00, 5.49,   60, "2026-04-16"),
        ("SKU009", "Whole Wheat Bagels 6pk",     "Bakery",     0.90, 3.99,   45, "2026-04-15"),
        ("SKU010", "Blueberry Muffins 4pk",      "Bakery",     1.10, 4.49,   55, "2026-04-15"),
        ("SKU011", "Croissants 4pk",             "Bakery",     1.30, 5.99,   40, "2026-04-16"),
        ("SKU012", "Cinnamon Raisin Bread",      "Bakery",     1.00, 4.99,   50, "2026-04-17"),

        # Beverages
        ("SKU013", "Fresh Orange Juice 1L",      "Beverages",  1.20, 4.99,   80, "2026-04-19"),
        ("SKU014", "Cold Brew Coffee 12oz",      "Beverages",  1.50, 5.49,   65, "2026-04-18"),
        ("SKU015", "Green Smoothie Bottle",      "Beverages",  1.80, 6.99,   50, "2026-04-16"),
        ("SKU016", "Kombucha Ginger Lemon",      "Beverages",  1.40, 4.99,   70, "2026-04-25"),
        ("SKU017", "Pressed Apple Juice 1L",     "Beverages",  1.10, 3.99,   85, "2026-04-20"),

        # Meat & Seafood
        ("SKU018", "Chicken Breast 1lb",         "Meat",       3.00, 7.99,  100, "2026-04-17"),
        ("SKU019", "Salmon Fillet 1lb",          "Meat",       5.00, 12.99,  60, "2026-04-16"),
        ("SKU020", "Ground Beef 1lb",            "Meat",       3.50, 8.49,   80, "2026-04-17"),
        ("SKU021", "Turkey Breast Sliced",       "Meat",       2.80, 7.49,   55, "2026-04-18"),
        ("SKU022", "Shrimp Cooked 12oz",         "Meat",       4.50, 10.99,  45, "2026-04-19"),

        # Produce
        ("SKU023", "Organic Baby Spinach 5oz",   "Produce",    1.00, 3.99,  130, "2026-04-17"),
        ("SKU024", "Strawberries 1lb",           "Produce",    1.20, 4.49,  110, "2026-04-16"),
        ("SKU025", "Avocados 4pk",               "Produce",    2.00, 5.99,   90, "2026-04-18"),
        ("SKU026", "Cherry Tomatoes 10oz",       "Produce",    0.90, 3.49,  100, "2026-04-17"),
        ("SKU027", "Blueberries 6oz",            "Produce",    1.50, 4.99,   85, "2026-04-16"),
        ("SKU028", "Broccoli Crown",             "Produce",    0.70, 2.49,  120, "2026-04-18"),

        # Deli & Prepared
        ("SKU029", "Caesar Salad Kit",           "Deli",       1.80, 5.99,   70, "2026-04-16"),
        ("SKU030", "Rotisserie Chicken",         "Deli",       4.00, 9.99,   40, "2026-04-15"),
        ("SKU031", "Hummus Classic 10oz",        "Deli",       1.20, 4.49,   65, "2026-04-20"),
        ("SKU032", "Pasta Salad 1lb",            "Deli",       1.50, 5.49,   50, "2026-04-16"),
        ("SKU033", "Guacamole 12oz",             "Deli",       1.80, 5.99,   55, "2026-04-17"),

        # Frozen
        ("SKU034", "Frozen Veggie Stir Fry",     "Frozen",     1.00, 3.99,  200, "2026-07-01"),
        ("SKU035", "Ice Cream Vanilla 1qt",      "Frozen",     1.50, 5.99,  150, "2026-06-15"),
        ("SKU036", "Frozen Burrito 4pk",         "Frozen",     1.20, 4.49,  180, "2026-06-30"),

        # Snacks
        ("SKU037", "Trail Mix 10oz",             "Snacks",     1.30, 4.99,  160, "2026-06-01"),
        ("SKU038", "Organic Granola Bar 6pk",    "Snacks",     1.50, 5.49,  140, "2026-05-15"),
        ("SKU039", "Kettle Chips Sea Salt",      "Snacks",     1.00, 3.99,  175, "2026-05-20"),
    ]

    for p in products:
        cursor.execute("""
            INSERT OR IGNORE INTO products 
            (sku, name, category, cost_price, selling_price, units_in_stock, expiry_date)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, p)

    sales = [
        # SKU001 - Organic Whole Milk
        ("SKU001","2026-04-13",25),("SKU001","2026-04-12",30),("SKU001","2026-04-11",20),
        # SKU002 - Greek Yogurt
        ("SKU002","2026-04-13",15),("SKU002","2026-04-12",18),("SKU002","2026-04-11",12),
        # SKU003 - Cheddar Cheese
        ("SKU003","2026-04-13",10),("SKU003","2026-04-12",12),("SKU003","2026-04-11",8),
        # SKU008 - Sourdough Bread
        ("SKU008","2026-04-13",8), ("SKU008","2026-04-12",10),("SKU008","2026-04-11",7),
        # SKU009 - Whole Wheat Bagels
        ("SKU009","2026-04-13",12),("SKU009","2026-04-12",14),("SKU009","2026-04-11",10),
        # SKU010 - Blueberry Muffins
        ("SKU010","2026-04-13",9), ("SKU010","2026-04-12",11),("SKU010","2026-04-11",8),
        # SKU013 - Orange Juice
        ("SKU013","2026-04-13",10),("SKU013","2026-04-12",8), ("SKU013","2026-04-11",12),
        # SKU014 - Cold Brew Coffee
        ("SKU014","2026-04-13",14),("SKU014","2026-04-12",16),("SKU014","2026-04-11",11),
        # SKU015 - Green Smoothie
        ("SKU015","2026-04-13",7), ("SKU015","2026-04-12",9), ("SKU015","2026-04-11",6),
        # SKU018 - Chicken Breast
        ("SKU018","2026-04-13",20),("SKU018","2026-04-12",22),("SKU018","2026-04-11",18),
        # SKU019 - Salmon Fillet
        ("SKU019","2026-04-13",8), ("SKU019","2026-04-12",10),("SKU019","2026-04-11",7),
        # SKU020 - Ground Beef
        ("SKU020","2026-04-13",15),("SKU020","2026-04-12",17),("SKU020","2026-04-11",13),
        # SKU023 - Baby Spinach
        ("SKU023","2026-04-13",18),("SKU023","2026-04-12",20),("SKU023","2026-04-11",15),
        # SKU024 - Strawberries
        ("SKU024","2026-04-13",22),("SKU024","2026-04-12",25),("SKU024","2026-04-11",19),
        # SKU029 - Caesar Salad Kit
        ("SKU029","2026-04-13",12),("SKU029","2026-04-12",14),("SKU029","2026-04-11",10),
        # SKU030 - Rotisserie Chicken
        ("SKU030","2026-04-13",6), ("SKU030","2026-04-12",8), ("SKU030","2026-04-11",5),
    ]

    for s in sales:
        cursor.execute("""
            INSERT INTO sales_history (sku, date, units_sold) VALUES (?, ?, ?)
        """, s)

    conn.commit()
    conn.close()
    print("Sample data seeded successfully.")

if __name__ == "__main__":
    init_db()
    seed_sample_data()