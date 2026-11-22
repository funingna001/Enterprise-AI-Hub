"""Add task timestamps, comments and field-level change history."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.mysql import DATETIME

from app.db.migrations import MigrationSafetyError, check_table_grants

revision = "0003_task_collaboration"
down_revision = "0002_identity"
branch_labels = None
depends_on = None

OPTIONS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"}


def upgrade():
    if not op.get_context().as_sql:
        check_table_grants(op.get_bind(), {
            "tasks": {"ALTER", "REFERENCES"}, "user_accounts": {"REFERENCES"},
            "task_comments": {"CREATE", "INDEX"}, "task_history": {"CREATE", "INDEX"},
        })
    for name in ("updated_at", "archived_at"):
        op.add_column("tasks", sa.Column(name, DATETIME(fsp=6), nullable=True))
    for table, fields in (
        ("task_comments", [sa.Column("body", sa.Text(), nullable=False)]),
        ("task_history", [
            sa.Column("field", sa.String(32), nullable=False),
            sa.Column("old_value", sa.Text()), sa.Column("new_value", sa.Text()),
            sa.Column("source", sa.String(32), nullable=False),
        ]),
    ):
        op.create_table(
            table, sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("task_id", sa.Integer(), sa.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False),
            sa.Column("actor_id", sa.Integer(), sa.ForeignKey("user_accounts.id"), nullable=False),
            sa.Column("created_at", DATETIME(fsp=6), server_default=sa.text("(UTC_TIMESTAMP(6))"), nullable=False),
            *fields, **OPTIONS,
        )
        op.create_index(f"ix_{table}_task_id_id", table, ["task_id", "id"])


def downgrade():
    connection = op.get_bind()
    for query in ("SELECT 1 FROM task_comments", "SELECT 1 FROM task_history",
                  "SELECT 1 FROM tasks WHERE archived_at IS NOT NULL OR updated_at IS NOT NULL"):
        if connection.execute(sa.text(query + " LIMIT 1")).first():
            raise MigrationSafetyError("回退会丢失任务协作数据，已拒绝。")
    check_table_grants(connection, {"task_comments": {"DROP"}, "task_history": {"DROP"}, "tasks": {"ALTER"}})
    op.drop_table("task_history")
    op.drop_table("task_comments")
    op.drop_column("tasks", "archived_at")
    op.drop_column("tasks", "updated_at")
