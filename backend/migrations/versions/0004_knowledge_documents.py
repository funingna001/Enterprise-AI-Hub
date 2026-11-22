"""Add versioned knowledge documents and their index."""
import sqlalchemy as sa
from alembic import op
from app.db.knowledge_v4 import TABLES, columns
from app.db.migrations import MigrationSafetyError, check_table_grants

revision = "0004_knowledge_documents"
down_revision = "0003_task_collaboration"
branch_labels = depends_on = None


def upgrade():
    if not op.get_context().as_sql:
        check_table_grants(op.get_bind(), {**{name: {"CREATE"} for name in TABLES},
            **{name: {"CREATE", "REFERENCES"} for name in TABLES[:-1]},
            **{name: {"REFERENCES"} for name in ("organizations", "departments", "user_accounts")}})
    for name in TABLES:
        op.create_table(name, *columns(name), mysql_engine="InnoDB", mysql_charset="utf8mb4", mysql_collate="utf8mb4_unicode_ci")


def downgrade():
    conn = op.get_bind()
    if conn.execute(sa.text("SELECT id FROM knowledge_documents LIMIT 1")).first():
        raise MigrationSafetyError("回退会丢失知识文档，已拒绝。")
    check_table_grants(conn, {name: {"DROP"} for name in TABLES})
    for name in reversed(TABLES):
        op.drop_table(name)
