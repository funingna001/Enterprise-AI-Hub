from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.identity import TABLE_OPTIONS

if TYPE_CHECKING:
    from app.models.department import Department
    from app.models.task import Task


class Employee(Base):
    """员工必须属于同一组织内的有效部门。"""

    __tablename__ = "employees"
    __table_args__ = (
        CheckConstraint("char_length(trim(name)) > 0", name="ck_employees_name"),
        UniqueConstraint("organization_id", "id", name="uq_employees_org_id"),
        ForeignKeyConstraint(
            ["organization_id", "department_id"], ["departments.organization_id", "departments.id"],
            name="fk_employees_org_department", ondelete="RESTRICT",
        ),
        TABLE_OPTIONS,
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", name="fk_employees_org"))
    name: Mapped[str] = mapped_column(String(100))
    department_id: Mapped[int] = mapped_column(index=True)
    department: Mapped["Department"] = relationship(back_populates="employees")
    tasks: Mapped[list["Task"]] = relationship(back_populates="assignee", viewonly=True)
