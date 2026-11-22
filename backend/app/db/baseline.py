"""0001 的不可变三表结构快照；未来变更新增 revision，禁止修改此快照。"""
from sqlalchemy import CheckConstraint, Column, Date, ForeignKey, Index, Integer, MetaData, String, Table, Text, text
from sqlalchemy.dialects.mysql import DATETIME

BASELINE_REVISION = "0001_business"


def baseline_metadata():
    metadata = MetaData()
    options = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"}
    Table("departments", metadata,
        Column("id", Integer, primary_key=True, autoincrement=True),
        Column("name", String(100), nullable=False, unique=True),
        CheckConstraint("char_length(trim(name)) > 0", name="ck_departments_name"), **options)
    Table("employees", metadata,
        Column("id", Integer, primary_key=True, autoincrement=True),
        Column("name", String(100), nullable=False),
        Column("department_id", Integer, ForeignKey("departments.id", name="fk_employees_department", ondelete="RESTRICT"), nullable=False, index=True),
        CheckConstraint("char_length(trim(name)) > 0", name="ck_employees_name"), **options)
    Table("tasks", metadata,
        Column("id", Integer, primary_key=True, autoincrement=True),
        Column("title", String(200), nullable=False), Column("description", Text, nullable=True),
        Column("assignee_id", Integer, ForeignKey("employees.id", name="fk_tasks_assignee", ondelete="SET NULL"), nullable=True, index=True),
        Column("status", String(20, collation="utf8mb4_bin"), nullable=False, server_default="todo"),
        Column("priority", String(10, collation="utf8mb4_bin"), nullable=False, server_default="medium"),
        Column("due_date", Date, nullable=True),
        Column("created_at", DATETIME(fsp=6), nullable=False, server_default=text("(UTC_TIMESTAMP(6))")),
        CheckConstraint("char_length(trim(title)) > 0", name="ck_tasks_title"),
        CheckConstraint("status IN ('todo', 'in_progress', 'done')", name="ck_tasks_status"),
        CheckConstraint("priority IN ('low', 'medium', 'high')", name="ck_tasks_priority"),
        Index("ix_tasks_status_due_date", "status", "due_date"), **options)
    return metadata
