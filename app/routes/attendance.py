from datetime import date, datetime
from flask import Blueprint, request, jsonify, g
from sqlalchemy.exc import IntegrityError
from app import db
from app.models.attendance import Attendance, AttendanceStatus
from app.models.employee import Employee
from app.middleware.auth import login_required, hr_or_admin_required

attendance_bp = Blueprint("attendance", __name__)


def _parse_date(date_str):
    """Parse a date string in YYYY-MM-DD format."""
    try:
        return date.fromisoformat(date_str)
    except (ValueError, TypeError):
        return None


@attendance_bp.route("/mark", methods=["POST"])
@login_required
@hr_or_admin_required
def mark_attendance():
    """
    HR/Admin: manually mark attendance for one employee.

    Body: { employee_id, date (YYYY-MM-DD), status, notes? }
    Statuses: present | absent | late | half_day | on_leave
    """
    data = request.get_json()
    required = ["employee_id", "date", "status"]
    if not all(data.get(f) for f in required):
        return jsonify({"error": f"Fields required: {', '.join(required)}"}), 400

    if data["status"] not in AttendanceStatus.ALL:
        return jsonify({
            "error": f"Invalid status. Allowed: {', '.join(AttendanceStatus.ALL)}"
        }), 400

    attendance_date = _parse_date(data["date"])
    if not attendance_date:
        return jsonify({"error": "Invalid date format. Use YYYY-MM-DD"}), 400

    tenant_id = g.current_user.tenant_id

    # Ensure employee belongs to the same tenant
    employee = Employee.query.filter_by(
        id=data["employee_id"], tenant_id=tenant_id
    ).first()
    if not employee:
        return jsonify({"error": "Employee not found"}), 404

    if not employee.is_active:
        return jsonify({"error": "Cannot mark attendance for an inactive employee"}), 400

    existing = Attendance.query.filter_by(
        tenant_id=tenant_id,
        employee_id=employee.id,
        date=attendance_date,
    ).first()

    if existing:
        return jsonify({
            "error": "Attendance already marked for this employee on this date. Use PATCH to edit.",
            "attendance": existing.to_dict(),
        }), 409

    attendance = Attendance(
        tenant_id=tenant_id,
        employee_id=employee.id,
        date=attendance_date,
        status=data["status"],
        notes=data.get("notes"),
        marked_by_id=g.current_user.id,
    )
    db.session.add(attendance)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Attendance already exists for this date"}), 409

    return jsonify({
        "message": "Attendance marked successfully",
        "attendance": attendance.to_dict(),
    }), 201


@attendance_bp.route("/mark-bulk", methods=["POST"])
@login_required
@hr_or_admin_required
def mark_attendance_bulk():
    """
    HR/Admin: mark attendance for multiple employees on the same date.

    Body: {
        date (YYYY-MM-DD),
        records: [{ employee_id, status, notes? }, ...]
    }
    """
    data = request.get_json()
    if not data.get("date") or not data.get("records"):
        return jsonify({"error": "Fields required: date, records"}), 400

    attendance_date = _parse_date(data["date"])
    if not attendance_date:
        return jsonify({"error": "Invalid date format. Use YYYY-MM-DD"}), 400

    tenant_id = g.current_user.tenant_id
    results = {"created": [], "updated": [], "errors": []}

    for record in data["records"]:
        if not record.get("employee_id") or not record.get("status"):
            results["errors"].append({
                "record": record,
                "error": "employee_id and status are required",
            })
            continue

        if record["status"] not in AttendanceStatus.ALL:
            results["errors"].append({
                "record": record,
                "error": f"Invalid status: {record['status']}",
            })
            continue

        employee = Employee.query.filter_by(
            id=record["employee_id"], tenant_id=tenant_id, is_active=True
        ).first()
        if not employee:
            results["errors"].append({
                "record": record,
                "error": "Employee not found or inactive",
            })
            continue

        existing = Attendance.query.filter_by(
            tenant_id=tenant_id,
            employee_id=employee.id,
            date=attendance_date,
        ).first()

        if existing:
            # Update existing record
            existing.status = record["status"]
            if "notes" in record:
                existing.notes = record["notes"]
            existing.marked_by_id = g.current_user.id
            results["updated"].append(existing.to_dict())
        else:
            attendance = Attendance(
                tenant_id=tenant_id,
                employee_id=employee.id,
                date=attendance_date,
                status=record["status"],
                notes=record.get("notes"),
                marked_by_id=g.current_user.id,
            )
            db.session.add(attendance)
            db.session.flush()
            results["created"].append(attendance.to_dict())

    db.session.commit()
    return jsonify({
        "message": "Bulk attendance processed",
        "date": data["date"],
        "results": results,
    }), 200


@attendance_bp.route("/<int:attendance_id>", methods=["PATCH"])
@login_required
@hr_or_admin_required
def edit_attendance(attendance_id):
    """
    HR/Admin: edit an existing attendance record.

    Body: { status?, notes? }
    """
    tenant_id = g.current_user.tenant_id
    attendance = Attendance.query.filter_by(
        id=attendance_id, tenant_id=tenant_id
    ).first()
    if not attendance:
        return jsonify({"error": "Attendance record not found"}), 404

    data = request.get_json()

    if "status" in data:
        if data["status"] not in AttendanceStatus.ALL:
            return jsonify({
                "error": f"Invalid status. Allowed: {', '.join(AttendanceStatus.ALL)}"
            }), 400
        attendance.status = data["status"]

    if "notes" in data:
        attendance.notes = data["notes"]

    # Track who last edited
    attendance.marked_by_id = g.current_user.id
    db.session.commit()

    return jsonify({
        "message": "Attendance updated successfully",
        "attendance": attendance.to_dict(),
    }), 200


@attendance_bp.route("/<int:attendance_id>", methods=["GET"])
@login_required
def get_attendance(attendance_id):
    """Get a single attendance record."""
    tenant_id = g.current_user.tenant_id
    attendance = Attendance.query.filter_by(
        id=attendance_id, tenant_id=tenant_id
    ).first()
    if not attendance:
        return jsonify({"error": "Attendance record not found"}), 404
    return jsonify({"attendance": attendance.to_dict()}), 200


@attendance_bp.route("/", methods=["GET"])
@login_required
def list_attendance():
    """
    List attendance records with filters.

    Query params:
      - date         : YYYY-MM-DD (specific day)
      - from_date    : YYYY-MM-DD (range start)
      - to_date      : YYYY-MM-DD (range end)
      - employee_id  : filter by employee
      - department   : filter by department
      - status       : filter by attendance status
    """
    tenant_id = g.current_user.tenant_id

    query = (
        Attendance.query
        .join(Employee, Attendance.employee_id == Employee.id)
        .filter(Attendance.tenant_id == tenant_id)
    )

    # Date filters
    date_str = request.args.get("date")
    from_date_str = request.args.get("from_date")
    to_date_str = request.args.get("to_date")

    if date_str:
        d = _parse_date(date_str)
        if not d:
            return jsonify({"error": "Invalid date format. Use YYYY-MM-DD"}), 400
        query = query.filter(Attendance.date == d)
    else:
        if from_date_str:
            fd = _parse_date(from_date_str)
            if not fd:
                return jsonify({"error": "Invalid from_date format. Use YYYY-MM-DD"}), 400
            query = query.filter(Attendance.date >= fd)
        if to_date_str:
            td = _parse_date(to_date_str)
            if not td:
                return jsonify({"error": "Invalid to_date format. Use YYYY-MM-DD"}), 400
            query = query.filter(Attendance.date <= td)

    if request.args.get("employee_id"):
        query = query.filter(Attendance.employee_id == int(request.args["employee_id"]))

    if request.args.get("department"):
        query = query.filter(Employee.department == request.args["department"])

    if request.args.get("status"):
        status = request.args["status"]
        if status not in AttendanceStatus.ALL:
            return jsonify({
                "error": f"Invalid status. Allowed: {', '.join(AttendanceStatus.ALL)}"
            }), 400
        query = query.filter(Attendance.status == status)

    records = query.order_by(Attendance.date.desc(), Employee.name).all()

    return jsonify({
        "attendance": [r.to_dict() for r in records],
        "total": len(records),
    }), 200


@attendance_bp.route("/summary", methods=["GET"])
@login_required
def attendance_summary():
    """
    Summary of attendance for a date range.

    Query params: from_date, to_date, employee_id?
    Returns counts of each status.
    """
    tenant_id = g.current_user.tenant_id

    from_date_str = request.args.get("from_date")
    to_date_str = request.args.get("to_date")

    if not from_date_str or not to_date_str:
        return jsonify({"error": "from_date and to_date are required"}), 400

    from_date = _parse_date(from_date_str)
    to_date = _parse_date(to_date_str)

    if not from_date or not to_date:
        return jsonify({"error": "Invalid date format. Use YYYY-MM-DD"}), 400

    query = Attendance.query.filter(
        Attendance.tenant_id == tenant_id,
        Attendance.date >= from_date,
        Attendance.date <= to_date,
    )

    if request.args.get("employee_id"):
        query = query.filter(Attendance.employee_id == int(request.args["employee_id"]))

    records = query.all()

    summary = {status: 0 for status in AttendanceStatus.ALL}
    for r in records:
        summary[r.status] = summary.get(r.status, 0) + 1

    return jsonify({
        "from_date": from_date_str,
        "to_date": to_date_str,
        "total_records": len(records),
        "summary": summary,
    }), 200


@attendance_bp.route("/employee/<int:employee_id>", methods=["GET"])
@login_required
def employee_attendance(employee_id):
    """
    Get all attendance records for a specific employee.

    Query params: from_date?, to_date?
    """
    tenant_id = g.current_user.tenant_id

    employee = Employee.query.filter_by(id=employee_id, tenant_id=tenant_id).first()
    if not employee:
        return jsonify({"error": "Employee not found"}), 404

    query = Attendance.query.filter_by(tenant_id=tenant_id, employee_id=employee_id)

    from_date = _parse_date(request.args.get("from_date", ""))
    to_date = _parse_date(request.args.get("to_date", ""))

    if from_date:
        query = query.filter(Attendance.date >= from_date)
    if to_date:
        query = query.filter(Attendance.date <= to_date)

    records = query.order_by(Attendance.date.desc()).all()

    summary = {status: 0 for status in AttendanceStatus.ALL}
    for r in records:
        summary[r.status] = summary.get(r.status, 0) + 1

    return jsonify({
        "employee": employee.to_dict(),
        "attendance": [r.to_dict() for r in records],
        "total": len(records),
        "summary": summary,
    }), 200
