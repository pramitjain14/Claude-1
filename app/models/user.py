from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from app import db


class UserRole:
    ADMIN = "admin"
    HR = "hr"
    EMPLOYEE = "employee"

    ALL = [ADMIN, HR, EMPLOYEE]
    # Roles that can mark/edit attendance
    ATTENDANCE_MANAGERS = [ADMIN, HR]


class User(db.Model):
    """System user belonging to a tenant with a specific role."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    tenant_id = db.Column(db.Integer, db.ForeignKey("tenants.id"), nullable=False, index=True)
    name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255), nullable=False)
    password_hash = db.Column(db.String(512), nullable=False)
    role = db.Column(db.String(50), nullable=False, default=UserRole.EMPLOYEE)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Unique email per tenant
    __table_args__ = (db.UniqueConstraint("tenant_id", "email", name="uq_user_tenant_email"),)

    # Relationships
    tenant = db.relationship("Tenant", back_populates="users")
    marked_attendances = db.relationship(
        "Attendance", foreign_keys="Attendance.marked_by_id", back_populates="marked_by"
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def can_manage_attendance(self):
        return self.role in UserRole.ATTENDANCE_MANAGERS

    def is_admin(self):
        return self.role == UserRole.ADMIN

    def to_dict(self):
        return {
            "id": self.id,
            "tenant_id": self.tenant_id,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat(),
        }

    def __repr__(self):
        return f"<User {self.email} [{self.role}]>"
