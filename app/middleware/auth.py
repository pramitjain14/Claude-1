from functools import wraps
from flask import jsonify, g
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from app.models.user import User, UserRole


def get_current_user():
    """Retrieve the authenticated user from the JWT identity."""
    identity = get_jwt_identity()
    return User.query.get(identity)


def login_required(f):
    """Decorator: require a valid JWT token."""

    @wraps(f)
    def decorated(*args, **kwargs):
        verify_jwt_in_request()
        user = get_current_user()
        if not user or not user.is_active:
            return jsonify({"error": "User not found or inactive"}), 401
        g.current_user = user
        return f(*args, **kwargs)

    return decorated


def hr_or_admin_required(f):
    """Decorator: require HR or Admin role."""

    @wraps(f)
    def decorated(*args, **kwargs):
        verify_jwt_in_request()
        user = get_current_user()
        if not user or not user.is_active:
            return jsonify({"error": "User not found or inactive"}), 401
        if not user.can_manage_attendance():
            return jsonify({"error": "Access denied. HR or Admin role required."}), 403
        g.current_user = user
        return f(*args, **kwargs)

    return decorated


def admin_required(f):
    """Decorator: require Admin role."""

    @wraps(f)
    def decorated(*args, **kwargs):
        verify_jwt_in_request()
        user = get_current_user()
        if not user or not user.is_active:
            return jsonify({"error": "User not found or inactive"}), 401
        if not user.is_admin():
            return jsonify({"error": "Access denied. Admin role required."}), 403
        g.current_user = user
        return f(*args, **kwargs)

    return decorated


def tenant_isolation(f):
    """
    Decorator: ensure the current user's tenant_id matches the resource being accessed.
    The decorated function must accept tenant_id as a URL parameter.
    """

    @wraps(f)
    def decorated(*args, **kwargs):
        user = g.get("current_user")
        if user and "tenant_id" in kwargs:
            if user.tenant_id != kwargs["tenant_id"]:
                return jsonify({"error": "Access denied. Tenant mismatch."}), 403
        return f(*args, **kwargs)

    return decorated
