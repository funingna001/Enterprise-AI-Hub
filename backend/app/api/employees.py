from typing import Annotated

from fastapi import APIRouter, Query

from app.db.dependencies import DatabaseSession
from app.schemas.employee import EmployeeRead
from app.schemas.error import ErrorResponse, Pagination
from app.services.employees import list_employees


router = APIRouter(tags=["employees"], responses={503: {"model": ErrorResponse}})


@router.get("/employees", response_model=list[EmployeeRead], summary="分页读取员工")
def get_employees(session: DatabaseSession, page: Annotated[Pagination, Query()]):
    return list_employees(session, page)
