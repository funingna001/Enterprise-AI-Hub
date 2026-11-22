from typing import Annotated

from fastapi import APIRouter, Path, Query, Response

from app.api.identity import WRITE_OPENAPI, AuthenticationResponses, CurrentActor
from app.db.dependencies import DatabaseSession
from app.schemas.employee import EmployeeCreate, EmployeeRead, EmployeeUpdate
from app.schemas.error import ErrorResponse, InputErrorResponse, Pagination
from app.services import employees


router = APIRouter(tags=["employees"], responses={**AuthenticationResponses, 503: {"model": ErrorResponse}, 500: {"model": ErrorResponse}})
EmployeeId = Annotated[int, Path(gt=0, le=2147483647)]


@router.get("/employees", response_model=list[EmployeeRead], summary="分页读取员工")
def get_employees(actor: CurrentActor, session: DatabaseSession, page: Annotated[Pagination, Query()]):
    return employees.list_employees(session, actor, page)


@router.get(
    "/employees/{id}", response_model=EmployeeRead, summary="读取员工详情",
    responses={404: {"model": ErrorResponse}},
)
def get_employee(actor: CurrentActor, session: DatabaseSession, id: EmployeeId):
    return employees.get_employee(session, actor, id)


@router.post(
    "/employees", response_model=EmployeeRead, status_code=201, summary="创建员工",
    openapi_extra=WRITE_OPENAPI,
    description="姓名去除首尾空白后为 1～100 个字符，允许重名；department_id 必须为有效部门的整数 ID。",
    responses={409: {"model": ErrorResponse}, 422: {"model": InputErrorResponse}},
)
def post_employee(payload: EmployeeCreate, actor: CurrentActor, session: DatabaseSession, response: Response):
    employee = employees.create_employee(session, actor, payload)
    response.headers["Location"] = f"/employees/{employee.id}"
    return employee


@router.patch(
    "/employees/{id}", response_model=EmployeeRead, summary="修改员工姓名或所属部门",
    openapi_extra=WRITE_OPENAPI,
    description="支持 name、department_id；省略字段保持原值，显式 null、空请求和额外字段返回 422。",
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": InputErrorResponse}},
)
def patch_employee(payload: EmployeeUpdate, actor: CurrentActor, session: DatabaseSession, id: EmployeeId):
    return employees.update_employee(session, actor, id, payload)


@router.delete(
    "/employees/{id}", status_code=204, response_class=Response, summary="删除员工并清空任务负责人",
    openapi_extra=WRITE_OPENAPI,
    description="绑定账号的员工返回 409。删除后保留任务与部门归属，负责人设为 null。",
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
def delete_employee(actor: CurrentActor, session: DatabaseSession, id: EmployeeId):
    employees.delete_employee(session, actor, id)
    return Response(status_code=204)
