import re
from flask import Blueprint, request, jsonify, g
from flask_jwt_extended import create_access_token, create_refresh_token, jwt_required, get_jwt_identity
from app import db
from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.middleware.auth import login_required, admin_required

auth_bp = Blueprint("auth", __name__)


def _slugify(text):
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    return re.sub(r"^-+|-+$", "", text)


@auth_bp.route("/register-tenant", methods=["POST"])
def register_tenant():
    """
    Register a new tenant and create the first Admin user.
    Public endpoint — no auth required.

    Body: { tenant_name, admin_name, admin_email, admin_password }
    """
    data = request.get_json()
    required = ["tenant_name", "admin_name", "admin_email", "admin_password"]
    if not all(data.get(f) for f in required):
        return jsonify({"error": f"Fields required: {', '.join(required)}"}), 400

    slug = _slugify(data["tenant_name"])
    if Tenant.query.filter_by(slug=slug).first():
        return jsonify({"error": "A tenant with this name already exists"}), 409

    if len(data["admin_password"]) < 8:
        return jsonify({"error": "Password must be at least 8 characters"}), 400

    tenant = Tenant(name=data["tenant_name"], slug=slug)
    db.session.add(tenant)
    db.session.flush()  # get tenant.id

    admin = User(
        tenant_id=tenant.id,
        name=data["admin_name"],
        email=data["admin_email"].lower().strip(),
        role=UserRole.ADMIN,
    )
    admin.set_password(data["admin_password"])
    db.session.add(admin)
    db.session.commit()

    access_token = create_access_token(identity=admin.id)
    refresh_token = create_refresh_token(identity=admin.id)

    return jsonify({
        "message": "Tenant and admin account created successfully",
        "tenant": tenant.to_dict(),
        "user": admin.to_dict(),
        "access_token": access_token,
        "refresh_token": refresh_token,
    }), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    """
    Login with email and password.
    Body: { email, password }
    """
    data = request.get_json()
    if not data.get("email") or not data.get("password"):
        return jsonify({"error": "Email and password are required"}), 400

    user = User.query.filter_by(email=data["email"].lower().strip()).first()
    if not user or not user.check_password(data["password"]):
        return jsonify({"error": "Invalid email or password"}), 401

    if not user.is_active:
        return jsonify({"error": "Account is inactive. Contact your administrator."}), 403

    if not user.tenant.is_active:
        return jsonify({"error": "Your organization account is inactive."}), 403

    access_token = create_access_token(identity=user.id)
    refresh_token = create_refresh_token(identity=user.id)

    return jsonify({
        "message": "Login successful",
        "user": user.to_dict(),
        "access_token": access_token,
        "refresh_token": refresh_token,
    }), 200


@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    """Obtain a new access token using a refresh token."""
    identity = get_jwt_identity()
    access_token = create_access_token(identity=identity)
    return jsonify({"access_token": access_token}), 200


@auth_bp.route("/me", methods=["GET"])
@login_required
def me():
    """Return the currently authenticated user's profile."""
    return jsonify({"user": g.current_user.to_dict()}), 200


@auth_bp.route("/users", methods=["POST"])
@login_required
@admin_required
def create_user():
    """
    Admin only: create a new user (HR or Employee) within the same tenant.
    Body: { name, email, password, role }
    """
    data = request.get_json()
    required = ["name", "email", "password", "role"]
    if not all(data.get(f) for f in required):
        return jsonify({"error": f"Fields required: {', '.join(required)}"}), 400

    if data["role"] not in UserRole.ALL:
        return jsonify({"error": f"Invalid role. Allowed: {', '.join(UserRole.ALL)}"}), 400

    if len(data["password"]) < 8:
        return jsonify({"error": "Password must be at least 8 characters"}), 400

    tenant_id = g.current_user.tenant_id
    email = data["email"].lower().strip()

    if User.query.filter_by(tenant_id=tenant_id, email=email).first():
        return jsonify({"error": "A user with this email already exists in your organization"}), 409

    user = User(
        tenant_id=tenant_id,
        name=data["name"],
        email=email,
        role=data["role"],
    )
    user.set_password(data["password"])
    db.session.add(user)
    db.session.commit()

    return jsonify({"message": "User created successfully", "user": user.to_dict()}), 201


@auth_bp.route("/users", methods=["GET"])
@login_required
@admin_required
def list_users():
    """Admin only: list all users in the tenant."""
    tenant_id = g.current_user.tenant_id
    users = User.query.filter_by(tenant_id=tenant_id).all()
    return jsonify({"users": [u.to_dict() for u in users]}), 200


@auth_bp.route("/users/<int:user_id>", methods=["PATCH"])
@login_required
@admin_required
def update_user(user_id):
    """
    Admin only: update a user's role or active status within the tenant.
    Body: { role?, is_active? }
    """
    tenant_id = g.current_user.tenant_id
    user = User.query.filter_by(id=user_id, tenant_id=tenant_id).first()
    if not user:
        return jsonify({"error": "User not found"}), 404

    data = request.get_json()
    if "role" in data:
        if data["role"] not in UserRole.ALL:
            return jsonify({"error": f"Invalid role. Allowed: {', '.join(UserRole.ALL)}"}), 400
        user.role = data["role"]
    if "is_active" in data:
        user.is_active = bool(data["is_active"])

    db.session.commit()
    return jsonify({"message": "User updated successfully", "user": user.to_dict()}), 200
