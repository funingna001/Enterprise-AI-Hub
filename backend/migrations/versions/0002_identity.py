"""Add organization ownership, accounts, revocable sessions and audit records."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.mysql import DATETIME

from app.db.migrations import MigrationSafetyError, check_table_grants

revision = "0002_identity"
down_revision = "0001_business"
branch_labels = None
depends_on = None

OPTIONS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"}
INITIAL_ID = 1


def _check_grants(requirements):
    check_table_grants(op.get_bind(), requirements)


def upgrade():
    if not op.get_context().as_sql:
        _check_grants({
            "organizations": {"CREATE", "INSERT", "REFERENCES"},
            "departments": {"ALTER", "INDEX", "UPDATE", "REFERENCES"},
            "employees": {"ALTER", "INDEX", "UPDATE", "SELECT", "REFERENCES"},
            "tasks": {"ALTER", "INDEX", "UPDATE", "SELECT"},
            "user_accounts": {"CREATE", "REFERENCES"},
            "login_sessions": {"CREATE", "INDEX"},
            "audit_logs": {"CREATE", "INDEX"},
        })
    op.create_table(
        "organizations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slug", sa.String(64, collation="utf8mb4_bin"), nullable=False, unique=True),
        sa.Column("name", sa.String(100), nullable=False),
        **OPTIONS,
    )
    # A new table makes this ID deterministic without modifying any existing primary key.
    organization = sa.table("organizations", sa.column("id", sa.Integer()), sa.column("slug", sa.String()),
                            sa.column("name", sa.String()))
    op.bulk_insert(organization, [{"id": INITIAL_ID, "slug": "initial", "name": "初始组织"}])
    for table in ("departments", "employees", "tasks"):
        op.add_column(table, sa.Column("organization_id", sa.Integer(), nullable=True))
        op.execute(f"UPDATE {table} SET organization_id = {INITIAL_ID}")
        op.alter_column(table, "organization_id", existing_type=sa.Integer(), nullable=False)
    op.add_column("tasks", sa.Column("department_id", sa.Integer(), nullable=True))
    op.execute(
        "UPDATE tasks JOIN employees ON employees.id = tasks.assignee_id "
        "SET tasks.department_id = employees.department_id"
    )

    op.create_unique_constraint("uq_departments_org_name", "departments", ["organization_id", "name"])
    op.create_unique_constraint("uq_departments_org_id", "departments", ["organization_id", "id"])
    op.drop_index("name", table_name="departments")
    op.create_unique_constraint("uq_employees_org_id", "employees", ["organization_id", "id"])
    op.create_index("ix_tasks_org_status", "tasks", ["organization_id", "status"])
    for table in ("departments", "employees", "tasks"):
        op.create_foreign_key(f"fk_{table}_org", table, "organizations", ["organization_id"], ["id"])
    op.create_foreign_key(
        "fk_employees_org_department", "employees", "departments",
        ["organization_id", "department_id"], ["organization_id", "id"], ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_tasks_org_department", "tasks", "departments",
        ["organization_id", "department_id"], ["organization_id", "id"],
    )
    op.create_foreign_key(
        "fk_tasks_org_assignee", "tasks", "employees",
        ["organization_id", "assignee_id"], ["organization_id", "id"],
    )
    op.drop_constraint("fk_employees_department", "employees", type_="foreignkey")
    op.drop_constraint("fk_tasks_assignee", "tasks", type_="foreignkey")
    op.create_check_constraint("ck_tasks_assignee_department", "tasks", "assignee_id IS NULL OR department_id IS NOT NULL")

    op.create_table(
        "user_accounts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), nullable=False),
        sa.Column("employee_id", sa.Integer(), nullable=True),
        sa.Column("username", sa.String(64, collation="utf8mb4_bin"), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255, collation="utf8mb4_bin"), nullable=False),
        sa.Column("role", sa.String(20, collation="utf8mb4_bin"), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_users_org"),
        sa.ForeignKeyConstraint(
            ["organization_id", "employee_id"], ["employees.organization_id", "employees.id"],
            name="fk_users_org_employee",
        ),
        sa.UniqueConstraint("organization_id", "employee_id", name="uq_users_org_employee"),
        sa.CheckConstraint("role IN ('employee', 'department_lead', 'org_admin')", name="ck_users_role"),
        sa.CheckConstraint("active = 0 OR role = 'org_admin' OR employee_id IS NOT NULL", name="ck_users_active_binding"),
        **OPTIONS,
    )
    op.create_table(
        "login_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("token_digest", sa.String(64, collation="utf8mb4_bin"), nullable=False, unique=True),
        sa.Column("expires_at", DATETIME(fsp=6), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user_accounts.id"], name="fk_sessions_user"),
        **OPTIONS,
    )
    op.create_index("ix_login_sessions_user_id", "login_sessions", ["user_id"])
    op.create_index("ix_login_sessions_expires_at", "login_sessions", ["expires_at"])
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), nullable=True),
        sa.Column("actor_id", sa.Integer(), nullable=True),
        sa.Column("action", sa.String(40, collation="utf8mb4_bin"), nullable=False),
        sa.Column("resource", sa.String(24, collation="utf8mb4_bin"), nullable=False),
        sa.Column("resource_id", sa.Integer(), nullable=True),
        sa.Column("result", sa.String(24, collation="utf8mb4_bin"), nullable=False),
        sa.Column("created_at", DATETIME(fsp=6), nullable=False, server_default=sa.text("(UTC_TIMESTAMP(6))")),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_audit_org"),
        sa.ForeignKeyConstraint(["actor_id"], ["user_accounts.id"], name="fk_audit_actor"),
        **OPTIONS,
    )
    op.create_index("ix_audit_org_id", "audit_logs", ["organization_id", "id"])
    op.create_index("ix_audit_logs_actor_id", "audit_logs", ["actor_id"])


def downgrade():
    connection = op.get_bind()
    # No lossy conversion. The protected entry point restricts downgrade to test.
    protected = (
        "SELECT 1 FROM organizations WHERE id <> 1 OR slug <> 'initial' OR name <> '初始组织'",
        "SELECT 1 FROM user_accounts",
        "SELECT 1 FROM login_sessions",
        "SELECT 1 FROM audit_logs",
        "SELECT 1 FROM departments WHERE organization_id <> 1",
        "SELECT 1 FROM employees WHERE organization_id <> 1",
        "SELECT 1 FROM tasks WHERE organization_id <> 1",
        "SELECT 1 FROM tasks LEFT JOIN employees ON employees.id = tasks.assignee_id "
        "WHERE NOT (tasks.department_id <=> employees.department_id)",
    )
    if any(connection.execute(sa.text(sql + " LIMIT 1")).first() for sql in protected):
        raise MigrationSafetyError("回退会丢失组织、任务归属、账号或审计数据，已拒绝。")
    # Check DROP before the first DDL so the standard restricted test user fails safely.
    _check_grants({
        "organizations": {"DROP"},
        "user_accounts": {"DROP"},
        "login_sessions": {"DROP"},
        "audit_logs": {"DROP"},
        "departments": {"ALTER", "INDEX", "REFERENCES"},
        "employees": {"ALTER", "INDEX", "REFERENCES"},
        "tasks": {"ALTER", "INDEX"},
    })
    for table in ("audit_logs", "login_sessions", "user_accounts"):
        op.drop_table(table)
    op.drop_constraint("ck_tasks_assignee_department", "tasks", type_="check")
    op.create_foreign_key(
        "fk_tasks_assignee", "tasks", "employees", ["assignee_id"], ["id"], ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_employees_department", "employees", "departments", ["department_id"], ["id"], ondelete="RESTRICT",
    )
    for table, constraint in (
        ("tasks", "fk_tasks_org_assignee"), ("tasks", "fk_tasks_org_department"),
        ("employees", "fk_employees_org_department"),
    ):
        op.drop_constraint(constraint, table, type_="foreignkey")
    for table in ("tasks", "employees", "departments"):
        op.drop_constraint(f"fk_{table}_org", table, type_="foreignkey")
    op.create_unique_constraint("name", "departments", ["name"])
    op.drop_index("uq_departments_org_name", table_name="departments")
    op.drop_index("uq_departments_org_id", table_name="departments")
    op.drop_index("uq_employees_org_id", table_name="employees")
    op.drop_index("ix_tasks_org_status", table_name="tasks")
    op.drop_column("tasks", "department_id")
    for table in ("tasks", "employees", "departments"):
        op.drop_column(table, "organization_id")
    op.drop_table("organizations")
