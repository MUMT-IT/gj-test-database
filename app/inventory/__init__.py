"""Inventory application package."""
from flask import Blueprint

inventory_bp = Blueprint(
    "inventory", __name__, url_prefix="/inventory", template_folder="templates"
)

from . import models  # noqa: E402,F401
from . import routes  # noqa: E402,F401
