from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.identity import TABLE_OPTIONS

if TYPE_CHECKING:
    from app.models.employee import Employee


class Department(Base):
    """部门属于组织，组织内名称唯一。"""

    __tablename__ = "departments"
    __table_args__ = (
        CheckConstraint("char_length(trim(name)) > 0", name="ck_departments_name"),
        UniqueConstraint("organization_id", "name", name="uq_departments_org_name"),
        UniqueConstraint("organization_id", "id", name="uq_departments_org_id"),
        TABLE_OPTIONS,
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", name="fk_departments_org"))
    name: Mapped[str] = mapped_column(String(100))
    employees: Mapped[list["Employee"]] = relationship(back_populates="department", passive_deletes="all")
