# EEMS REST API Endpoints Reference

Base URL prefix: `/api/v1`  
Interactive Swagger UI: `/docs` | ReDoc: `/redoc` | OpenAPI JSON: `/openapi.json`

## Authentication (`/api/v1/auth`)
| Method | Path | Auth / Permission | Description |
|---|---|---|---|
| `POST` | `/auth/register` | Public | Register a new user account (`employee` role) |
| `POST` | `/auth/login` | Public | Authenticate and issue JWT access + refresh tokens |
| `POST` | `/auth/refresh` | Public | Rotate refresh token (with reuse detection) |
| `POST` | `/auth/logout` | Bearer | Revoke refresh token or all sessions |
| `POST` | `/auth/password-reset/request` | Public | Request single-use password reset token |
| `POST` | `/auth/password-reset/confirm` | Public | Confirm password reset with token |
| `POST` | `/auth/change-password` | Bearer | Change authenticated user's password |
| `GET` | `/auth/me` | Bearer | Get current user profile, roles, and permissions |

## Employees (`/api/v1/employees`)
| Method | Path | Permission | Description |
|---|---|---|---|
| `POST` | `/employees` | `employees:write` | Create employee profile + user account + leave balances |
| `GET` | `/employees` | `employees:read` or `read_self` | Search, filter, sort, and paginate employees |
| `GET` | `/employees/me` | Bearer | Get own employee profile |
| `GET` | `/employees/{employee_id}` | `employees:read` or self | Get employee profile by ID |
| `PATCH` | `/employees/{employee_id}` | `employees:write` | Update employee profile |
| `DELETE` | `/employees/{employee_id}` | `employees:delete` | Deactivate employee (or `?hard=true` for `super_admin`) |
| `POST` | `/employees/{employee_id}/documents` | `employees:write` or self | Upload employee document |
| `GET` | `/employees/{employee_id}/documents` | `employees:read` or self | List employee documents |
| `DELETE` | `/employees/{employee_id}/documents/{document_id}` | `employees:write` | Delete employee document |

## Departments (`/api/v1/departments`)
| Method | Path | Permission | Description |
|---|---|---|---|
| `POST` | `/departments` | `departments:write` | Create department |
| `GET` | `/departments` | `departments:read` | List/search departments |
| `GET` | `/departments/{department_id}` | `departments:read` | Get department details |
| `PATCH` | `/departments/{department_id}` | `departments:write` | Update department |
| `POST` | `/departments/{department_id}/manager` | `departments:write` | Assign department manager |
| `POST` | `/departments/{department_id}/employees` | `departments:write` | Assign employee to department |

## Attendance (`/api/v1/attendance`)
| Method | Path | Permission | Description |
|---|---|---|---|
| `POST` | `/attendance/check-in` | `attendance:write_self` / `write` | Record daily check-in |
| `POST` | `/attendance/check-out` | `attendance:write_self` / `write` | Record daily check-out & compute working hours |
| `GET` | `/attendance` | `attendance:read` / `read_self` | Query attendance history |

## Leave Management (`/api/v1/leaves`)
| Method | Path | Permission | Description |
|---|---|---|---|
| `PUT` | `/leaves/balances` | `leaves:write` | Allocate or update annual leave balance |
| `GET` | `/leaves/balances` | `leaves:read` / `read_self` | View leave balances |
| `POST` | `/leaves/requests` | `leaves:write_self` / `write` | Submit leave application |
| `GET` | `/leaves/requests` | `leaves:read` / `read_self` | List leave requests |
| `GET` | `/leaves/requests/{leave_request_id}` | `leaves:read` or self | Get leave request detail |
| `POST` | `/leaves/requests/{leave_request_id}/approve` | `leaves:approve` | Approve leave request + trigger notification |
| `POST` | `/leaves/requests/{leave_request_id}/reject` | `leaves:approve` | Reject leave request + restore pending balance |
| `POST` | `/leaves/requests/{leave_request_id}/cancel` | `leaves:write_self` / `write` | Cancel pending leave request |

## Payroll (`/api/v1/payroll`)
| Method | Path | Permission | Description |
|---|---|---|---|
| `PUT` | `/payroll/structures` | `payroll:write` | Create or update employee salary structure |
| `GET` | `/payroll/structures/{employee_id}` | `payroll:read` or self | Get salary structure |
| `POST` | `/payroll/records` | `payroll:write` | Create monthly salary record |
| `POST` | `/payroll/generate` | `payroll:write` | Batch-generate monthly payroll (sync or Celery async) |
| `GET` | `/payroll/records` | `payroll:read` or `read_self` | List monthly payroll records |
| `GET` | `/payroll/records/{record_id}` | `payroll:read` or self | Get specific salary record |
| `PATCH` | `/payroll/records/{record_id}/status` | `payroll:write` | Update payment status (`draft`, `processed`, `paid`) |

## Performance (`/api/v1/performance`)
| Method | Path | Permission | Description |
|---|---|---|---|
| `POST` | `/performance/reviews` | `performance:write` | Create performance review with goals and rating |
| `GET` | `/performance/reviews` | `performance:read` / `read_self` | List performance reviews |
| `GET` | `/performance/reviews/{review_id}` | `performance:read` or self | Get review detail |
| `PATCH` | `/performance/reviews/{review_id}` | `performance:write` | Update unacknowledged review |
| `POST` | `/performance/reviews/{review_id}/acknowledge` | `performance:acknowledge` | Employee acknowledges submitted review |

## Notifications, Reports, Admin & Health
| Method | Path | Permission | Description |
|---|---|---|---|
| `GET` | `/notifications` | `notifications:read` | List current user's notifications |
| `POST` | `/notifications` | `notifications:write` | Create & dispatch notification |
| `PATCH` | `/notifications/{notification_id}/read` | `notifications:read` | Mark notification as read |
| `GET` | `/reports/employees` | `reports:read` | Headcount breakdown report |
| `GET` | `/reports/attendance` | `reports:read` | Attendance hours & status report |
| `GET` | `/reports/leaves` | `reports:read` | Annual leave utilization report |
| `GET` | `/reports/payroll` | `reports:read` + `payroll:read` | Aggregated payroll report |
| `GET` | `/admin/roles`, `POST /admin/roles`, `PATCH/DELETE /admin/roles/{id}` | `admin:rbac` | Role & permission management |
| `GET` | `/admin/permissions` | `admin:rbac` | List system permissions |
| `GET` | `/admin/users`, `PUT /admin/users/{id}/roles`, `PATCH /admin/users/{id}/status` | `admin:rbac` | User role & activation management |
| `GET` | `/admin/audit-logs` | `admin:audit` | Query system audit logs |
| `GET` | `/health`, `GET /health/live` | Public | Dependency readiness and liveness checks |
