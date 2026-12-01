"""Render the fallback site from a list of products."""
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from jinja2 import Environment, FileSystemLoader, select_autoescape

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"


def build_environment():
    return Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=select_autoescape(["html"]),
    )


def alt_channel_link(url_template, product_name):
    return url_template.replace("{product}", quote(product_name))


def decorate(products, settings):
    """Attach the alternative sales-channel link to every product."""
    return [
        {**product, "buy_url": alt_channel_link(settings.alt_channel_url, product["name"])}
        for product in products
    ]


def clear_directory(path):
    """Empty `path` without removing it (it is usually a mounted volume)."""
    path.mkdir(parents=True, exist_ok=True)
    for child in path.iterdir():
        if child.is_dir() and not child.is_symlink():
            shutil.rmtree(child)
        else:
            child.unlink()


def write_page(path, html):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")


def render_site(products, settings, now=None):
    """Write the site into settings.output_dir and return the file list."""
    generated_at = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%d %H:%M UTC")
    output = Path(settings.output_dir)
    clear_directory(output)
    env = build_environment()
    items = decorate(products, settings)
    context = {
        "site_name": settings.site_name,
        "alt_channel_label": settings.alt_channel_label,
        "alt_channel_home": alt_channel_link(settings.alt_channel_url, settings.site_name),
        "support_email": settings.support_email,
        "generated_at": generated_at,
    }
    written = []
    index_path = output / "index.html"
    write_page(index_path, env.get_template("index.html").render(products=items, **context))
    written.append(index_path)
    for product in items:
        page = output / "products" / f"{product['slug']}.html"
        write_page(page, env.get_template("product.html").render(product=product, **context))
        written.append(page)
    meta = output / "fallback.json"
    write_page(meta, json.dumps({"generated_at": generated_at, "products": len(items)}))
    written.append(meta)
    return written
