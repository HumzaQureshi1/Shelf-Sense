# ShelfSense

An AI-powered inventory expiry management system that monitors perishable stock, calculates dynamic discounts based on sales velocity, generates marketing campaigns, and produces print-ready promotional flyers — built from scratch with no low-code platforms.

## What It Does

- Monitors inventory and flags products by expiry urgency (critical, warning, healthy)
- Calculates optimal discounts using a sales velocity algorithm (units ÷ avg daily sales ÷ days to expiry)
- Generates AI-powered campaign copy tailored to each product
- Produces print-ready SVG flyers converted to PNG and PDF using Claude API
- Supports three inventory input methods: manual entry, CSV upload, and mock SAP ERP sync
- Human-in-the-loop approval workflow before any campaign is published
- Social media publishing configuration for Instagram, Facebook, Twitter, and TikTok

## Tech Stack

- **Agent Core:** Anthropic Claude API with tool use and MCP protocol
- **UI:** Streamlit
- **Flyer Generation:** Claude SVG + CairoSVG (PNG + PDF export)
- **Product Images:** Unsplash API + custom upload support
- **Database:** SQLite
- **Language:** Python 3.13

## Project Structure

```
shelfSense/
├── app.py          # Streamlit dashboard (5 tabs)
├── agents.py       # Claude agent with 7 tools
├── flyer.py        # AI flyer generator (SVG → PNG + PDF)
├── database.py     # SQLite setup and seed data
├── mock_erp.json   # Simulated SAP S/4HANA sync data
└── .env.example    # API key template
```

## The Discount Engine

The core intelligence is the urgency ratio formula:

```
urgency_ratio = (units_in_stock / avg_daily_sales) / days_to_expiry
```

| Urgency Ratio | Discount | Level    |
|---------------|----------|----------|
| ≤ 1           | 10%      | Low      |
| 1 – 2         | 25%      | Medium   |
| 2 – 3         | 40%      | High     |
| > 3           | 50%      | Critical |

## Setup

1. Clone the repo and navigate into it
2. Create a virtual environment: `python -m venv venv`
3. Activate it: `source venv/bin/activate`
4. Install dependencies: `pip install anthropic streamlit pillow python-dotenv requests cairosvg`
5. Copy `.env.example` to `.env` and add your API keys
6. Initialize the database: `python database.py`
7. Run: `streamlit run app.py`

## API Keys Required

- Anthropic: https://console.anthropic.com/keys
- Unsplash: https://unsplash.com/developers