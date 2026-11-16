from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Department
from app.schemas.department import DepartmentRead
from app.schemas.error import Pagination


def list_departments(session: Session, page: Pagination) -> list[DepartmentRead]:
    rows = session.scalars(
        select(Department).order_by(Department.id).offset(page.offset).limit(page.limit)
    ).all()
    return [DepartmentRead.model_validate(row) for row in rows]
