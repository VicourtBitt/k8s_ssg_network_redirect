"""Entry point: build the static fallback site from Elasticsearch.

Usage: python -m ssg.generate
"""
import sys

from ssg.config import load_settings
from ssg.render import render_site
from ssg.source import fetch_products, wait_for_index


def main():
    settings = load_settings()
    wait_for_index(settings.elasticsearch_url, settings.elasticsearch_index,
                   settings.es_wait_seconds)
    products = fetch_products(settings.elasticsearch_url, settings.elasticsearch_index,
                              settings.max_products)
    written = render_site(products, settings)
    print(f"generated {len(written)} files for {len(products)} products in {settings.output_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
