"""Add controlled task proposals and events."""
import sqlalchemy as sa
from alembic import op
from app.db.proposals_v7 import TABLES, columns
from app.db.migrations import MigrationSafetyError, check_table_grants

revision = "0007_agent_proposals"
down_revision = "0006_agent_runs"
branch_labels = depends_on = None


def upgrade():
    if not op.get_context().as_sql:
        check_table_grants(op.get_bind(), {**{name: {"CREATE"} for name in TABLES},
                                          "agent_proposals": {"CREATE", "REFERENCES"}})
    for name in TABLES:
        op.create_table(name, *columns(name), mysql_engine="InnoDB",
                        mysql_charset="utf8mb4", mysql_collate="utf8mb4_unicode_ci")


def downgrade():
    conn = op.get_bind()
    for name in TABLES:
        if conn.execute(sa.text(f"SELECT id FROM {name} LIMIT 1")).first():
            raise MigrationSafetyError("存在 Agent 执行记录，拒绝有损回退")
    check_table_grants(conn, {name: {"DROP"} for name in TABLES})
    for name in reversed(TABLES):
        op.drop_table(name)
