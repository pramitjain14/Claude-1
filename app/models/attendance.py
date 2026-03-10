from datetime import datetime, timezone
from app import db


class AttendanceStatus:
    PRESENT = "present"
    ABSENT = "absent"
    LATE = "late"
    HALF_DAY = "half_day"
    ON_LEAVE = "on_leave"

    ALL = [PRESENT, ABSENT, LATE, HALF_DAY, ON_LEAVE]


class Attendance(db.Model):
    """Attendance record for an employee on a specific date."""

    __tablename__ = "attendances"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False, index=True)
    employee_id = db.Column(db.Integer, db.ForeignKey("employees.id"), nullable=False, index=True)
    date = db.Column(db.Date, nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default=AttendanceStatus.ABSENT)
    notes = db.Column(db.Text, nullable=True)
    marked_by_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # One attendance record per employee per day per tenant
    __table_args__ = (
        db.UniqueConstraint(
            "tenant_id", "employee_id", "date", name="uq_attendance_employee_date"
        ),
    )

    # Relationships
    employee = db.relationship("Employee", back_populates="attendances")
    marked_by = db.relationship(
        "User", foreign_keys=[marked_by_id], back_populates="marked_attendances"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "tenant_id": self.tenant_id,
            "employee_id": self.employee_id,
            "employee_name": self.employee.name if self.employee else None,
            "employee_code": self.employee.employee_code if self.employee else None,
            "date": self.date.isoformat(),
            "status": self.status,
            "notes": self.notes,
            "marked_by_id": self.marked_by_id,
            "marked_by_name": self.marked_by.name if self.marked_by else None,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

    def __repr__(self):
        return f"<Attendance employee={self.employee_id} date={self.date} status={self.status}>"
