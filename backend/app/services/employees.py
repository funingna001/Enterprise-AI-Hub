from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Employee
from app.schemas.employee import EmployeeRead
from app.schemas.error import Pagination


def list_employees(session: Session, page: Pagination) -> list[EmployeeRead]:
    rows = session.scalars(
        select(Employee).order_by(Employee.id).offset(page.offset).limit(page.limit)
    ).all()
    return [EmployeeRead.model_validate(row) for row in rows]
