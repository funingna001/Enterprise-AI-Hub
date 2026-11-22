from typing import Annotated

from fastapi import APIRouter, Path, Query, Response

from app.api.identity import WRITE_OPENAPI, AuthenticationResponses, CurrentActor
from app.db.dependencies import DatabaseSession
from app.schemas.department import DepartmentCreate, DepartmentRead, DepartmentUpdate
from app.schemas.error import ErrorResponse, InputErrorResponse, Pagination
from app.services import departments


router = APIRouter(tags=["departments"], responses={**AuthenticationResponses, 503: {"model": ErrorResponse}, 500: {"model": ErrorResponse}})
DepartmentId = Annotated[int, Path(gt=0, le=2147483647)]


@router.get("/departments", response_model=list[DepartmentRead], summary="分页读取部门")
def get_departments(actor: CurrentActor, session: DatabaseSession, page: Annotated[Pagination, Query()]):
    return departments.list_departments(session, actor, page)


@router.get(
    "/departments/{id}", response_model=DepartmentRead, summary="读取部门详情",
    responses={404: {"model": ErrorResponse}},
)
def get_department(actor: CurrentActor, session: DatabaseSession, id: DepartmentId):
    return departments.get_department(session, actor, id)


@router.post(
    "/departments", response_model=DepartmentRead, status_code=201, summary="创建部门",
    openapi_extra=WRITE_OPENAPI,
    description="名称去除首尾空白后为 1～100 个字符，且在当前组织内必须唯一。",
    responses={409: {"model": ErrorResponse}, 422: {"model": InputErrorResponse}},
)
def post_department(payload: DepartmentCreate, actor: CurrentActor, session: DatabaseSession, response: Response):
    department = departments.create_department(session, actor, payload)
    response.headers["Location"] = f"/departments/{department.id}"
    return department


@router.patch(
    "/departments/{id}", response_model=DepartmentRead, summary="修改部门名称",
    openapi_extra=WRITE_OPENAPI,
    description="当前仅支持 name，必须提供非空名称；拒绝空请求、null 和额外字段。",
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}, 422: {"model": InputErrorResponse}},
)
def patch_department(payload: DepartmentUpdate, actor: CurrentActor, session: DatabaseSession, id: DepartmentId):
    return departments.update_department(session, actor, id, payload)


@router.delete(
    "/departments/{id}", status_code=204, response_class=Response, summary="删除空部门",
    openapi_extra=WRITE_OPENAPI,
    description="部门仍有员工或任务时返回 409，不级联删除员工或任务。成功返回 204，无响应体。",
    responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
def delete_department(actor: CurrentActor, session: DatabaseSession, id: DepartmentId):
    departments.delete_department(session, actor, id)
    return Response(status_code=204)
