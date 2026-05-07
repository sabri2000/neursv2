# dashboard/__init__.py
from flask import Blueprint

dashboard_bp = Blueprint('dashboard', __name__, url_prefix='/admin')

from dashboard import routes, data, charts