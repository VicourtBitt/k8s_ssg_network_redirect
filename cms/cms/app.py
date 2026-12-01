"""Flask application factory for the mock CMS."""
from flask import Flask

from cms.catalog import load_products
from cms.config import load_settings
from cms.faults import FaultInjector
from cms.routes import admin, render_server_error, storefront


def create_app(settings=None):
    settings = settings or load_settings()
    app = Flask(__name__)
    app.config["SETTINGS"] = settings
    app.config["PRODUCTS"] = load_products(settings.catalog_path)
    app.config["FAULTS"] = FaultInjector(
        mode=settings.fault_mode,
        rate=settings.fault_rate,
        healthy_seconds=settings.fault_healthy_seconds,
        failing_seconds=settings.fault_failing_seconds,
    )
    app.register_blueprint(storefront)
    app.register_blueprint(admin)
    app.register_error_handler(500, render_server_error)
    return app
