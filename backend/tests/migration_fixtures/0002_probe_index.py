"""仅用于测试库升级/回退演练，不属于生产迁移版本。"""
from alembic import op

revision = "0008_probe_index"
down_revision = "0007_agent_proposals"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index("ix_eah_migration_probe", "tasks", ["title"], unique=False)


def downgrade():
    op.drop_index("ix_eah_migration_probe", table_name="tasks")
