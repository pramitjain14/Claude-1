# Multi-Tenant Attendance System

A REST API for managing employee attendance across multiple organizations (tenants). HR and Admin users can add employees and manually mark/edit daily attendance.

---

## Features

- **Multi-tenancy** — each organization's data is fully isolated
- **Role-based access** — Admin, HR, and Employee roles
- **Employee management** — add, update, and deactivate employees
- **Manual attendance marking** — mark present / absent / late / half-day / on-leave
- **Bulk attendance** — mark multiple employees at once for a given date
- **Edit attendance** — HR/Admin can correct any past records
- **Filtering & summary** — query by date range, employee, department, or status

---

## Roles

| Role     | Can Mark/Edit Attendance | Can Manage Users | Can Add Employees |
|----------|:------------------------:|:----------------:|:-----------------:|
| Admin    | Yes                      | Yes              | Yes               |
| HR       | Yes                      | No               | Yes               |
| Employee | No                       | No               | No                |

---

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the server

```bash
python run.py
```

The API will be available at `http://localhost:5000`.

### 3. Environment variables (optional)

| Variable         | Default                          | Description                   |
|------------------|----------------------------------|-------------------------------|
| `SECRET_KEY`     | `dev-secret-key-...`             | Flask secret key               |
| `JWT_SECRET_KEY` | `jwt-secret-...`                 | JWT signing key                |
| `DATABASE_URL`   | `sqlite:///attendance.db`        | SQLAlchemy database URL        |
| `PORT`           | `5000`                           | Server port                    |

---

## API Reference

### Authentication

| Method | Endpoint                   | Auth     | Description                         |
|--------|----------------------------|----------|-------------------------------------|
| POST   | `/api/auth/register-tenant`| Public   | Register a new organization + admin |
| POST   | `/api/auth/login`          | Public   | Login and receive JWT tokens        |
| POST   | `/api/auth/refresh`        | Refresh  | Get a new access token              |
| GET    | `/api/auth/me`             | Any user | Get current user profile            |
| POST   | `/api/auth/users`          | Admin    | Create HR/Employee user             |
| GET    | `/api/auth/users`          | Admin    | List all users in tenant            |
| PATCH  | `/api/auth/users/<id>`     | Admin    | Update user role or active status   |

### Employees

| Method | Endpoint                   | Auth       | Description                  |
|--------|----------------------------|------------|------------------------------|
| POST   | `/api/employees/`          | HR / Admin | Add a new employee           |
| GET    | `/api/employees/`          | Any user   | List employees               |
| GET    | `/api/employees/<id>`      | Any user   | Get employee details         |
| PATCH  | `/api/employees/<id>`      | HR / Admin | Update employee              |
| DELETE | `/api/employees/<id>`      | HR / Admin | Deactivate employee          |

### Attendance

| Method | Endpoint                              | Auth       | Description                        |
|--------|---------------------------------------|------------|------------------------------------|
| POST   | `/api/attendance/mark`                | HR / Admin | Mark attendance for one employee   |
| POST   | `/api/attendance/mark-bulk`           | HR / Admin | Mark attendance for many employees |
| PATCH  | `/api/attendance/<id>`                | HR / Admin | Edit an existing record            |
| GET    | `/api/attendance/<id>`                | Any user   | Get a single record                |
| GET    | `/api/attendance/`                    | Any user   | List/filter attendance records     |
| GET    | `/api/attendance/summary`             | Any user   | Summary counts by status           |
| GET    | `/api/attendance/employee/<emp_id>`   | Any user   | All attendance for one employee    |

---

## Usage Examples

### Register a new organization

```bash
curl -X POST http://localhost:5000/api/auth/register-tenant \
  -H "Content-Type: application/json" \
  -d '{
    "tenant_name": "Acme Corp",
    "admin_name": "Alice Smith",
    "admin_email": "alice@acme.com",
    "admin_password": "securepass123"
  }'
```

### Login

```bash
curl -X POST http://localhost:5000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "alice@acme.com", "password": "securepass123"}'
```

### Add an employee (HR/Admin)

```bash
curl -X POST http://localhost:5000/api/employees/ \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "employee_code": "EMP001",
    "name": "Bob Jones",
    "email": "bob@acme.com",
    "department": "Engineering",
    "designation": "Software Engineer",
    "date_of_joining": "2024-01-15"
  }'
```

### Mark attendance

```bash
curl -X POST http://localhost:5000/api/attendance/mark \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "employee_id": 1,
    "date": "2025-03-10",
    "status": "present",
    "notes": "On time"
  }'
```

### Mark bulk attendance

```bash
curl -X POST http://localhost:5000/api/attendance/mark-bulk \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "date": "2025-03-10",
    "records": [
      {"employee_id": 1, "status": "present"},
      {"employee_id": 2, "status": "absent", "notes": "Sick leave"},
      {"employee_id": 3, "status": "late"}
    ]
  }'
```

### Edit attendance

```bash
curl -X PATCH http://localhost:5000/api/attendance/5 \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"status": "half_day", "notes": "Left early"}'
```

### View attendance with filters

```bash
# All attendance for a date
curl "http://localhost:5000/api/attendance/?date=2025-03-10" \
  -H "Authorization: Bearer <token>"

# Date range for a department
curl "http://localhost:5000/api/attendance/?from_date=2025-03-01&to_date=2025-03-31&department=Engineering" \
  -H "Authorization: Bearer <token>"
```

---

## Attendance Statuses

| Status     | Description            |
|------------|------------------------|
| `present`  | Employee was present   |
| `absent`   | Employee was absent    |
| `late`     | Employee arrived late  |
| `half_day` | Half day attendance    |
| `on_leave` | Employee on approved leave |

---

## Data Model

```
Tenant
  └── Users (Admin, HR, Employee)
  └── Employees
        └── Attendance (one per employee per day)
```

Multi-tenancy is enforced at every query level — users can only access data belonging to their own tenant.
