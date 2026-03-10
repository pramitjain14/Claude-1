from flask import Blueprint, jsonify, g
from app.models.tenant import Tenant
from app.middleware.auth import login_required, admin_required

tenants_bp = Blueprint("tenants", __name__)


@tenants_bp.route("/current", methods=["GET"])
@login_required
def get_current_tenant():
    """Return the current user's tenant details."""
    tenant = Tenant.query.get(g.current_user.tenant_id)
    if not tenant:
        return jsonify({"error": "Tenant not found"}), 404
    return jsonify({"tenant": tenant.to_dict()}), 200
