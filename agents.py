import anthropic
import sqlite3
import json
from datetime import datetime, date
from dotenv import load_dotenv

load_dotenv()

from database import get_connection

client = anthropic.Anthropic()

# ─── TOOL FUNCTIONS ────────────────────────────────────────────────────────────

def get_expiring_products(days_threshold: int = 7) -> list:
    """Get all products expiring within the given number of days."""
    conn = get_connection()
    cursor = conn.cursor()
    today = date.today().isoformat()
    cursor.execute("""
        SELECT sku, name, category, selling_price, units_in_stock, expiry_date
        FROM products
        WHERE expiry_date <= date(?, '+' || ? || ' days')
        AND expiry_date >= ?
        ORDER BY expiry_date ASC
    """, (today, days_threshold, today))
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows

def get_sales_velocity(sku: str) -> dict:
    """Get average daily sales for a product over the last 7 days."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT AVG(units_sold) as avg_daily, SUM(units_sold) as total_sold, COUNT(*) as days_tracked
        FROM sales_history
        WHERE sku = ?
    """, (sku,))
    row = dict(cursor.fetchone())
    conn.close()
    return row

def calculate_discount(sku: str, days_to_expiry: int, units_in_stock: int, avg_daily_sales: float) -> dict:
    """
    Calculate the optimal discount percentage based on:
    - days to expiry
    - units in stock
    - average daily sales velocity
    Returns recommended discount and reasoning.
    """
    if avg_daily_sales <= 0:
        avg_daily_sales = 1

    days_of_stock = units_in_stock / avg_daily_sales
    urgency_ratio = days_of_stock / max(days_to_expiry, 1)

    if urgency_ratio <= 1:
        discount = 10
        urgency_level = "Low"
    elif urgency_ratio <= 2:
        discount = 25
        urgency_level = "Medium"
    elif urgency_ratio <= 3:
        discount = 40
        urgency_level = "High"
    else:
        discount = 50
        urgency_level = "Critical"

    reasoning = (
        f"Stock of {units_in_stock} units with avg daily sales of {avg_daily_sales:.1f} "
        f"units/day = {days_of_stock:.1f} days of stock remaining. "
        f"Expiry in {days_to_expiry} days. Urgency: {urgency_level}."
    )

    return {
        "sku": sku,
        "discount_percent": discount,
        "urgency_level": urgency_level,
        "days_of_stock": round(days_of_stock, 1),
        "reasoning": reasoning
    }

def generate_campaign_copy(product_name: str, discount_percent: float, days_to_expiry: int, category: str) -> dict:
    """Generate marketing campaign copy for a product using Claude."""
    prompt = f"""
    You are a retail marketing copywriter for a large grocery chain like Whole Foods.
    Write a short, compelling promotional campaign for the following product:

    Product: {product_name}
    Category: {category}
    Discount: {discount_percent}% OFF
    Days until expiry: {days_to_expiry} days

    Return a JSON object with these exact fields:
    - headline: a punchy 1-line headline (max 10 words)
    - subtext: supporting line that creates urgency (max 20 words)
    - cta: call to action (max 6 words)
    - hashtags: list of 4 relevant hashtags

    Return ONLY valid JSON, no extra text.
    """

    response = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}]
    )

    text = response.content[0].text.strip()
    text = text.replace("```json", "").replace("```", "").strip()
    return json.loads(text)

def save_campaign(sku: str, product_name: str, discount_percent: float, campaign_copy: dict = None, flyer_path: str = "") -> dict:
    if campaign_copy is None:
        campaign_copy = {}
    """Save a campaign to the database with draft status."""
    conn = get_connection()
    cursor = conn.cursor()
    copy_text = json.dumps(campaign_copy)
    cursor.execute("""
        INSERT INTO campaigns (sku, product_name, discount_percent, campaign_copy, flyer_path, status)
        VALUES (?, ?, ?, ?, ?, 'draft')
    """, (sku, product_name, discount_percent, copy_text, flyer_path))
    campaign_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return {"campaign_id": campaign_id, "status": "draft", "message": f"Campaign saved for {product_name}"}

def approve_campaign(campaign_id: int) -> dict:
    """Approve a campaign and mark it ready for publishing."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE campaigns SET status = 'approved' WHERE id = ?
    """, (campaign_id,))
    conn.commit()
    conn.close()
    return {"campaign_id": campaign_id, "status": "approved", "message": "Campaign approved and ready to publish."}

def publish_campaign(campaign_id: int, platform: str = "instagram") -> dict:
    """Publish an approved campaign to a social media platform."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM campaigns WHERE id = ?", (campaign_id,))
    campaign = dict(cursor.fetchone())
    if campaign["status"] != "approved":
        conn.close()
        return {"error": "Campaign must be approved before publishing."}
    cursor.execute("""
        UPDATE campaigns SET status = 'published', platform = ? WHERE id = ?
    """, (platform, campaign_id))
    conn.commit()
    conn.close()
    return {
        "campaign_id": campaign_id,
        "status": "published",
        "platform": platform,
        "message": f"✓ Campaign published to {platform} successfully."
    }

# ─── TOOL SCHEMAS ───────────────────────────────────────────────────────────────

TOOLS = [
    {
        "name": "get_expiring_products",
        "description": "Scan the inventory and return all products expiring within a given number of days. Use this first to identify which products need campaigns.",
        "input_schema": {
            "type": "object",
            "properties": {
                "days_threshold": {"type": "integer", "description": "Number of days to look ahead for expiring products. Default is 7."}
            },
            "required": []
        }
    },
    {
        "name": "get_sales_velocity",
        "description": "Get the average daily sales velocity for a specific product SKU. Use this to understand how fast a product sells.",
        "input_schema": {
            "type": "object",
            "properties": {
                "sku": {"type": "string", "description": "The product SKU code e.g. SKU001"}
            },
            "required": ["sku"]
        }
    },
    {
        "name": "calculate_discount",
        "description": "Calculate the optimal discount percentage for a product based on days to expiry, units in stock, and sales velocity.",
        "input_schema": {
            "type": "object",
            "properties": {
                "sku": {"type": "string"},
                "days_to_expiry": {"type": "integer"},
                "units_in_stock": {"type": "integer"},
                "avg_daily_sales": {"type": "number"}
            },
            "required": ["sku", "days_to_expiry", "units_in_stock", "avg_daily_sales"]
        }
    },
    {
        "name": "generate_campaign_copy",
        "description": "Generate compelling marketing copy for a product campaign including headline, subtext, CTA and hashtags.",
        "input_schema": {
            "type": "object",
            "properties": {
                "product_name": {"type": "string"},
                "discount_percent": {"type": "number"},
                "days_to_expiry": {"type": "integer"},
                "category": {"type": "string"}
            },
            "required": ["product_name", "discount_percent", "days_to_expiry", "category"]
        }
    },
    {
        "name": "save_campaign",
        "description": "Save a generated campaign to the database as a draft for human review and approval.",
        "input_schema": {
            "type": "object",
            "properties": {
                "sku": {"type": "string"},
                "product_name": {"type": "string"},
                "discount_percent": {"type": "number"},
                "campaign_copy": {"type": "object"},
                "flyer_path": {"type": "string"}
            },
            "required": ["sku", "product_name", "discount_percent"]
        }
    },
    {
        "name": "approve_campaign",
        "description": "Approve a draft campaign by its ID so it can be published.",
        "input_schema": {
            "type": "object",
            "properties": {
                "campaign_id": {"type": "integer"}
            },
            "required": ["campaign_id"]
        }
    },
    {
        "name": "publish_campaign",
        "description": "Publish an approved campaign to a social media platform.",
        "input_schema": {
            "type": "object",
            "properties": {
                "campaign_id": {"type": "integer"},
                "platform": {"type": "string", "description": "Platform name e.g. instagram, facebook, twitter"}
            },
            "required": ["campaign_id"]
        }
    }
]

TOOL_MAP = {
    "get_expiring_products": get_expiring_products,
    "get_sales_velocity": get_sales_velocity,
    "calculate_discount": calculate_discount,
    "generate_campaign_copy": generate_campaign_copy,
    "save_campaign": save_campaign,
    "approve_campaign": approve_campaign,
    "publish_campaign": publish_campaign,
}

# ─── AGENTIC LOOP ───────────────────────────────────────────────────────────────

def run_agent(user_message: str) -> str:
    """Run the ShelfSense agent with the given message."""
    print(f"\n[Agent] User: {user_message}")

    messages = [{"role": "user", "content": user_message}]

    system_prompt = """You are ShelfSense, an intelligent inventory management agent for a large grocery retail chain.

Your job is to:
1. Monitor products nearing their expiry dates
2. Analyze sales velocity to understand how fast products are moving
3. Calculate smart discounts based on urgency (days to expiry, stock levels, sales speed)
4. Generate compelling marketing campaigns for expiring products
5. Save campaigns as drafts for human approval
6. Publish approved campaigns to social media

Always explain your reasoning clearly. When calculating discounts, show your logic.
Be proactive — if you detect multiple expiring products, handle them all."""

    while True:
        response = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=4096,
            system=system_prompt,
            tools=TOOLS,
            messages=messages
        )

        if response.stop_reason == "end_turn":
            final_text = ""
            for block in response.content:
                if hasattr(block, "text"):
                    final_text += block.text
            return final_text

        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                tool_name = block.name
                tool_input = block.input
                print(f"[Agent] Calling tool: {tool_name} with {tool_input}")
                fn = TOOL_MAP[tool_name]
                result = fn(**tool_input)
                print(f"[Agent] Tool result: {result}")
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(result)
                })

        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results})


if __name__ == "__main__":
    result = run_agent("Scan the inventory for products expiring in the next 5 days and generate campaigns for them.")
    print("\n" + "="*60)
    print(result)