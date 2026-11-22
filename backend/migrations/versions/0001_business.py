"""现有三张业务表的初始版本；不依赖未来 ORM 模型。"""
from alembic import op
from app.db.baseline import baseline_metadata

revision = "0001_business"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    baseline_metadata().create_all(op.get_bind(), checkfirst=False)


def downgrade():
    raise RuntimeError("禁止回退三表基线至 base：会删除业务表。请保留基线并使用后续有审阅记录的迁移。")
