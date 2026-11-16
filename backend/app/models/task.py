from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.mysql import DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.employee import Employee


class Task(Base):
    """任务允许暂不分配负责人，创建时间由数据库按 UTC 生成。"""

    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint("char_length(trim(title)) > 0", name="ck_tasks_title"),
        CheckConstraint("status IN ('todo', 'in_progress', 'done')", name="ck_tasks_status"),
        CheckConstraint("priority IN ('low', 'medium', 'high')", name="ck_tasks_priority"),
        Index("ix_tasks_status_due_date", "status", "due_date"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    assignee_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.id", name="fk_tasks_assignee", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    # 二进制排序规则使数据库也拒绝 DONE 等非约定大小写。
    status: Mapped[str] = mapped_column(
        String(20, collation="utf8mb4_bin"), nullable=False, server_default="todo"
    )
    priority: Mapped[str] = mapped_column(
        String(10, collation="utf8mb4_bin"), nullable=False, server_default="medium"
    )
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), nullable=False, server_default=text("(UTC_TIMESTAMP(6))")
    )
    assignee: Mapped["Employee | None"] = relationship(back_populates="tasks")
