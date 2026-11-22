"""Add task knowledge links and idempotent question receipts."""
import sqlalchemy as sa
from alembic import op
from app.db.rag_v5 import TABLES, columns
from app.db.migrations import MigrationSafetyError, check_table_grants

revision = "0005_rag"
down_revision = "0004_knowledge_documents"
branch_labels = depends_on = None


def upgrade():
    if not op.get_context().as_sql:
        check_table_grants(op.get_bind(), {
            **{name: {"CREATE"} for name in TABLES},
            **{name: {"REFERENCES"} for name in ("tasks", "knowledge_documents", "user_accounts")},
        })
    for name in TABLES:
        op.create_table(name, *columns(name), mysql_engine="InnoDB",
                        mysql_charset="utf8mb4", mysql_collate="utf8mb4_unicode_ci")


def downgrade():
    conn = op.get_bind()
    for name in TABLES:
        if conn.execute(sa.text(f"SELECT id FROM {name} LIMIT 1")).first():
            raise MigrationSafetyError("存在任务知识关联或问答记录，拒绝有损回退。")
    check_table_grants(conn, {name: {"DROP"} for name in TABLES})
    for name in reversed(TABLES):
        op.drop_table(name)
