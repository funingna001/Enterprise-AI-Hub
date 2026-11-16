from typing import Annotated

from fastapi import APIRouter, Query

from app.db.dependencies import DatabaseSession
from app.schemas.department import DepartmentRead
from app.schemas.error import ErrorResponse, Pagination
from app.services.departments import list_departments


router = APIRouter(tags=["departments"], responses={503: {"model": ErrorResponse}})


@router.get("/departments", response_model=list[DepartmentRead], summary="分页读取部门")
def get_departments(session: DatabaseSession, page: Annotated[Pagination, Query()]):
    return list_departments(session, page)
