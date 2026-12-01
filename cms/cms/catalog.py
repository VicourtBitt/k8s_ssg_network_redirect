"""Product catalog owned by the CMS (the source of truth)."""
import json
from pathlib import Path


def load_products(path):
    with Path(path).open(encoding="utf-8") as handle:
        return json.load(handle)


def find_product(products, slug):
    return next((product for product in products if product["slug"] == slug), None)
