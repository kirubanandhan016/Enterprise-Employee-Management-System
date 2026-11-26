# EEMS Database Schema

All tables use UUID primary keys (`id`) and UTC timestamps (`created_at`, `updated_at` where applicable). Migrations are managed via **Alembic** (`alembic/versions/0001_initial_initial_schema.py`).

## Entity Relationship Diagram

```mermaid
erDiagram
    users ||--o{ user_roles : has
    roles ||--o{ user_roles : assigned_to
    roles ||--o{ role_permissions : grants
    permissions ||--o{ role_permissions : granted_by
    users ||--o| employees : links
    users ||--o{ refresh_tokens : owns
    users ||--o{ password_reset_tokens : requests
    users ||--o{ notifications : receives
    users ||--o{ audit_logs : performs
    departments ||--o{ employees : contains
    employees ||--o{ departments : manages
    employees ||--o{ employees : supervises
    employees ||--o{ employee_documents : owns
    employees ||--o{ attendance : logs
    employees ||--o{ leave_balances : holds
    employees ||--o{ leave_requests : submits
    employees ||--o| salary_structures : has
    employees ||--o{ salary_records : receives
    employees ||--o{ performance_reviews : evaluated_in
```

## Tables Summary

| Table | Purpose | Key Constraints & Indexes |
|---|---|---|
| `users` | System login accounts | `email` (UNIQUE, INDEX) |
| `roles` | RBAC roles (`super_admin`, `hr_admin`, `manager`, `employee`, custom) | `name` (UNIQUE, INDEX) |
| `permissions` | Fine-grained permission codes (e.g., `payroll:write`) | `code` (UNIQUE, INDEX), `module` (INDEX) |
| `user_roles` | Many-to-many user ↔ role mapping | `UNIQUE(user_id, role_id)` |
| `role_permissions` | Many-to-many role ↔ permission mapping | `UNIQUE(role_id, permission_id)` |
| `refresh_tokens` | Hashed refresh tokens with rotation family tracking | `jti` (UNIQUE, INDEX), `token_hash` (UNIQUE), `token_family` (INDEX) |
| `password_reset_tokens` | Single-use hashed password reset tokens | `token_hash` (UNIQUE), `user_id` (INDEX) |
| `departments` | Organizational units & manager link | `name` (UNIQUE), `code` (UNIQUE), `manager_id` FK |
| `employees` | Employee master profiles | `user_id` (UNIQUE), `employee_code` (UNIQUE), `email` (UNIQUE), `status` (INDEX) |
| `employee_documents` | Uploaded HR/employee document metadata | `employee_id` FK (INDEX) |
| `attendance` | Daily check-in/out and computed working hours | `UNIQUE(employee_id, work_date)` |
| `leave_balances` | Annual leave quota, used, and pending days | `UNIQUE(employee_id, leave_type, year)` |
| `leave_requests` | Leave applications and approval status | `employee_id` (INDEX), `start_date` (INDEX), `status` (INDEX) |
| `salary_structures` | Active compensation breakdown per employee | `employee_id` (UNIQUE) |
| `salary_records` | Monthly payroll payouts and status | `UNIQUE(employee_id, pay_year, pay_month)` |
| `performance_reviews` | Period reviews, JSON goals, rating (1–5), feedback | `UNIQUE(employee_id, review_period)` |
| `notifications` | In-app and email notifications | `user_id` (INDEX), `is_read` (INDEX) |
| `audit_logs` | Immutable user/security activity trail | `user_id`, `action`, `resource_type`, `request_id`, `created_at` (INDEX) |
