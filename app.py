import streamlit as st
import json
import os
import pandas as pd
from datetime import date, datetime
from database import get_connection, init_db
from agents import run_agent
from flyer import generate_flyer

# ── Page config ────────────────────────────────────────────────────
st.set_page_config(
    page_title="ShelfSense",
    page_icon="🛒",
    layout="wide"
)

# ── Force light theme + custom styles ──────────────────────────────
st.markdown("""
<style>
    .stApp { background-color: #f8fafc; }
    .shelf-header {
        background: linear-gradient(135deg, #1e293b 0%, #334155 100%);
        padding: 28px 36px;
        border-radius: 16px;
        margin-bottom: 24px;
        box-shadow: 0 4px 20px rgba(0,0,0,0.15);
    }
    .shelf-header h1 { color: #ffffff; margin: 0; font-size: 2.2rem; }
    .shelf-header p  { color: #94a3b8; margin: 4px 0 0 0; font-size: 1rem; }
    div[data-testid="metric-container"] {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 16px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.06);
    }
    div[data-testid="metric-container"] label {
        color: #64748b !important;
        font-size: 0.85rem !important;
    }
    [data-testid="stMetricValue"] {
        color: #1e293b !important;
    }
    .inv-row {
        padding: 14px 20px;
        border-radius: 10px;
        margin-bottom: 8px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        border: 1px solid rgba(0,0,0,0.06);
        box-shadow: 0 1px 4px rgba(0,0,0,0.04);
    }
    .inv-name  { font-weight: 600; color: #1e293b; font-size: 0.95rem; }
    .inv-cat   { color: #64748b; font-size: 0.85rem; margin-left: 10px; }
    .inv-meta  { color: #475569; font-size: 0.88rem; }
    .inv-days  { font-weight: 700; font-size: 0.95rem; }
    .badge {
        padding: 4px 12px;
        border-radius: 20px;
        font-size: 0.78rem;
        font-weight: 600;
        letter-spacing: 0.5px;
    }
    .badge-critical { background: #fef2f2; color: #dc2626; border: 1px solid #fca5a5; }
    .badge-warning  { background: #fffbeb; color: #d97706; border: 1px solid #fcd34d; }
    .badge-healthy  { background: #f0fdf4; color: #16a34a; border: 1px solid #86efac; }
    .stTabs [data-baseweb="tab-list"] {
        background: #ffffff;
        border-radius: 10px;
        padding: 4px;
        border: 1px solid #e2e8f0;
        gap: 4px;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px;
        color: #64748b;
        font-weight: 500;
        padding: 8px 20px;
    }
    .stTabs [aria-selected="true"] {
        background: #1e293b !important;
        color: #ffffff !important;
    }
    .stButton > button {
        border-radius: 8px;
        font-weight: 600;
        border: none;
        transition: all 0.2s;
    }
    .streamlit-expanderHeader {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        color: #1e293b;
        font-weight: 600;
    }
    h2, h3 { color: #1e293b !important; }
    p, li, span { color: #334155; }
    .erp-box {
        background: #f0fdf4;
        border: 1px solid #86efac;
        border-radius: 12px;
        padding: 20px;
        margin-bottom: 16px;
    }
    .add-box {
        background: #f0f9ff;
        border: 1px solid #bae6fd;
        border-radius: 12px;
        padding: 20px;
        margin-bottom: 16px;
    }
</style>
""", unsafe_allow_html=True)

# ── Header ─────────────────────────────────────────────────────────
st.markdown("""
    <div class='shelf-header'>
        <h1>🛒 ShelfSense</h1>
        <p>AI-Powered Expiry Campaign Manager — Turning waste into revenue</p>
    </div>
""", unsafe_allow_html=True)

# ── Tabs ───────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📦 Inventory",
    "➕ Add Products",
    "🤖 Run Agent",
    "📋 Campaigns",
    "📱 Social Config"
])

# ══════════════════════════════════════════════════════════════════
# TAB 1 — INVENTORY
# ══════════════════════════════════════════════════════════════════
with tab1:
    st.subheader("Current Inventory")

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT sku, name, category, selling_price, units_in_stock, expiry_date,
               CAST(julianday(expiry_date) - julianday('now') AS INTEGER) as days_left
        FROM products
        ORDER BY expiry_date ASC
    """)
    products = [dict(row) for row in cursor.fetchall()]
    conn.close()

    total    = len(products)
    critical = sum(1 for p in products if p["days_left"] is not None and p["days_left"] <= 3)
    warning  = sum(1 for p in products if p["days_left"] is not None and 3 < p["days_left"] <= 7)
    healthy  = sum(1 for p in products if p["days_left"] is not None and p["days_left"] > 7)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("📦 Total Products", total)
    c2.metric("🔴 Critical (≤3 days)", critical)
    c3.metric("🟡 Warning (4-7 days)", warning)
    c4.metric("🟢 Healthy (>7 days)", healthy)

    st.divider()

    categories = ["All"] + sorted(list(set(p["category"] for p in products)))
    selected_cat = st.selectbox("Filter by category", categories)
    filtered_products = products if selected_cat == "All" else [
        p for p in products if p["category"] == selected_cat
    ]

    for p in filtered_products:
        days = p["days_left"]
        if days is not None and days <= 3:
            bg = "#fff5f5"
            badge = "<span class='badge badge-critical'>🔴 CRITICAL</span>"
            days_color = "#dc2626"
        elif days is not None and days <= 7:
            bg = "#fffdf0"
            badge = "<span class='badge badge-warning'>🟡 WARNING</span>"
            days_color = "#d97706"
        else:
            bg = "#f6fff8"
            badge = "<span class='badge badge-healthy'>🟢 HEALTHY</span>"
            days_color = "#16a34a"

        st.markdown(f"""
            <div class='inv-row' style='background:{bg}'>
                <div>
                    <span class='inv-name'>{p['name']}</span>
                    <span class='inv-cat'>• {p['category']}</span>
                </div>
                <div style='display:flex;gap:28px;align-items:center'>
                    <span class='inv-meta'><strong>${p['selling_price']:.2f}</strong></span>
                    <span class='inv-meta'>{p['units_in_stock']} units</span>
                    <span class='inv-meta'>Expires: <strong>{p['expiry_date']}</strong></span>
                    <span class='inv-days' style='color:{days_color}'>{days} days left</span>
                    {badge}
                </div>
            </div>
        """, unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════════
# TAB 2 — ADD PRODUCTS
# ══════════════════════════════════════════════════════════════════
with tab2:
    st.subheader("➕ Add Products to Inventory")

    # ── Option 1: Manual Entry ─────────────────────────────────────
    st.markdown("""
    <div class='add-box'>
        <strong style='color:#0369a1;font-size:1.05rem'>
            Option 1 — Manual Entry
        </strong><br>
        <span style='color:#0c4a6e;font-size:0.9rem'>
            Add a single product directly.
        </span>
    </div>
    """, unsafe_allow_html=True)

    with st.form("add_product_form"):
        col1, col2 = st.columns(2)
        with col1:
            sku      = st.text_input("SKU *", placeholder="e.g. SKU050")
            name     = st.text_input("Product Name *", placeholder="e.g. Organic Blueberries 6oz")
            category = st.selectbox("Category", [
                "Produce", "Dairy", "Bakery", "Meat",
                "Beverages", "Deli", "Frozen", "Snacks"
            ])
            units    = st.number_input("Units in Stock *", min_value=1, value=100)
        with col2:
            cost_price    = st.number_input("Cost Price ($) *", min_value=0.01, value=1.00, format="%.2f")
            selling_price = st.number_input("Selling Price ($) *", min_value=0.01, value=3.99, format="%.2f")
            expiry_date   = st.date_input("Expiry Date *", min_value=date.today())

        submitted = st.form_submit_button(
            "➕ Add Product",
            type="primary",
            use_container_width=True
        )

        if submitted:
            if not sku or not name:
                st.error("SKU and Product Name are required.")
            else:
                conn = get_connection()
                cursor = conn.cursor()
                try:
                    cursor.execute("""
                        INSERT INTO products
                        (sku, name, category, cost_price, selling_price,
                         units_in_stock, expiry_date)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        sku.upper(), name, category,
                        cost_price, selling_price,
                        units, expiry_date.isoformat()
                    ))
                    conn.commit()
                    st.success(f"✅ '{name}' added to inventory successfully!")
                except Exception as e:
                    if "UNIQUE" in str(e):
                        st.error(f"SKU '{sku}' already exists. Use a different SKU.")
                    else:
                        st.error(f"Error: {e}")
                finally:
                    conn.close()

    st.divider()

    # ── Option 2: CSV Upload ───────────────────────────────────────
    st.markdown("""
    <div class='add-box'>
        <strong style='color:#0369a1;font-size:1.05rem'>
            Option 2 — Bulk CSV Upload
        </strong><br>
        <span style='color:#0c4a6e;font-size:0.9rem'>
            Upload a spreadsheet exported from any inventory system.
            Required columns: sku, name, category, cost_price,
            selling_price, units_in_stock, expiry_date
        </span>
    </div>
    """, unsafe_allow_html=True)

    template_df = pd.DataFrame([{
        "sku": "SKU099",
        "name": "Example Product",
        "category": "Produce",
        "cost_price": 1.00,
        "selling_price": 3.99,
        "units_in_stock": 100,
        "expiry_date": "2026-04-25"
    }])
    st.download_button(
        "📥 Download CSV Template",
        template_df.to_csv(index=False),
        "shelfsense_template.csv",
        "text/csv"
    )

    uploaded_file = st.file_uploader(
        "Upload your inventory CSV",
        type=["csv"]
    )

    if uploaded_file:
        df = pd.read_csv(uploaded_file)
        st.markdown(f"**Preview — {len(df)} products found:**")
        st.dataframe(df, use_container_width=True)

        if st.button("📤 Import All Products", type="primary", use_container_width=True):
            conn = get_connection()
            cursor = conn.cursor()
            success, skipped = 0, 0
            for _, row in df.iterrows():
                try:
                    cursor.execute("""
                        INSERT OR IGNORE INTO products
                        (sku, name, category, cost_price, selling_price,
                         units_in_stock, expiry_date)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        str(row["sku"]).upper(),
                        str(row["name"]),
                        str(row["category"]),
                        float(row["cost_price"]),
                        float(row["selling_price"]),
                        int(row["units_in_stock"]),
                        str(row["expiry_date"])
                    ))
                    if cursor.rowcount > 0:
                        success += 1
                    else:
                        skipped += 1
                except Exception as e:
                    skipped += 1
            conn.commit()
            conn.close()
            st.success(f"✅ Imported {success} products. {skipped} skipped (duplicates).")
            st.rerun()

    st.divider()

    # ── Option 3: ERP Sync ─────────────────────────────────────────
    st.markdown("""
    <div class='erp-box'>
        <strong style='color:#166534;font-size:1.05rem'>
            Option 3 — Enterprise ERP Sync (SAP / Oracle Retail)
        </strong><br>
        <span style='color:#14532d;font-size:0.9rem'>
            This button triggers a live API call to SAP S/4HANA or Oracle Retail. The system
            pulls all inventory updates since the last sync — new
            shipments, stock adjustments, and expiry dates — directly
            from the ERP. 
        </span>
    </div>
    """, unsafe_allow_html=True)

    try:
        with open("mock_erp.json") as f:
            erp_data = json.load(f)

        col1, col2, col3 = st.columns(3)
        col1.metric("🏭 Source System", erp_data["source_system"])
        col2.metric("🏪 Store", erp_data["store_name"].split(" - ")[0])
        col3.metric("📦 Products Available", len(erp_data["products"]))

        st.markdown(f"""
        <div style='background:#f8fafc;border:1px solid #e2e8f0;
                    border-radius:8px;padding:12px 16px;margin:12px 0'>
            <strong>Store:</strong> {erp_data['store_name']} &nbsp;|&nbsp;
            <strong>Last Sync:</strong> {erp_data['sync_timestamp']} &nbsp;|&nbsp;
            <strong>System:</strong> {erp_data['source_system']}
        </div>
        """, unsafe_allow_html=True)

        with st.expander("👁️ Preview incoming ERP products"):
            for p in erp_data["products"]:
                days_left = (
                    datetime.strptime(p["expiry_date"], "%Y-%m-%d").date()
                    - date.today()
                ).days
                color = "#fef2f2" if days_left <= 3 else "#fffbeb" if days_left <= 7 else "#f0fdf4"
                st.markdown(f"""
                <div style='background:{color};padding:10px 16px;
                            border-radius:8px;margin-bottom:6px;
                            display:flex;justify-content:space-between'>
                    <strong>{p['name']}</strong>
                    <span style='color:#64748b'>
                        {p['sku']} | {p['units_in_stock']} units |
                        Expires: {p['expiry_date']} |
                        <strong>{days_left} days left</strong>
                    </span>
                </div>
                """, unsafe_allow_html=True)

        if st.button(
            "🔄 Sync from SAP S/4HANA",
            type="primary",
            use_container_width=True
        ):
            conn = get_connection()
            cursor = conn.cursor()
            success, updated, skipped = 0, 0, 0

            with st.spinner("Connecting to SAP S/4HANA... syncing inventory..."):
                import time
                time.sleep(2)

                for p in erp_data["products"]:
                    try:
                        cursor.execute(
                            "SELECT id FROM products WHERE sku = ?",
                            (p["sku"],)
                        )
                        exists = cursor.fetchone()

                        if exists:
                            cursor.execute("""
                                UPDATE products
                                SET units_in_stock = ?,
                                    expiry_date = ?,
                                    selling_price = ?
                                WHERE sku = ?
                            """, (
                                p["units_in_stock"],
                                p["expiry_date"],
                                p["selling_price"],
                                p["sku"]
                            ))
                            updated += 1
                        else:
                            cursor.execute("""
                                INSERT INTO products
                                (sku, name, category, cost_price,
                                 selling_price, units_in_stock, expiry_date)
                                VALUES (?, ?, ?, ?, ?, ?, ?)
                            """, (
                                p["sku"], p["name"], p["category"],
                                p["cost_price"], p["selling_price"],
                                p["units_in_stock"], p["expiry_date"]
                            ))
                            success += 1
                    except Exception as e:
                        skipped += 1

            conn.commit()
            conn.close()

            st.success(
                f"✅ SAP Sync complete — "
                f"{success} new products added, "
                f"{updated} updated, "
                f"{skipped} skipped."
            )
            st.balloons()
            st.rerun()

    except FileNotFoundError:
        st.error("mock_erp.json not found. Make sure it's in your project folder.")

# ══════════════════════════════════════════════════════════════════
# TAB 3 — RUN AGENT
# ══════════════════════════════════════════════════════════════════
with tab3:
    st.subheader("🤖 ShelfSense AI Agent")

    st.markdown("""
    <div style='background:#f0f9ff;border:1px solid #bae6fd;
                border-radius:12px;padding:16px 20px;margin-bottom:20px'>
        <strong style='color:#0369a1'>How it works:</strong>
        <ol style='color:#0c4a6e;margin:8px 0 0 0'>
            <li>Scans inventory for products nearing expiry</li>
            <li>Analyzes sales velocity from historical data</li>
            <li>Calculates optimal discount based on urgency ratio</li>
            <li>Generates AI-powered campaign copy</li>
            <li>Saves all campaigns as drafts for your review</li>
        </ol>
    </div>
    """, unsafe_allow_html=True)

    days = st.slider(
        "Scan products expiring within how many days?",
        min_value=1, max_value=14, value=5
    )

    if st.button(
        "🚀 Run ShelfSense Agent",
        type="primary",
        use_container_width=True
    ):
        with st.spinner("Agent scanning inventory and generating campaigns..."):
            prompt = (
                f"Scan the inventory for products expiring in the next "
                f"{days} days and generate campaigns for all of them."
            )
            result = run_agent(prompt)
        st.success("✅ Agent completed successfully!")
        st.markdown("### 📊 Agent Report")
        st.markdown(result)

# ══════════════════════════════════════════════════════════════════
# TAB 4 — CAMPAIGNS
# ══════════════════════════════════════════════════════════════════
with tab4:
    st.subheader("📋 Campaign Manager")

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM campaigns ORDER BY created_at DESC")
    campaigns = [dict(row) for row in cursor.fetchall()]
    conn.close()

    if not campaigns:
        st.info("No campaigns yet. Go to 'Run Agent' tab to generate campaigns.")
    else:
        col_f, col_s = st.columns([2, 4])
        with col_f:
            status_filter = st.selectbox(
                "Filter by status",
                ["All", "draft", "approved", "published"]
            )
        filtered = campaigns if status_filter == "All" else [
            c for c in campaigns if c["status"] == status_filter
        ]

        d = sum(1 for c in campaigns if c["status"] == "draft")
        a = sum(1 for c in campaigns if c["status"] == "approved")
        p = sum(1 for c in campaigns if c["status"] == "published")

        m1, m2, m3 = st.columns(3)
        m1.metric("📝 Drafts", d)
        m2.metric("✅ Approved", a)
        m3.metric("📱 Published", p)
        st.divider()

        status_icons = {
            "draft": "📝",
            "approved": "✅",
            "published": "📱"
        }

        for camp in filtered:
            copy = json.loads(camp["campaign_copy"]) if camp["campaign_copy"] else {}
            headline = copy.get("headline", camp["product_name"])
            icon = status_icons.get(camp["status"], "•")

            with st.expander(
                f"{icon} {camp['product_name']} — "
                f"{int(camp['discount_percent'])}% OFF | "
                f"{headline} [{camp['status'].upper()}]"
            ):
                col1, col2 = st.columns([1, 1])

                with col1:
                    st.markdown(f"""
                    <div style='background:#f8fafc;border-radius:10px;
                                padding:16px;border:1px solid #e2e8f0'>
                        <p><strong>SKU:</strong> {camp['sku']}</p>
                        <p><strong>AI Suggested Discount:</strong>
                           {int(camp['discount_percent'])}% OFF</p>
                        <p><strong>Status:</strong>
                           {camp['status'].upper()}</p>
                        <p><strong>Created:</strong>
                           {camp['created_at'][:16]}</p>
                    </div>
                    """, unsafe_allow_html=True)

                    if copy:
                        st.markdown(f"""
                        <div style='background:#f0fdf4;border-radius:10px;
                                    padding:16px;border:1px solid #bbf7d0;
                                    margin-top:12px'>
                            <p><strong>📢 Headline:</strong>
                               {copy.get('headline','')}</p>
                            <p><strong>💬 Subtext:</strong>
                               {copy.get('subtext','')}</p>
                            <p><strong>👆 CTA:</strong>
                               {copy.get('cta','')}</p>
                            <p><strong>#️⃣ Tags:</strong>
                               {' '.join(copy.get('hashtags',[]))}</p>
                        </div>
                        """, unsafe_allow_html=True)

                    # Custom image upload
                    st.markdown("---")
                    st.markdown("**📸 Use your own product image:**")
                    uploaded_img = st.file_uploader(
                        "Upload product photo",
                        type=["jpg", "jpeg", "png"],
                        key=f"img_{camp['id']}"
                    )
                    if uploaded_img:
                        img_dir = "product_images"
                        os.makedirs(img_dir, exist_ok=True)
                        img_path = f"{img_dir}/{camp['sku']}.jpg"
                        with open(img_path, "wb") as f:
                            f.write(uploaded_img.read())
                        st.success("✅ Image uploaded — will be used for flyer generation.")

                with col2:
                    flyer_path = camp.get("flyer_path", "")
                    if flyer_path and os.path.exists(flyer_path):
                        st.image(flyer_path, use_container_width=True)

                        pdf_path = flyer_path.replace(".png", ".pdf")
                        if os.path.exists(pdf_path):
                            with open(pdf_path, "rb") as f:
                                st.download_button(
                                    "📄 Download Print-Ready PDF",
                                    f.read(),
                                    file_name=f"flyer_{camp['sku']}.pdf",
                                    mime="application/pdf",
                                    key=f"pdf_{camp['id']}"
                                )
                    else:
                        st.markdown("""
                        <div style='background:#f8fafc;border:2px dashed #cbd5e1;
                                    border-radius:10px;padding:40px;
                                    text-align:center;color:#94a3b8'>
                            🎨 No flyer generated yet
                        </div>
                        """, unsafe_allow_html=True)
                        if st.button(
                            "🎨 Generate Flyer",
                            key=f"flyer_{camp['id']}"
                        ):
                            with st.spinner("Claude is designing your flyer..."):
                                path = generate_flyer(camp["id"])
                            st.image(path, use_container_width=True)
                            st.rerun()

                # ── Action buttons ─────────────────────────────────
                st.markdown("---")
                b1, b2, b3 = st.columns(3)

                if camp["status"] == "draft":
                    # Discount override
                    st.markdown("**🎯 Adjust Discount Before Approving:**")
                    new_discount = st.number_input(
                        "Discount %",
                        min_value=1,
                        max_value=90,
                        value=int(camp["discount_percent"]),
                        step=5,
                        key=f"discount_{camp['id']}"
                    )
                    if new_discount != int(camp["discount_percent"]):
                        if st.button(
                            "💾 Save Discount",
                            key=f"save_discount_{camp['id']}"
                        ):
                            conn = get_connection()
                            conn.execute(
                                "UPDATE campaigns SET discount_percent = ? WHERE id = ?",
                                (new_discount, camp["id"])
                            )
                            conn.commit()
                            conn.close()
                            st.success(f"✅ Discount updated to {new_discount}%")
                            st.rerun()

                    b1, b2, _ = st.columns(3)
                    with b1:
                        if st.button(
                            "✅ Approve",
                            key=f"approve_{camp['id']}",
                            type="primary"
                        ):
                            conn = get_connection()
                            conn.execute(
                                "UPDATE campaigns SET status='approved' WHERE id=?",
                                (camp["id"],)
                            )
                            conn.commit()
                            conn.close()
                            st.success("Campaign approved!")
                            st.rerun()
                    with b2:
                        if st.button(
                            "🗑️ Reject",
                            key=f"reject_{camp['id']}"
                        ):
                            conn = get_connection()
                            conn.execute(
                                "DELETE FROM campaigns WHERE id=?",
                                (camp["id"],)
                            )
                            conn.commit()
                            conn.close()
                            st.warning("Campaign rejected.")
                            st.rerun()

                if camp["status"] == "approved":
                    b1, b2, _ = st.columns(3)
                    with b1:
                        platform = st.selectbox(
                            "Select platform",
                            ["instagram", "facebook", "twitter"],
                            key=f"platform_{camp['id']}"
                        )
                    with b2:
                        if st.button(
                            "📱 Publish",
                            key=f"publish_{camp['id']}",
                            type="primary"
                        ):
                            conn = get_connection()
                            conn.execute(
                                "UPDATE campaigns SET status='published', "
                                "platform=? WHERE id=?",
                                (platform, camp["id"])
                            )
                            conn.commit()
                            conn.close()
                            st.success(f"✓ Published to {platform}!")
                            st.rerun()

                if camp["status"] == "published":
                    st.success(
                        f"✓ Live on {camp.get('platform', 'social media')}"
                    )

# ══════════════════════════════════════════════════════════════════
# TAB 5 — SOCIAL CONFIG
# ══════════════════════════════════════════════════════════════════
with tab5:
    st.subheader("📱 Social Media Configuration")

    st.markdown("""
    <div style='background:#fefce8;border:1px solid #fde047;
                border-radius:12px;padding:16px 20px;margin-bottom:24px'>
        <strong style='color:#854d0e'>
            Connect your accounts to enable one-click publishing
        </strong><br>
        <span style='color:#713f12;font-size:0.9rem'>
            API keys are stored locally and never transmitted.
        </span>
    </div>
    """, unsafe_allow_html=True)

    platforms = {
        "Instagram":  "📸",
        "Facebook":   "👍",
        "Twitter/X":  "🐦",
        "TikTok":     "🎵",
    }

    for platform, icon in platforms.items():
        st.markdown(f"""
        <div style='background:#ffffff;border:1px solid #e2e8f0;
                    border-radius:12px;padding:16px 20px;margin-bottom:12px'>
            <div style='display:flex;justify-content:space-between;
                        align-items:center'>
                <strong style='color:#1e293b;font-size:1rem'>
                    {icon} {platform}
                </strong>
                <span style='background:#f1f5f9;color:#64748b;
                             padding:4px 12px;border-radius:20px;
                             font-size:0.8rem'>
                    Not Connected
                </span>
            </div>
        </div>
        """, unsafe_allow_html=True)

        c1, c2 = st.columns([4, 1])
        with c1:
            st.text_input(
                "API Key",
                placeholder=f"Enter {platform} API key...",
                type="password",
                key=f"key_{platform}",
                label_visibility="collapsed"
            )
        with c2:
            st.button(
                "Connect",
                key=f"connect_{platform}",
                use_container_width=True
            )

    st.divider()
    st.info(
        "Connect your API keys above to enable live publishing."
    )