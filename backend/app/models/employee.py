from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.department import Department
    from app.models.task import Task


class Employee(Base):
    """员工必须属于有效部门；姓名不是唯一身份。"""

    __tablename__ = "employees"
    __table_args__ = (
        CheckConstraint("char_length(trim(name)) > 0", name="ck_employees_name"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", name="fk_employees_department", ondelete="RESTRICT"),
        nullable=False, index=True,
    )
    department: Mapped["Department"] = relationship(back_populates="employees")
    tasks: Mapped[list["Task"]] = relationship(
        back_populates="assignee", passive_deletes="all"
    )
