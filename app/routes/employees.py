from datetime import date
from flask import Blueprint, request, jsonify, g
from app import db
from app.models.employee import Employee
from app.middleware.auth import login_required, hr_or_admin_required

employees_bp = Blueprint("employees", __name__)


@employees_bp.route("/", methods=["POST"])
@login_required
@hr_or_admin_required
def create_employee():
    """
    HR/Admin: add a new employee to the tenant.

    Body: { employee_code, name, email, department?, designation?, date_of_joining? }
    """
    data = request.get_json()
    required = ["employee_code", "name", "email"]
    if not all(data.get(f) for f in required):
        return jsonify({"error": f"Fields required: {', '.join(required)}"}), 400

    tenant_id = g.current_user.tenant_id

    if Employee.query.filter_by(tenant_id=tenant_id, employee_code=data["employee_code"]).first():
        return jsonify({"error": "Employee code already exists in your organization"}), 409

    if Employee.query.filter_by(tenant_id=tenant_id, email=data["email"].lower().strip()).first():
        return jsonify({"error": "An employee with this email already exists"}), 409

    doj = None
    if data.get("date_of_joining"):
        try:
            doj = date.fromisoformat(data["date_of_joining"])
        except ValueError:
            return jsonify({"error": "Invalid date_of_joining format. Use YYYY-MM-DD"}), 400

    employee = Employee(
        tenant_id=tenant_id,
        employee_code=data["employee_code"].strip().upper(),
        name=data["name"].strip(),
        email=data["email"].lower().strip(),
        department=data.get("department"),
        designation=data.get("designation"),
        date_of_joining=doj,
    )
    db.session.add(employee)
    db.session.commit()

    return jsonify({"message": "Employee added successfully", "employee": employee.to_dict()}), 201


@employees_bp.route("/", methods=["GET"])
@login_required
def list_employees():
    """
    List all employees in the current tenant.
    Query params: department, is_active (true/false)
    """
    tenant_id = g.current_user.tenant_id
    query = Employee.query.filter_by(tenant_id=tenant_id)

    if request.args.get("department"):
        query = query.filter_by(department=request.args["department"])

    is_active = request.args.get("is_active")
    if is_active is not None:
        query = query.filter_by(is_active=is_active.lower() == "true")

    employees = query.order_by(Employee.name).all()
    return jsonify({"employees": [e.to_dict() for e in employees], "total": len(employees)}), 200


@employees_bp.route("/<int:employee_id>", methods=["GET"])
@login_required
def get_employee(employee_id):
    """Get a single employee by ID (within the current tenant)."""
    tenant_id = g.current_user.tenant_id
    employee = Employee.query.filter_by(id=employee_id, tenant_id=tenant_id).first()
    if not employee:
        return jsonify({"error": "Employee not found"}), 404
    return jsonify({"employee": employee.to_dict()}), 200


@employees_bp.route("/<int:employee_id>", methods=["PATCH"])
@login_required
@hr_or_admin_required
def update_employee(employee_id):
    """
    HR/Admin: update employee details.

    Body: { name?, email?, department?, designation?, date_of_joining?, is_active? }
    """
    tenant_id = g.current_user.tenant_id
    employee = Employee.query.filter_by(id=employee_id, tenant_id=tenant_id).first()
    if not employee:
        return jsonify({"error": "Employee not found"}), 404

    data = request.get_json()

    if "name" in data:
        employee.name = data["name"].strip()
    if "email" in data:
        new_email = data["email"].lower().strip()
        existing = Employee.query.filter_by(tenant_id=tenant_id, email=new_email).first()
        if existing and existing.id != employee_id:
            return jsonify({"error": "Email already in use by another employee"}), 409
        employee.email = new_email
    if "department" in data:
        employee.department = data["department"]
    if "designation" in data:
        employee.designation = data["designation"]
    if "is_active" in data:
        employee.is_active = bool(data["is_active"])
    if "date_of_joining" in data:
        try:
            employee.date_of_joining = date.fromisoformat(data["date_of_joining"])
        except ValueError:
            return jsonify({"error": "Invalid date_of_joining format. Use YYYY-MM-DD"}), 400

    db.session.commit()
    return jsonify({"message": "Employee updated successfully", "employee": employee.to_dict()}), 200


@employees_bp.route("/<int:employee_id>", methods=["DELETE"])
@login_required
@hr_or_admin_required
def deactivate_employee(employee_id):
    """
    HR/Admin: deactivate (soft-delete) an employee.
    This preserves historical attendance data.
    """
    tenant_id = g.current_user.tenant_id
    employee = Employee.query.filter_by(id=employee_id, tenant_id=tenant_id).first()
    if not employee:
        return jsonify({"error": "Employee not found"}), 404

    employee.is_active = False
    db.session.commit()
    return jsonify({"message": "Employee deactivated successfully"}), 200
