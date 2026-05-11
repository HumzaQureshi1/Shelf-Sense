import anthropic
import cairosvg
import requests
import json
import os
import base64
from database import get_connection
from dotenv import load_dotenv

load_dotenv()

client = anthropic.Anthropic()
UNSPLASH_KEY = os.getenv("UNSPLASH_ACCESS_KEY")


def get_custom_image(sku: str) -> str:
    """Check if a custom product image was uploaded for this SKU."""
    img_dir = "product_images"
    for ext in ["jpg", "jpeg", "png"]:
        path = f"{img_dir}/{sku}.{ext}"
        if os.path.exists(path):
            with open(path, "rb") as f:
                img_b64 = base64.b64encode(f.read()).decode("utf-8")
            print(f"  ✓ Using uploaded image for: {sku}")
            return img_b64
    return None


def fetch_product_image(product_name: str) -> str:
    """Fetch a real product image from Unsplash and return as base64."""
    try:
        search_query = product_name.lower()
        search_query = search_query.replace("organic", "").replace("fresh", "")
        search_query = search_query.replace("1lb", "").replace("12oz", "")
        search_query = search_query.replace("6pk", "").replace("4pk", "").strip()

        url = "https://api.unsplash.com/search/photos"
        params = {
            "query": search_query,
            "per_page": 1,
            "orientation": "squarish",
            "content_filter": "high"
        }
        headers = {"Authorization": f"Client-ID {UNSPLASH_KEY}"}

        response = requests.get(url, params=params, headers=headers)
        data = response.json()

        if data["results"]:
            img_url = data["results"][0]["urls"]["regular"]
            img_response = requests.get(img_url)
            img_b64 = base64.b64encode(img_response.content).decode("utf-8")
            print(f"  ✓ Unsplash image fetched for: {search_query}")
            return img_b64
        else:
            print(f"  ✗ No image found for: {search_query}")
            return None

    except Exception as e:
        print(f"  ✗ Image fetch error: {e}")
        return None


def generate_flyer(campaign_id: int) -> str:
    """Generate a print-quality flyer with real product image."""

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM campaigns WHERE id = ?", (campaign_id,))
    campaign = dict(cursor.fetchone())
    conn.close()

    copy = json.loads(campaign["campaign_copy"]) if campaign["campaign_copy"] else {}
    headline     = copy.get("headline", campaign["product_name"])
    subtext      = copy.get("subtext", "Limited time offer!")
    cta          = copy.get("cta", "Shop Now")
    hashtags     = " ".join(copy.get("hashtags", []))
    discount     = int(campaign["discount_percent"])
    product_name = campaign["product_name"]
    sku          = campaign["sku"]

    # ── Image priority: uploaded → Unsplash ───────────────────────
    print(f"Fetching product image for: {product_name}")
    img_b64 = get_custom_image(sku)
    if not img_b64:
        print(f"  No custom image found, fetching from Unsplash...")
        img_b64 = fetch_product_image(product_name)

    # ── Build image element for SVG ───────────────────────────────
    if img_b64:
        image_element = f'''
        <defs>
            <clipPath id="photoClip">
                <circle cx="540" cy="420" r="220"/>
            </clipPath>
        </defs>
        <circle cx="540" cy="420" r="228" fill="white" opacity="0.15"/>
        <image href="data:image/jpeg;base64,{img_b64}"
               x="320" y="200" width="440" height="440"
               clip-path="url(#photoClip)"
               preserveAspectRatio="xMidYMid slice"/>
        <circle cx="540" cy="420" r="220" fill="none"
                stroke="white" stroke-width="4" opacity="0.4"/>
        '''
    else:
        image_element = f'''
        <circle cx="540" cy="420" r="180" fill="white" opacity="0.1"/>
        <text x="540" y="440" text-anchor="middle"
              font-family="Arial" font-size="120"
              fill="white" opacity="0.3">🛒</text>
        '''

    # ── Claude SVG prompt ─────────────────────────────────────────
    prompt = f"""You are a professional print designer creating a high-quality retail promotional flyer.
Create a stunning A4 print-ready SVG flyer for this product.

Product: {product_name}
Discount: {discount}% OFF
Headline: {headline}
Subtext: {subtext}
CTA: {cta}
Hashtags: {hashtags}

CRITICAL DESIGN RULES:
- viewBox="0 0 2480 3508" (A4 at 300 DPI - print quality)
- Use a rich, vibrant gradient background matching the product (NOT white or light)
- TOP SECTION (0 to 800px): Dark header bar with "ShelfSense" logo left, "{discount}% OFF" badge right
- MIDDLE TOP (800 to 1600px): Leave space for product image (already placed at center)
- MIDDLE BOTTOM (1600 to 2400px): Large discount badge circle, headline text, subtext
- BOTTOM (2400 to 3508px): CTA button, hashtags, footer bar
- Use bold, large typography (minimum 80px for body text, 200px+ for discount)
- Add decorative geometric shapes, circles, and patterns in background
- Discount badge: large filled circle (radius 300px) with "{discount}%" in massive bold font
- CTA button: large rounded rectangle, contrasting color
- Make it look like it belongs in a Whole Foods or Walmart store window
- All text must be clearly readable against the background
- Add subtle texture with overlapping transparent shapes

Return ONLY the raw SVG starting with <svg and ending with </svg>. No markdown."""

    response = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=8000,
        messages=[{"role": "user", "content": prompt}]
    )

    svg_content = response.content[0].text.strip()

    # ── Extract SVG ───────────────────────────────────────────────
    if "<svg" in svg_content and "</svg>" in svg_content:
        start = svg_content.index("<svg")
        end   = svg_content.index("</svg>") + len("</svg>")
        svg_content = svg_content[start:end]
    else:
        raise ValueError("Claude did not return valid SVG content")

    # ── Inject product image into SVG ─────────────────────────────
    if "<svg" in svg_content:
        insert_pos = svg_content.find(">", svg_content.find("<svg")) + 1
        svg_content = (
            svg_content[:insert_pos]
            + image_element
            + svg_content[insert_pos:]
        )

    # ── Save files ────────────────────────────────────────────────
    os.makedirs("flyers", exist_ok=True)
    svg_path = f"flyers/campaign_{campaign_id}_{sku}.svg"
    png_path = f"flyers/campaign_{campaign_id}_{sku}.png"
    pdf_path = f"flyers/campaign_{campaign_id}_{sku}.pdf"

    with open(svg_path, "w") as f:
        f.write(svg_content)

    # High quality PNG for UI preview
    cairosvg.svg2png(
        url=svg_path,
        write_to=png_path,
        output_width=1240,
        output_height=1754
    )

    # Print quality PDF
    cairosvg.svg2pdf(
        url=svg_path,
        write_to=pdf_path
    )

    # ── Update DB with flyer path ─────────────────────────────────
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE campaigns SET flyer_path = ? WHERE id = ?",
        (png_path, campaign_id)
    )
    conn.commit()
    conn.close()

    print(f"✓ PNG saved: {png_path}")
    print(f"✓ PDF saved: {pdf_path}")
    return png_path


if __name__ == "__main__":
    for campaign_id in [40, 41, 42]:
        print(f"\nGenerating flyer for campaign {campaign_id}...")
        path = generate_flyer(campaign_id)
        print(f"Done: {path}")