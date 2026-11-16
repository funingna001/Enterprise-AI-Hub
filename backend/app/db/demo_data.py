from datetime import date

from app.models import Department, Employee, Task


# 仅供开发演示，不代表真实员工身份，也不能作为登录凭据。
# 小范围固定 ID 便于识别和重复执行；冲突时必须停止，不覆盖原记录。
DEMO_PREFIX = "[DEMO]"

DEMO_DEPARTMENTS = (
    {"id": 1, "name": "[DEMO] 研发部"},
    {"id": 2, "name": "[DEMO] 运营部"},
)
DEMO_EMPLOYEES = (
    {"id": 1, "name": "[DEMO] 员工甲", "department_id": 1},
    {"id": 2, "name": "[DEMO] 员工乙", "department_id": 2},
)
DEMO_TASKS = (
    {
        "id": 1, "title": "[DEMO] 整理项目需求", "assignee_id": 1,
        "description": "开发演示任务，不代表真实业务。",
        "status": "todo", "priority": "high", "due_date": date(2026, 11, 20),
    },
    {
        "id": 2, "title": "[DEMO] 编写协作说明", "assignee_id": 2,
        "description": "开发演示任务，不代表真实业务。",
        "status": "in_progress", "priority": "medium", "due_date": date(2026, 11, 22),
    },
    {
        "id": 3, "title": "[DEMO] 验证未分配任务", "assignee_id": None,
        "description": "仅验证负责人可空，不关联真实身份。",
        "status": "done", "priority": "low", "due_date": None,
    },
)

# 按外键依赖顺序处理，先部门、再员工、最后任务。
DEMO_TABLES = (
    (Department, "name", DEMO_DEPARTMENTS),
    (Employee, "name", DEMO_EMPLOYEES),
    (Task, "title", DEMO_TASKS),
)
