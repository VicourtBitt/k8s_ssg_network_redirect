"""HTTP routes of the mock CMS."""
from flask import Blueprint, abort, current_app, jsonify, render_template, request

from cms.catalog import find_product

storefront = Blueprint("storefront", __name__)
admin = Blueprint("admin", __name__, url_prefix="/admin")


@storefront.before_app_request
def inject_faults():
    """Fail storefront requests when a fault is active.

    /healthz and /admin are exempt on purpose: a shallow liveness probe that
    keeps answering 200 while every page returns 500 is exactly the blind
    spot this project covers.
    """
    if request.path == "/healthz" or request.path.startswith("/admin"):
        return None
    settings = current_app.config["SETTINGS"]
    if settings.missing_core_settings:
        missing = ", ".join(settings.missing_core_settings)
        abort(500, description=f"missing core settings: {missing}")
    reason = current_app.config["FAULTS"].failure_reason()
    if reason:
        abort(500, description=reason)
    return None


@storefront.get("/")
def home():
    return render_template("home.html", products=current_app.config["PRODUCTS"],
                           site_name=current_app.config["SETTINGS"].site_name)


@storefront.get("/products/<slug>")
def product_detail(slug):
    product = find_product(current_app.config["PRODUCTS"], slug)
    if product is None:
        abort(404)
    return render_template("product.html", product=product,
                           site_name=current_app.config["SETTINGS"].site_name)


@storefront.get("/api/products")
def product_list():
    return jsonify(current_app.config["PRODUCTS"])


@storefront.get("/healthz")
def healthz():
    return jsonify(status="ok")


@admin.get("/fault")
def fault_status():
    return jsonify(current_app.config["FAULTS"].status())


@admin.post("/fault")
def fault_enable():
    payload = request.get_json(silent=True) or {}
    current_app.config["FAULTS"].force(payload.get("reason", "forced outage"))
    return jsonify(current_app.config["FAULTS"].status())


@admin.delete("/fault")
def fault_disable():
    current_app.config["FAULTS"].clear()
    return jsonify(current_app.config["FAULTS"].status())


def render_server_error(error):
    current_app.logger.error("500 Internal Server Error: %s", error.description)
    return render_template("error.html", reason=error.description), 500
