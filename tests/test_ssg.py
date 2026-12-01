import json
from datetime import datetime, timezone

from ssg.config import load_settings
from ssg.render import alt_channel_link, render_site

PRODUCTS = [
    {"slug": "aurora-sneaker", "name": "Aurora Sneaker", "category": "Footwear", "price": 349.9,
     "currency": "BRL", "stock": 3, "description": "Nice", "image_url": "http://img/a"},
    {"slug": "orbit-watch", "name": "Orbit Watch", "category": "Accessories", "price": 1299.0,
     "currency": "BRL", "stock": 0, "description": "GPS", "image_url": "http://img/b"},
]


def test_alt_channel_link_encodes_product():
    assert alt_channel_link("https://wa.me/1?text={product}", "Aurora Sneaker") == \
        "https://wa.me/1?text=Aurora%20Sneaker"


def test_render_site_writes_index_products_and_meta(tmp_path):
    settings = load_settings({"SSG_OUTPUT_DIR": str(tmp_path / "site"),
                              "ALT_CHANNEL_URL": "https://shop.example/{product}"})
    render_site(PRODUCTS, settings, now=datetime(2026, 1, 1, tzinfo=timezone.utc))
    site = tmp_path / "site"
    index = (site / "index.html").read_text()
    assert "under maintenance" in index
    assert "https://shop.example/Aurora%20Sneaker" in index
    assert "Out of stock" in index
    assert (site / "products" / "aurora-sneaker.html").exists()
    assert json.loads((site / "fallback.json").read_text()) == {
        "generated_at": "2026-01-01 00:00 UTC", "products": 2}


def test_render_site_escapes_html(tmp_path):
    settings = load_settings({"SSG_OUTPUT_DIR": str(tmp_path / "site")})
    evil = [{**PRODUCTS[0], "name": "<script>x</script>"}]
    render_site(evil, settings)
    assert "<script>x</script>" not in (tmp_path / "site" / "index.html").read_text()


def test_render_site_keeps_output_dir_and_drops_stale_files(tmp_path):
    site = tmp_path / "site"
    (site / "products").mkdir(parents=True)
    (site / "products" / "removed-product.html").write_text("stale")
    render_site(PRODUCTS, load_settings({"SSG_OUTPUT_DIR": str(site)}))
    assert site.is_dir()
    assert not (site / "products" / "removed-product.html").exists()
