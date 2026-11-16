from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.employee import Employee


class Department(Base):
    """部门；数据库阻止删除仍被员工引用的部门。"""

    __tablename__ = "departments"
    __table_args__ = (
        CheckConstraint("char_length(trim(name)) > 0", name="ck_departments_name"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    employees: Mapped[list["Employee"]] = relationship(
        back_populates="department", passive_deletes="all"
    )
