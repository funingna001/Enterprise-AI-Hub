from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Date, ForeignKey, ForeignKeyConstraint, Index, String, Text, text
from sqlalchemy.dialects.mysql import DATETIME
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.identity import TABLE_OPTIONS

if TYPE_CHECKING:
    from app.models.employee import Employee


class Task(Base):
    """任务归属独立于负责人，部门为空时属于组织公共任务池。"""

    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint("char_length(trim(title)) > 0", name="ck_tasks_title"),
        CheckConstraint("status IN ('todo', 'in_progress', 'done')", name="ck_tasks_status"),
        CheckConstraint("priority IN ('low', 'medium', 'high')", name="ck_tasks_priority"),
        CheckConstraint("assignee_id IS NULL OR department_id IS NOT NULL", name="ck_tasks_assignee_department"),
        ForeignKeyConstraint(
            ["organization_id", "department_id"], ["departments.organization_id", "departments.id"],
            name="fk_tasks_org_department",
        ),
        ForeignKeyConstraint(
            ["organization_id", "assignee_id"], ["employees.organization_id", "employees.id"],
            name="fk_tasks_org_assignee",
        ),
        Index("ix_tasks_status_due_date", "status", "due_date"),
        Index("ix_tasks_org_status", "organization_id", "status"),
        TABLE_OPTIONS,
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", name="fk_tasks_org"))
    department_id: Mapped[int | None]
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    assignee_id: Mapped[int | None] = mapped_column(index=True)
    status: Mapped[str] = mapped_column(String(20, collation="utf8mb4_bin"), server_default="todo")
    priority: Mapped[str] = mapped_column(String(10, collation="utf8mb4_bin"), server_default="medium")
    due_date: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), server_default=text("(UTC_TIMESTAMP(6))"))
    updated_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6))
    archived_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6))
    assignee: Mapped["Employee | None"] = relationship(back_populates="tasks", viewonly=True)


class TaskActivity:
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"))
    actor_id: Mapped[int] = mapped_column(ForeignKey("user_accounts.id"))
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), server_default=text("(UTC_TIMESTAMP(6))"))


class TaskComment(TaskActivity, Base):
    __tablename__ = "task_comments"
    __table_args__ = (Index("ix_task_comments_task_id_id", "task_id", "id"), TABLE_OPTIONS)

    body: Mapped[str] = mapped_column(Text)


class TaskHistory(TaskActivity, Base):
    __tablename__ = "task_history"
    __table_args__ = (Index("ix_task_history_task_id_id", "task_id", "id"), TABLE_OPTIONS)

    field: Mapped[str] = mapped_column(String(32))
    old_value: Mapped[str | None] = mapped_column(Text)
    new_value: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(32))
