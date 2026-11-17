# Enterprise AI Hub

企业智能任务与知识协作平台，用于本科毕业设计、AI 应用工程求职作品和长期技术积累。

项目方向是企业任务管理、RAG 企业知识库和 AI Agent 任务执行。采用模块化单体架构，逐步完成可测试的业务闭环。

## 当前进度

- Day 1 第 1 阶段已完成：FastAPI 健康接口、环境配置、自动测试和后端启动说明。
- 第 2 阶段已完成：Vue 3 + Vite + Element Plus 首页、跨域配置及前后端真实联通。
- 第 3 阶段已完成：干净环境复现、完善 Windows 文档、本地 Git 初始化及忽略规则检查。
- Day 2 步骤 1 已完成：独立 MySQL 配置、SQLAlchemy Engine/Session 和真实 MySQL 只读连接检查。
- Day 2 步骤 2 已完成：三张业务表、约束与关系、结构预检查及显式安全初始化。
- Day 2 步骤 3 已实现，等待验收：演示数据清单、安全重复填充、只读 ORM 查询与事务回滚测试。
- Day 3 已实现，等待亲自验收：部门、员工、任务列表、任务详情和创建任务 API，按 API → Schema / Service → Model / DB 分层。
- Day 4 已实现，等待亲自验收：任务状态修改、按状态和负责人筛选、事务回滚与真实 MySQL 测试。
- Day 5 已实现，等待亲自验收：业务导航、真实任务列表、创建表单、状态更新、部门/员工查询及统一 API 请求模块。

当前提供 MySQL 连接检查、业务表初始化、演示数据填充、只读查询示例以及六个业务 API。Day 2 的演示清单包含 2 个部门、2 名员工和 3 个任务，实际记录数会随手动验收增加；所有演示身份都不是登录认证。尚未实现登录、RAG 或 Agent。`GET /health` 仅表示应用可以响应 HTTP 请求，不表示 MySQL、模型服务或其他依赖健康。`APP_ENV` 当前用于标记运行环境，不会自动启用认证或其他安全能力。

## 技术与边界

- 后端：Python、FastAPI、Pydantic、Pydantic Settings。
- 测试：pytest、HTTPX、FastAPI TestClient。
- 数据库：MySQL、SQLAlchemy、PyMySQL；ORM 模型映射部门、员工和任务三张表。
- 前端：Vue 3、Vite、Element Plus；使用原生 `fetch`，只通过 API 访问后端。
- 后续 AI：RAG 与 Agent 通过清晰接口扩展；Agent 通过受控工具调用业务服务，不直接执行任意 SQL。

后续业务遵循 API → Service → Model / DB 的调用关系。当前已有实际 Model / DB 模块，业务 API 和 Service 随后续业务逐步增加；初始化通过显式 CLI 执行，应用启动不会自动建表。

## 当前目录

```text
Enterprise AI Hub/
├── .env.example
├── .gitattributes
├── .gitignore
├── README.md
├── backend/
│   ├── .venv/                 # 本地虚拟环境，不提交
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py            # 创建应用、注册跨域中间件和路由
│   │   ├── api/health.py      # HTTP 健康检查接口
│   │   ├── api/departments.py # 部门列表
│   │   ├── api/employees.py   # 员工列表
│   │   ├── api/tasks.py       # 任务筛选、详情、创建和状态修改
│   │   ├── core/config.py     # 读取环境变量及项目根 .env
│   │   ├── db/session.py      # 按需创建 Engine 和 Session 工厂
│   │   ├── db/dependencies.py # 每请求 Session 与应用连接池
│   │   ├── db/base.py         # ORM 模型基类
│   │   ├── db/initialize.py   # 结构预检查与缺失表创建
│   │   ├── db/demo_data.py    # 带标记的固定演示清单
│   │   ├── db/seed.py         # 全清单检查及事务填充
│   │   ├── models/department.py
│   │   ├── models/employee.py
│   │   ├── models/task.py
│   │   ├── services/          # 查询、业务检查、事务与业务异常
│   │   └── schemas/           # 健康及业务请求响应、分页与错误契约
│   ├── tests/
│   │   ├── test_health.py
│   │   ├── test_config.py
│   │   ├── test_cors.py
│   │   ├── test_db_config.py
│   │   ├── test_db_initialization.py
│   │   ├── test_mysql_models.py
│   │   ├── test_demo_seed.py
│   │   ├── test_query_examples.py
│   │   ├── test_business_api.py
│   │   └── test_business_api_mysql.py
│   ├── scripts/db.py          # 显式检查、初始化、填充与查询命令
│   ├── scripts/query_examples.py
│   ├── pytest.ini
│   ├── requirements.txt
│   └── requirements-dev.txt
└── frontend/
    ├── .env.example           # 公开的前端配置示例
    ├── index.html
    ├── package.json
    ├── package-lock.json      # 前端依赖锁文件
    ├── vite.config.js         # 固定开发地址和端口
    └── src/
        ├── main.js
        ├── App.vue            # 导航与页面容器
        ├── style.css
        ├── api/               # client.js 统一请求及各资源 API
        ├── constants/tasks.js # 状态与优先级中文映射
        ├── components/TaskForm.vue
        └── views/             # 任务、部门、员工及服务状态
```

Python 包目录包含 `__init__.py`。`services/` 已承载当前业务逻辑。`frontend/node_modules/` 和 `frontend/dist/` 是本地产物，已被忽略。

## 新机器使用前的准备

| 工具 | 本阶段实际验证版本 | 检查方式 |
| --- | --- | --- |
| Python | 3.12.0 | 使用选定解释器的完整路径执行 `--version` |
| Node.js | 24.21.0 | `node --version` |
| npm | 11.19.0 | `npm.cmd --version` |
| Git | 2.55.0.windows.3 | `git --version` |

当前 `/health` 无需 MySQL 账号或业务库。单独运行数据库连接检查时，需要已存在的 MySQL 数据库和可访问该库的账号；本步骤不自动建库、建表或创建账号。安装依赖需要访问 PyPI 和 npm registry。

以下示例使用本机项目路径和 Python 安装路径。换电脑时需要替换这两处路径，再按顺序执行；每个新 PowerShell 窗口都应先进入项目根目录。存在多个 Python 时，直接指定解释器，避免使用到不同版本。

## Windows 11 后端启动步骤

以下命令在 PowerShell 中执行。项目声明目标为 Python 3.11+，本阶段实际验证的是本机 Python 3.12.0；其他版本尚未验证。依赖已固定版本，安装需要能够访问 PyPI。

### 1. 进入项目根目录

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
```

后续所有标注“项目根目录”的命令都从这里执行。路径包含空格，传递完整路径时需要引号。

### 2. 创建独立虚拟环境（仅首次）

本机 Python 3.12 的路径如下。换电脑时需要替换为该电脑的实际解释器路径。

```powershell
if (-not (Test-Path -LiteralPath '.\backend\.venv')) {
    & 'C:\Users\liangxiaowei\AppData\Local\Programs\Python\Python312\python.exe' -m venv '.\backend\.venv'
}
```

本阶段开发时已创建虚拟环境。直接调用其中的 `python.exe` 即可，不必激活环境或修改 PowerShell 执行策略。

### 3. 安装后端和测试依赖

```powershell
& '.\backend\.venv\Scripts\python.exe' -m pip install --index-url https://pypi.org/simple -r '.\backend\requirements-dev.txt'
& '.\backend\.venv\Scripts\python.exe' -m pip check
```

`requirements-dev.txt` 包含运行依赖和测试依赖。仅安装运行依赖时可以改为 `requirements.txt`。

两个依赖文件的首行包含 UTF-8 编码声明。不要删除：本机 Python 3.12 自带的 pip 23.2.1 在 Windows 中文区域设置下会默认按 GBK 读取文件，缺少声明时可能无法解析其中的中文注释。

### 4. 准备本地配置

```powershell
if (-not (Test-Path -LiteralPath '.\.env')) {
    Copy-Item -LiteralPath '.\.env.example' -Destination '.\.env'
}
```

默认值已经能启动服务，复制配置是为了便于本地调整；上述命令不会覆盖已有 `.env`。

| 配置项 | 默认值 | 用途 |
| --- | --- | --- |
| `APP_NAME` | `Enterprise AI Hub` | API 文档的应用标题 |
| `APP_ENV` | `development` | 环境标记，可选 `development`、`test`、`production` |
| `CORS_ORIGINS` | 本地前端的两个来源 | JSON 数组格式，见根目录 `.env.example`；自定义值会替换默认列表 |

配置优先级：进程环境变量 → 项目根目录 `.env` → 代码默认值。`.env` 路径由配置文件位置确定，不依赖当前工作目录。修改 `.env` 后请重启后端。

真实 `.env` 被 `.gitignore` 忽略，示例文件仅提供非敏感默认值。数据库密码和未来模型密钥通过本地配置或环境变量读取，不提交到仓库。

### 5. 启动后端

在项目根目录执行：

```powershell
& '.\backend\.venv\Scripts\python.exe' -m uvicorn app.main:app --app-dir backend --reload --reload-dir backend/app --host 127.0.0.1 --port 8000
```

保持这个 PowerShell 窗口打开，按 `Ctrl+C` 停止服务。`--reload` 用于开发时在 Python 源码变化后重启应用。

如果提示 8000 端口被占用，可以把命令中的端口改为 8001，同时修改后续验证地址和前端的 `VITE_API_BASE_URL`，无需结束其他程序。

### 6. 在另一个 PowerShell 窗口验证

```powershell
Invoke-RestMethod -Method Get -Uri 'http://127.0.0.1:8000/health'
```

预期 HTTP 状态码为 `200`，JSON 内容为：

```json
{"status":"ok","service":"enterprise-ai-hub"}
```

PowerShell 会把 JSON 显示为对象表格。如果需要查看原始内容和状态码：

```powershell
$healthResponse = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/health' -UseBasicParsing
$healthResponse.StatusCode
$healthResponse.Content
```

浏览器可以访问：

- [健康接口](http://127.0.0.1:8000/health)
- [交互式 API 文档](http://127.0.0.1:8000/docs)
- [OpenAPI 描述](http://127.0.0.1:8000/openapi.json)

### 7. 运行自动测试

在项目根目录执行，无需先启动后端，也不需要运行 MySQL：

```powershell
& '.\backend\.venv\Scripts\python.exe' -m pytest backend/tests -q
```

也可以在 `backend` 目录执行：

```powershell
Set-Location -LiteralPath '.\backend'
& '.\.venv\Scripts\python.exe' -m pytest -q
```

默认测试包含 118 项普通测试与 24 项默认跳过的真实 MySQL 测试。普通测试覆盖健康接口、配置、跨域、连接管理、模型、结构检查、演示填充、查询与业务接口，不连接 MySQL；真实数据库测试必须按步骤 2 或 Day 4 说明显式启用。

## Day 2 步骤 1：MySQL 连接检查

### 1. 安装新增依赖

更新代码后，在项目根目录执行已有的依赖安装命令即可：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
& '.\backend\.venv\Scripts\python.exe' -m pip install --index-url https://pypi.org/simple -r '.\backend\requirements-dev.txt'
& '.\backend\.venv\Scripts\python.exe' -m pip check
```

本步骤固定 SQLAlchemy 2.1.8、PyMySQL 1.2.4，并包含 `PyMySQL[rsa]` 所需的认证依赖，以支持 MySQL 8 常见认证方式。原有运行、测试依赖版本保持不变。

### 2. 在本地填写数据库配置

已在根目录不存在 `.env` 时从示例创建模板，模板密码为空。已有 `.env` 不会自动覆盖；缺少字段时请按 `.env.example` 手动补充。

| 配置项 | 示例或默认值 | 说明 |
| --- | --- | --- |
| `DB_HOST` | `127.0.0.1` | MySQL 主机，不能为空 |
| `DB_PORT` | `3306` | 端口范围为 1–65535 |
| `DB_NAME` | `enterprise_ai_hub_dev` | 必填，替换为实际已存在的开发库 |
| `DB_USER` | `enterprise_ai_hub_app` | 必填，替换为实际可访问该库的账号 |
| `DB_PASSWORD` | 空 | 必填，只在本地 `.env` 或环境变量中填写真实密码 |

示例库名和账号名不表示它们已被创建。如果还没有专用库或账号，先完成本机准备，再执行连接检查。密码可以用引号包裹，不要把真实密码贴进聊天或写入命令行参数。

`DatabaseSettings` 与应用的 `Settings` 分开加载，只有数据库命令需要数据库配置；缺少 `DB_` 配置不会阻止 `/health` 启动。密码使用 `SecretStr` 减少误显示，连接 URL 由 `URL.create()` 构造，密码包含 `@`、`#` 等字符时不需要手动编码。

首次准备开发库和专用账号时，可以参考以下 SQL；已完成准备并连接成功的环境无需重复执行。实际准备前先确认操作范围，并在本机 MySQL 管理客户端使用管理账号检查名称是否已被使用：

```sql
SELECT SCHEMA_NAME
FROM information_schema.SCHEMATA
WHERE SCHEMA_NAME = 'enterprise_ai_hub_dev';

SELECT User, Host
FROM mysql.user
WHERE User = 'enterprise_ai_hub_app';
```

若发现同名库或账号，先核对用途和权限，不重建、不重置密码。确认可以新增后，分步执行以下 SQL；密码占位文本必须在本机替换，并同步到本地 `.env`，不要把真实密码写入 README：

```sql
CREATE DATABASE IF NOT EXISTS enterprise_ai_hub_dev
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER 'enterprise_ai_hub_app'@'127.0.0.1'
    IDENTIFIED BY '<在本机替换为应用账号密码>';

GRANT SELECT ON enterprise_ai_hub_dev.*
    TO 'enterprise_ai_hub_app'@'127.0.0.1';
```

当前只读检查阶段只授予 `SELECT`，步骤 2 建表前再确认并补充建表所需权限。任何一条 SQL 报错时停止，不继续执行后续语句。连接时保持 `DB_HOST=127.0.0.1`，`DB_USER` 填专用账号名，`DB_PASSWORD` 填该账号的密码。准备操作需要单独确认，不由当前检查命令自动执行。

### 3. 执行只读检查

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
Push-Location '.\backend'
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.db check
$databaseCheckExitCode = $LASTEXITCODE
Pop-Location
$databaseCheckExitCode
```

`-X utf8` 明确本次 Python 进程的文本编码，方便终端和输出重定向时显示中文。当前 CLI 提供 `check`、`init`、`seed`、`query-examples`。

检查时只设置本连接的 UTC 会话时区并执行 `SELECT 1`，不访问或修改业务表。连接、读取和写入超时均设置为 5 秒，终端不输出完整连接字符串、密码或驱动异常原文。

| 退出码 | 含义 | 后续操作 |
| --- | --- | --- |
| `0` | `SELECT 1` 检查通过 | 说明本次凭据能连接所选数据库，不代表已有业务表或具备建表权限 |
| `1` | 连接或查询检查失败 | 本地核对 MySQL 服务、地址、端口、库名、凭据及访问权限；1045 表示认证失败，1049 表示目标库不存在 |
| `2` | 配置缺失或格式错误 | 按终端列出的 `DB_` 字段名修正配置 |
| `3` | `init` 结构不兼容或 `seed` 数据归属冲突 | 检查提示后人工核对，不自动改表或覆盖数据 |

默认空密码模板会返回配置错误，而不会尝试登录。

### 4. Engine 与 Session 的职责

`create_database_engine()` 创建连接管理器，真正获取连接时才访问 MySQL。`pool_pre_ping` 在复用连接时检查连接是否仍可用，`utf8mb4` 用于连接字符集。

`create_session_factory()` 创建会话工厂。后续业务使用 `with factory() as session` 管理会话，显式提交或回滚；工厂不会自动提交业务数据。创建 Engine 或 Session 本身都不能作为数据库已连通的证据。

## Day 2 步骤 2：三表与安全初始化

### ORM 与 SQL 表的对应关系

ORM 把 Python 类映射成 SQL 表，把对象属性映射成列。例如 `Department` 类对应 `departments` 表，`Department(name="研发部")` 表示一个尚未保存的部门对象；通过 Session 写入并提交后才形成持久记录。`Base.metadata` 保存这些表的结构定义，不是业务数据本身。

| Python 模型 | SQL 表与字段 | 约束 |
| --- | --- | --- |
| `Department` | `departments(id, name)` | 自增主键；名称非空且唯一，不能是空串或纯空格 |
| `Employee` | `employees(id, name, department_id)` | 部门外键必填；姓名非空但允许重名 |
| `Task` | `tasks(id, title, description, assignee_id, status, priority, due_date, created_at)` | 标题非空；负责人、描述、截止日期可空；状态和优先级受 CHECK 限制 |

```mermaid
erDiagram
    departments ||--o{ employees : "部门包含员工"
    employees o|--o{ tasks : "员工可负责任务"
```

`employee.department_id` 是实际保存的外键列；`employee.department` 是 ORM 提供的关联对象访问方式，不会另外新增一列。类似地，`department.employees` 是关联员工集合，`task.assignee` 是负责人对象。

- 三表使用 InnoDB、utf8mb4 和 utf8mb4_unicode_ci。
- 部门还有员工时，外键 `RESTRICT` 拒绝删除部门；员工删除时，任务保留并将负责人设为 NULL。ORM 不级联删除这些业务记录。
- 任务状态限定 `todo / in_progress / done`，默认 `todo`；优先级限定 `low / medium / high`，默认 `medium`。这两列使用 utf8mb4_bin，使 `DONE` 等不符合大小写约定的值也被拒绝。
- `due_date` 是可空 DATE，只表示截止日期；`created_at` 是非空 DATETIME(6)，由数据库 `UTC_TIMESTAMP(6)` 生成 UTC 时间，精确到微秒。DATETIME 不保存时区标识，应用读取后应按 UTC 理解，展示时再转换；这里不依赖 `timezone=True` 自动转换。
- 员工部门、任务负责人有索引，任务另有 `(status, due_date)` 组合索引。MySQL 自动建立的外键索引可满足单列索引要求，不重复创建等价索引。

### 初始化前权限与命令

当前开发库已经初始化。以下命令可用于新环境或重复核验。对新环境，先确认专用账号存在且具有 SELECT，再用管理账号补充：

```sql
GRANT CREATE, INDEX, REFERENCES, INSERT ON enterprise_ai_hub_dev.*
TO 'enterprise_ai_hub_app'@'127.0.0.1';
```

CREATE 用于表，INDEX 用于 SQLAlchemy 单独发出的普通索引语句，REFERENCES 用于外键。INSERT 用于后面的可回滚约束测试。本阶段不会执行 DELETE 或修改账号密码。

在 PowerShell 中先预览，再显式应用：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub\backend'
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.db init --dry-run
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.db init --apply
```

只写 `init` 会报缺少模式参数，不会默认建表。`--dry-run` 只检查；`--apply` 才会创建缺失表。再执行一次应显示“三张表已存在且结构兼容”。

预检查会核验 MySQL 版本、目标库、同名表/视图、列及默认值、主键、外键、唯一约束、CHECK 与启用状态、必要索引、存储引擎和字符集。拒绝系统库、同名视图及结构不兼容的已有表，结构冲突返回退出码 `3`；全部检查通过后才开始创建缺失表。

初始化不执行 ALTER、DROP、清空或演示数据写入。额外普通索引可以保留，但额外唯一约束会改变可写数据范围，因此视为不兼容。应用启动不会调用初始化。

**MySQL DDL 有隐式提交**：创建表或索引不能靠外层事务整体回滚。执行失败时，可能已有部分结构落库；应根据记录检查现状，不要删表重来。本工具对同库初始化使用命名锁串行执行，但不能阻止其他工具直接修改结构；初始化期间请不要同时在客户端改表。已有表缺少索引时工具也会停止，需确认后单独修复，不自动补改已有结构。

### 如何运行测试与手动验收

默认运行普通测试，真实 MySQL 测试会跳过：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
& '.\backend\.venv\Scripts\python.exe' -X utf8 -m pytest backend/tests -q
```

显式运行已经建表的开发库约束测试：

```powershell
$env:EAH_RUN_MYSQL_TESTS = '1'
try {
    & '.\backend\.venv\Scripts\python.exe' -X utf8 -m pytest backend/tests -q
} finally {
    Remove-Item Env:EAH_RUN_MYSQL_TESTS -ErrorAction SilentlyContinue
}
```

真实测试只允许名称以 `_dev` 或 `_test` 结尾的库，不创建/删除表；每次先验证现有结构，再在事务/保存点内插入测试对象并回滚，测试不会提交记录。回滚不恢复自增计数，所以 ID 可能跳号，这不表示业务记录丢失。不要在生产库上启用测试。

在数据库客户端刷新开发库，应看到三张业务表。仅完成步骤 2 时表为空，执行步骤 3 后会有演示记录。可执行以下只读 SQL 检查：

```sql
SHOW CREATE TABLE departments;
SHOW CREATE TABLE employees;
SHOW CREATE TABLE tasks;
SHOW INDEX FROM tasks;
SELECT COUNT(*) FROM departments;
SELECT COUNT(*) FROM employees;
SELECT COUNT(*) FROM tasks;
```

## Day 2 步骤 3：演示数据与只读查询

### 清单、标记与重复执行规则

`app/db/demo_data.py` 定义版本化演示清单，固定使用以下小范围 ID：

| 表 | 演示主键 | 记录 |
| --- | --- | --- |
| departments | 1、2 | `[DEMO] 研发部`、`[DEMO] 运营部` |
| employees | 1、2 | `[DEMO] 员工甲`、`[DEMO] 员工乙`，分别属于上述部门 |
| tasks | 1、2、3 | 整理需求、编写说明、验证未分配任务，标题均以 `[DEMO]` 开头 |

三条任务分别为 todo、in_progress、done。任务 3 不分配负责人，截止日期也为空；另外两条截止日期是固定示例日期，不会随每次运行自动延期。创建时间由数据库生成 UTC 时间。

固定 ID 与精确名称/标题共同标识本清单的记录，不能只按员工姓名或任务标题推断身份。`[DEMO]` 是本脚本保留的命名空间；演示员工不代表真实员工认证，更不能用于绕过未来登录和权限校验。

- 默认仅预览，显式 `--apply` 才提交；只允许库名以 `_dev` 或 `_test` 结尾。
- 先确认三表结构兼容，再完整检查三张表的数据归属，检查完成前没有任何插入。
- 主键不存在时补入；主键及稳定标记匹配时跳过，保留已有状态、负责人、部门归属、说明、优先级和日期等业务字段。
- 固定主键被其他记录占用、名字/标题标记不符，或保留前缀出现在非清单 ID 上，整批停止，不覆盖、不合并、不删除。
- 名字/标题是本清单的稳定标记，手动改名后再填充会要求人工核对，不会自动改回。
- 三表新增记录放在同一个 InnoDB 事务内，按部门、员工、任务顺序 flush；全部成功后提交，发生异常整体回滚。不使用 REPLACE、INSERT IGNORE 或更新式 upsert。
- 与初始化共用同库命名锁，且获取和释放均在同一物理连接；事务提交不自动释放命名锁。其他客户端直接改数据不受该锁保护，填充时请不要同时手动编辑清单记录。

固定 ID 不会重置已有自增计数。测试回滚已消耗的 ID 也不会恢复，后续新增记录出现 ID 间隔是正常现象。

### Windows PowerShell 命令

先审阅预览，再执行填充和查询：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub\backend'
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.db seed --dry-run
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.db seed --apply
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.db query-examples
```

首次空库预览中 `to_insert` 为 departments=2、employees=2、tasks=3。现在本机已经填充，再执行时应是 `inserted` 全为 0，`skipped` 为 2、2、3。没有 `--dry-run` 或 `--apply` 的 `seed` 命令会在加载配置前报参数错误。

填充只需要 SELECT、INSERT，步骤 2 的账号已经具备，不需要 UPDATE 或 DELETE；本步骤没有自动修改账号权限或本地配置。

### 查询示例在做什么

`scripts/query_examples.py` 只执行固定的 SQLAlchemy SELECT，不接受任意 SQL，不添加、刷新或提交数据。`session.no_autoflush` 防止查询意外发送调用方尚未保存的对象。

| 输出键 | ORM 查询 | 用途 |
| --- | --- | --- |
| employees | Employee 与 Department 的 join | 员工及其部门名称 |
| tasks | Task 与 Employee、Department 的 outerjoin | 任务及可空的负责人、部门信息 |
| todo_tasks | `Task.status == "todo"` | 使用绑定参数筛选待办任务 |
| status_counts | `group_by(Task.status)` 与 `count` | 全部任务的状态统计，缺失状态补 0 |

每个明细列表最多 20 条、按 ID 排序；统计覆盖当前库全部任务，不受明细限制，也不只统计演示记录。日期使用 ISO 格式，创建时间以 `Z` 明确标识 UTC。

例如，Python 查询形状：

```python
select(Employee.name, Department.name).join(
    Department, Employee.department_id == Department.id
)
```

对应 SQL 的含义：

```sql
SELECT employees.name, departments.name
FROM employees
JOIN departments ON employees.department_id = departments.id;
```

`outerjoin` 对应 LEFT OUTER JOIN：即使任务没有负责人，任务仍在结果中，负责人和部门字段为 null。当前仅有演示数据时，状态统计应为 `todo=1`、`in_progress=1`、`done=1`；以后添加业务任务，统计也会随之变化。

### 亲自验收

1. 刷新数据库客户端，三表记录数应为 2、2、3，员工和任务均可见 `[DEMO]` 标记。
2. 重复运行 `seed --apply`，确认没有新增，原创建时间和业务字段保持不变。
3. 运行 `query-examples`，确认任务 3 的负责人为 null、三个状态各 1 条；结果中的演示员工只是业务记录，不是登录身份。

```sql
SELECT id, name FROM departments ORDER BY id;
SELECT id, name, department_id FROM employees ORDER BY id;
SELECT id, title, assignee_id, status, priority, due_date, created_at
FROM tasks ORDER BY id;
```

## Day 3：业务 API MVP

### 分层与文件

- `app/api/departments.py`、`employees.py`、`tasks.py` 接收 HTTP 参数并调用 service。
- `app/schemas/department.py`、`employee.py`、`task.py` 定义响应，`TaskCreate` 校验创建请求；`error.py` 定义分页参数和错误响应。
- `app/services/departments.py`、`employees.py`、`tasks.py` 执行查询、负责人存在性检查和任务创建事务；`exceptions.py` 定义业务异常。
- `app/db/dependencies.py` 为每个请求提供独立 Session，每个应用复用一个延迟创建的连接池，关闭应用时释放连接池。
- `app/main.py` 注册路由、业务异常与脱敏数据库异常处理，并允许指定来源的 POST JSON 预检。
- 复用 Day 2 的三张 ORM 模型，不修改表结构。应用启动不建表、不填充演示数据，`/health` 和 Swagger 不要求数据库配置。

### API 契约

列表接受 `offset`（默认 0，非负）和 `limit`（默认 100，范围 1～100），按 ID 升序返回 JSON 数组；没有数据时为 `[]`。

| 接口 | 成功响应 | 错误响应 |
| --- | --- | --- |
| `GET /departments` | 200，`[{id, name}]` | 参数不合法 422 |
| `GET /employees` | 200，`[{id, name, department_id}]` | 参数不合法 422 |
| `GET /tasks` | 200，任务数组 | 参数不合法 422 |
| `GET /tasks/{id}` | 200，单个任务 | 不存在 404；ID 格式或范围不合法 422 |
| `POST /tasks` | 201，已保存任务；Location 指向 `/tasks/{id}` | 输入或负责人不存在 422；并发数据冲突 409 |

业务接口遇到数据库配置缺失、连接不可用或连接池超时返回脱敏 503，其他未预期数据库错误返回脱敏 500。业务错误使用 `{"detail":"错误说明"}`；Pydantic 输入校验错误的 `detail` 是字段错误列表。输入校验响应可能包含提交的业务字段，请勿在业务请求中填写凭据。

任务响应包含 `id, title, description, assignee_id, status, priority, due_date, created_at`。日期为 `YYYY-MM-DD`，创建时间是带 `Z` 标识的 UTC ISO 时间；未分配负责人、未填描述或截止日期时相应字段为 null。

创建规则：

- `title` 必填，去除首尾空白后为 1～200 字符，允许重复标题。
- `status` 限定 `todo / in_progress / done`，省略时为 `todo`；`priority` 限定 `low / medium / high`，省略时为 `medium`。
- `assignee_id` 可省略或为 null，填写时必须是有效正整数员工 ID；不接受布尔值、数字字符串或超出 MySQL INT 范围的 ID。
- `description`、`due_date` 可省略或为 null。描述的 UTF-8 编码不能超过 MySQL TEXT 的 65535 字节容量；日期不要求晚于今天。
- 请求拒绝额外字段；`id`、`created_at` 由数据库生成。
- service 在同一事务内检查负责人并插入，完成提交后才返回 201；失败回滚。重复发送 POST 会创建多条任务，请勿连续点击 Execute。

### Windows PowerShell 运行

已按 Day 2 配置本地 `.env` 和初始化三表，专用账号需要 SELECT、INSERT。无需新增权限或安装新依赖。

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
& '.\backend\.venv\Scripts\python.exe' -m pip check
& '.\backend\.venv\Scripts\python.exe' -X utf8 -m pytest backend/tests -q
& '.\backend\.venv\Scripts\python.exe' -m uvicorn app.main:app --app-dir backend --reload --reload-dir backend/app --host 127.0.0.1 --port 8000
```

第三条为普通测试；最后一条保持服务运行，按 Ctrl+C 停止。另开 PowerShell 可验证：

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/departments'
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/employees'
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/tasks?offset=0&limit=100'
```

显式启用真实 MySQL 全套测试：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
$env:EAH_RUN_MYSQL_TESTS = '1'
try {
    & '.\backend\.venv\Scripts\python.exe' -X utf8 -m pytest backend/tests -q
} finally {
    Remove-Item Env:EAH_RUN_MYSQL_TESTS -ErrorAction SilentlyContinue
}
```

新增真实接口测试通过依赖覆盖，把请求 Session 绑定到真实 MySQL 连接和保存点；service 仍执行真实 SQL 和 commit，测试外层事务最终回滚，且新连接确认测试记录没有持久化。只允许 `_dev` / `_test` 库；回滚可能消耗自增 ID。

### Swagger 亲自验收

1. 启动后端，打开 [Swagger](http://127.0.0.1:8000/docs)。先运行 `GET /departments`、`GET /employees` 和 `GET /tasks` 的 Try it out → Execute，确认 200，并记录实际存在的员工 ID。
2. 在 `POST /tasks` 输入下面请求；把 `assignee_id` 替换为上一步的员工 ID，或填 null。点击一次 Execute，预期 201，响应有新 ID、UTC 创建时间和 Location 响应头。**这一步会真实保存一条手动验收任务。**

```json
{
  "title": "手动验收：整理业务需求",
  "description": "通过 Swagger 验证创建接口",
  "assignee_id": 1,
  "status": "todo",
  "priority": "medium",
  "due_date": "2026-11-20"
}
```

3. 使用新 ID 调用 `GET /tasks/{id}`，确认 200 且字段一致。刷新任务列表或数据库客户端，确认已持久化；任务较多时使用 offset 翻页。
4. 分别把标题改成纯空格、status 改成 blocked、priority 改成 urgent，预期 422。填写查询确认不存在的正整数负责人 ID，预期 422；详情查询不存在的任务 ID，预期 404。
5. 省略负责人或填 null 创建任务，确认允许未分配；省略 status、priority，确认默认 todo、medium。

本阶段未提供删除接口，手动验收记录会保留。Day 3 阶段的前端为健康状态页；Day 5 已增加任务管理页面，业务接口也可通过 Swagger 或 PowerShell 使用。

### 三个理解问题

1. 为什么标题、枚举校验放在 Schema，而负责人存在性检查放在 service？这两类校验分别依赖什么信息？
2. 为什么先检查负责人仍然需要数据库外键？如果另一个事务在检查后删除了员工，会发生什么？
3. service 执行 commit 后，真实接口测试为什么仍能回滚？请求 Session、保存点和外层事务分别由谁管理？

对应答案、代码位置和阅读顺序见文末的 [Day 3 知识问答](#day3-qa)。

## Day 4：任务状态与条件筛选

### 新增和扩展的 API 契约

```http
PATCH /tasks/{id}/status
Content-Type: application/json

{"status": "in_progress"}
```

状态修改请求由 `TaskStatusUpdate` 校验：status 必填，只能是 `todo`、`in_progress`、`done`；不接受 null、大小写变体或其他字段。三个合法状态之间允许直接切换，重复设置同一状态仍返回 200。接口仅更新 status，保留标题、描述、负责人、优先级、日期和创建时间。

| 情况 | HTTP 响应 |
| --- | --- |
| 正常更新或重复设置相同状态 | 200，返回完整 TaskRead |
| 合法请求找不到任务 | 404，`{"detail":"任务不存在"}` |
| 请求状态缺失、非法、包含额外字段，或路径 ID 格式/范围错误 | 422，detail 为字段校验错误列表 |
| 数据完整性冲突 | 409，脱敏业务错误说明 |
| 数据库连接、锁等待等不可用，或其他数据库错误 | 沿用 503 / 500 脱敏响应 |

列表支持可选筛选条件，继续返回数组，按 ID 升序分页：

```http
GET /tasks?status=todo
GET /tasks?assignee_id=1
GET /tasks?status=todo&assignee_id=1&offset=0&limit=100
```

- status 和 assignee_id 均可省略；同时提供时使用 AND，只有同时匹配的任务会返回。
- 筛选先于分页，offset 默认 0 且非负，limit 默认 100 且为 1～100。
- assignee_id 为正整数，最大值 2147483647；不存在的员工 ID 或没有匹配任务时返回 200 和 `[]`。
- 非法状态、空状态、非法负责人值返回 422。省略 assignee_id 表示不按负责人限制；`assignee_id=null` 不是“未分配”筛选语法，会返回 422。

### 实现文件和事务范围

- `app/schemas/task.py`：新增 `TaskStatusUpdate` 和继承分页字段的 `TaskListQuery`，复用同一个 `TaskStatus` 枚举。
- `app/api/tasks.py`：接收参数并调用 service，声明 PATCH 的响应与错误契约。
- `app/services/tasks.py`：构造绑定参数的筛选查询；在 `with session.begin()` 内锁定任务行、修改 status、flush、refresh 并生成响应，完成提交后才返回结果。
- `app/main.py`：允许指定来源发起 PATCH JSON 请求，复用已有异常处理器。
- `tests/test_business_api.py`、`test_business_api_mysql.py`、`test_cors.py`：验证接口、非法输入、筛选、状态更新、回滚、资源恢复和预检。

`session.get(Task, id, with_for_update=True)` 对目标行加锁，使并发状态修改按行串行执行。请求只允许 status，service 也只给该字段赋值；发生查找失败、flush/refresh 或提交异常时，事务回滚。响应中的 200 只在提交成功后返回。本步骤不修改表结构和依赖版本。

### 数据库权限

现有账号需要 SELECT 和任务状态列的 UPDATE 权限；集成测试还会使用已具备的 INSERT。用户已在管理客户端补充以下最小授权，程序不会自行执行授权：

```sql
GRANT UPDATE (status) ON enterprise_ai_hub_dev.tasks
TO 'enterprise_ai_hub_app'@'127.0.0.1';
```

新环境使用实际专用库和账号名，由管理账号准备权限；不要向应用配置管理账号密码。

### Windows PowerShell 运行与测试

在项目根目录运行普通测试，再启动后端：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
& '.\backend\.venv\Scripts\python.exe' -m pip check
& '.\backend\.venv\Scripts\python.exe' -X utf8 -m pytest backend/tests -q
& '.\backend\.venv\Scripts\python.exe' -m uvicorn app.main:app --app-dir backend --reload --reload-dir backend/app --host 127.0.0.1 --port 8000
```

启用真实 MySQL 全套测试，无需先启动 HTTP 服务：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
$env:EAH_RUN_MYSQL_TESTS = '1'
try {
    & '.\backend\.venv\Scripts\python.exe' -X utf8 -m pytest backend/tests -q
} finally {
    Remove-Item Env:EAH_RUN_MYSQL_TESTS -ErrorAction SilentlyContinue
}
```

真实测试只在 `_dev` / `_test` 库中新建带唯一标记的测试任务，对这些任务做状态修改。请求 Session 使用保存点，最外层事务最终回滚；随后使用新连接确认测试记录不存在，不删除或覆盖已有记录。其中一项测试在真实 UPDATE 已 flush 后故意抛错，再用新请求确认原状态已恢复，且后续更新仍可成功。回滚可能消耗自增 ID。

### Swagger 和 PowerShell 亲自验收

1. 打开 [Swagger](http://127.0.0.1:8000/docs)，用 POST /tasks 创建一条“Day 4 手动验收”任务，记录返回的 ID，后续操作使用这条任务。
2. 调用 PATCH /tasks/{id}/status，依次设置 in_progress、done，确认 200；再次设置 done 仍为 200。用详情接口和数据库客户端确认只有 status 改变。
3. 分别按 status、assignee_id 查询，再同时设置两个条件，核对结果；更换 offset、limit 验证筛选后的分页。负责人 ID 请从员工接口获取。
4. 用不存在的任务 ID 和合法状态验证 404；把状态改成 blocked、DONE、null 或省略 status，验证 422，原任务状态保持不变。

下面的命令会真实修改你指定的任务。把示例 ID 123 替换为刚创建的验收任务 ID：

```powershell
$taskId = 123
$statusBody = @{ status = 'in_progress' } | ConvertTo-Json -Compress
Invoke-RestMethod -Method Patch -Uri "http://127.0.0.1:8000/tasks/$taskId/status" -ContentType 'application/json' -Body $statusBody
Invoke-RestMethod -Uri "http://127.0.0.1:8000/tasks/$taskId"
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/tasks?status=in_progress&assignee_id=1&offset=0&limit=100'
```

手动验收创建和修改的任务会保留，自动测试的外层回滚不会撤销 Swagger 或 PowerShell 的正常请求。

### 错误如何经过各层

1. FastAPI/Pydantic 校验请求体、路径和查询参数；不合法时返回 422，不执行更新 service。字段错误保留当前框架的 detail 列表格式。
2. 合法参数进入路由，路由调用 service。service 在事务中找不到任务时抛出 `TaskNotFoundError`，事务退出并回滚，`main.py` 的异常处理器转换为 404 和固定业务说明。
3. service 执行数据库写入时，完整性异常转换为 `TaskConflictError`，返回 409；其余数据库异常在事务回滚后交给现有 SQLAlchemy 异常处理器，返回脱敏 503 或 500。客户端不接收 SQL、凭据或驱动异常原文。

三个问题及完整解释见文末 [Day 4 知识问答](#day4-qa)。

## Day 5：业务前端与浏览器验收

本机已验证 Node.js 24.21.0、npm 11.19.0。前端使用 Vue 3.5.45、Vite 8.3.8、Element Plus 2.14.8，直接依赖固定版本，间接依赖由 `package-lock.json` 锁定。

### 页面与接口对应

| 导航 | 页面行为与数据来源 |
| --- | --- |
| 任务管理 | GET /tasks 列表、状态与负责人 AND 筛选；POST /tasks 创建；PATCH /tasks/{id}/status 修改状态 |
| 部门查询 | GET /departments 读取 ID、名称并分页 |
| 员工查询 | GET /employees 读取员工，结合部门接口展示所属部门 |
| 服务状态 | GET /health 显示真实健康请求结果及最近检查时间 |

所有业务记录和负责人选项来自 FastAPI；前端仅定义状态、优先级的中文标签。列表响应为数组，没有总条数字段，因此每页展示 20 条，请求 21 条用于判断是否还有下一页，页面显示当前页及本页条数。负责人、部门选项按每批 100 条读取完整目录，不只取第一页。

创建弹窗包含标题、描述、负责人、初始状态、优先级和截止日期。负责人提交数字 ID，留空提交 null；日期格式为 YYYY-MM-DD。标题去除首尾空白后校验 1～200 个字符，描述按 UTF-8 字节校验 TEXT 容量。后端 422 字段错误映射到表单，字符串业务错误显示提示；失败保留填写内容。

`api/client.js` 统一读取 VITE_API_BASE_URL、编码查询参数、发送 JSON、处理 HTTP/网络/超时错误，并区分取消请求。业务请求超时为 10 秒，健康请求为 5 秒。页面切换会取消读取；切换筛选还校验请求序号，避免旧响应覆盖新结果。创建和状态更新不自动重试，操作期间禁用相应按钮。写请求超时或连接中断时提示“操作结果尚未确认”，需要刷新核实后再决定是否重试。

状态修改等待服务器成功响应后重新读取当前筛选页；失败保留原状态。状态从待办变为已完成时，如果当前筛选为待办，该任务将从结果中移除。组织目录加载失败时有独立提示和重试，任务仍可按员工编号显示；创建时可以显式选择未分配。

### 改动文件与原因

| 文件 | 原因 |
| --- | --- |
| frontend/src/App.vue | 菜单导航、页面容器与中文配置，按页面异步加载 |
| frontend/src/main.js、style.css | Element Plus 样式、业务布局和窄屏适配 |
| frontend/src/api/client.js | 地址配置、统一请求、取消、超时和错误解析 |
| frontend/src/api/tasks.js、departments.js、employees.js、health.js | 资源接口封装及响应格式检查 |
| frontend/src/constants/tasks.js | 枚举值到中文标签的映射 |
| frontend/src/views/TasksView.vue、DepartmentsView.vue、EmployeesView.vue、HealthView.vue | 四个业务/服务页面 |
| frontend/src/components/TaskForm.vue | 创建表单、本地与服务端错误展示、防重复提交 |
| frontend/tests/api-client.test.js、package.json | Node 内置测试与 npm test 命令，不增加依赖 |
| README.md | 接口对应、运行、验收、实际结果和知识问答 |

### 1. 安装前端依赖

在项目根目录执行；本阶段开发时已安装，首次获取项目时执行即可：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
npm.cmd --prefix frontend ci
```

### 2. 准备前端公开配置

```powershell
if (-not (Test-Path -LiteralPath '.\frontend\.env')) {
    Copy-Item -LiteralPath '.\frontend\.env.example' -Destination '.\frontend\.env'
}
```

默认后端地址为 `http://127.0.0.1:8000`，不复制配置也能使用此默认值。需要更改地址时，修改 `frontend/.env`：

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:8000
```

根目录 `.env` 供后端读取，`frontend/.env` 供 Vite 读取。`VITE_` 变量会进入浏览器代码，只能保存公开配置，禁止填写数据库密码或模型密钥。修改前端配置后重启 Vite；已生成的构建产物需要重新构建。

### 3. 同时运行前后端

先在一个 PowerShell 窗口运行后端：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
& '.\backend\.venv\Scripts\python.exe' -m uvicorn app.main:app --app-dir backend --reload --reload-dir backend/app --host 127.0.0.1 --port 8000
```

保持后端窗口运行，在另一个 PowerShell 窗口进入项目根目录并启动前端：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
npm.cmd --prefix frontend run dev
```

浏览器访问 [前端首页](http://127.0.0.1:5173/)。Vite 固定监听 `127.0.0.1:5173`，端口被占用时明确报错，不会悄悄换到其他端口。两个服务均按 `Ctrl+C` 停止。

后端通过 `CORSMiddleware` 精确允许 `http://localhost:5173` 和 `http://127.0.0.1:5173`，当前开放 GET、POST、PATCH 和 Content-Type 请求头，不启用凭证。前端直接请求后端，没有通过开发代理绕过跨域检查。如果更改前端端口，需要同时修改 Vite 配置和根 `.env` 的 `CORS_ORIGINS`，再重启两个服务。

### 4. 手动验收

1. **查看真实列表**：打开 http://127.0.0.1:5173/，默认进入任务管理。对照 Swagger 的 GET /tasks 或数据库客户端核对 ID、标题、状态、负责人、优先级、日期。未分配负责人显示“未分配”，日期为空显示“—”。
2. **检查导航和组织目录**：依次点击部门查询、员工查询，核对部门名称和员工归属。再进入服务状态，确认“后端服务已连接”和 enterprise-ai-hub，点击“重新检查”核对检查时间变化。
3. **检查筛选和分页**：回到任务管理，分别选择状态、负责人，再组合选择；清空筛选应恢复列表。更改筛选后回到第 1 页。数据超过 20 条时下一页可点击；数据不足时按钮禁用。空结果应显示明确提示。
4. **本地校验**：点击“创建任务”，直接确认或填写纯空格标题，预期标题下显示错误，弹窗保留。标题超长或描述超出字节限制也不能提交。
5. **真实创建**：填写“Day 5 手动验收”，选择真实员工或留空，指定状态、优先级和可选日期。点击一次“确认创建”，提交期间按钮显示加载，成功后显示新 ID。列表按 ID 升序排列，新任务可能在后面的页，或受当前筛选条件限制；可清空筛选后翻页，或按返回 ID 在 Swagger 查询。刷新浏览器和数据库客户端，确认已保存。
6. **状态修改**：在任务行的状态控件中修改为进行中、已完成，核对成功提示和刷新后的状态；当任务不再满足当前状态筛选时，应从当前结果中消失。
7. **请求失败与恢复**：停止后端，点击刷新列表，预期明确失败提示，页面不填充假数据。重启后端后点击重试加载任务，应恢复真实列表。服务状态页也可用“重新检查”验证恢复。正常读取超时为 10 秒，健康检查为 5 秒。
8. **查看请求与字段校验**：按 F12 打开 Network，查看创建请求的 Payload 和 Response，确认状态值、数字负责人 ID 和服务器响应。自动浏览器测试通过注入符合后端格式的 422 响应验证字段错误展示和内容保留；正常表单会提前拦截空标题。后端真实 422 行为由 pytest 接口测试单独验证。
9. **窄屏与控制台**：用浏览器设备工具切换到 390px 宽度，检查导航、筛选和弹窗；任务表格可在表格区域横向滚动。Console 不应出现未捕获的页面异常。

手动创建和修改使用真实开发库，会保留记录。自动浏览器测试使用自己的事务和独立测试记录，结束后回滚；不会撤销你通过正常页面保存的内容。发生创建超时或网络中断时，先刷新或按标题核实，避免重复创建。

只打开前端而没有启动后端时，错误提示是预期行为。前端构建成功也不能代替真实接口联通验收。

### 5. 前端测试与构建检查

```powershell
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

测试使用 Node 内置测试工具，覆盖查询编码、请求类型、422 错误、取消、超时、写入结果不确定性、响应校验和目录分页。构建成功后输出到 `frontend/dist/`。本阶段在本地运行，不部署网站。

三个问题及完整解释见文末 [Day 5 知识问答](#day5-qa)。

## 本地 Git 状态与检查

当前分支为 `main`，已有 Git 提交并连接到远程 `origin`。日常修改前先检查工作区；本次数据库步骤开始时工作区干净。`M` 表示已跟踪文件有修改，`??` 表示新增文件尚未跟踪。

在项目根目录检查：

```powershell
git status --short --branch
git check-ignore -v .env frontend/.env backend/.venv/pyvenv.cfg frontend/node_modules/vue/package.json frontend/dist/index.html
git check-attr text eol -- README.md backend/app/main.py frontend/src/App.vue
```

`.gitignore` 忽略真实 `.env` 及其变体、虚拟环境、缓存、前端依赖和构建产物，并保留两个 `.env.example`。被忽略的文件仍保存在本地磁盘上。`.gitattributes` 统一文本换行为 LF，减少跨平台的换行差异。

本次数据库步骤没有执行暂存、提交或推送。验收通过后建议单独提交：`feat: add mysql connection configuration and check command`。

## 验证记录

### 第 1 阶段

2026-11-14，在 Windows 11、Python 3.12.0 的项目虚拟环境中完成：

- `pip check`：通过，未发现依赖冲突。
- pytest：`3 passed, 1 warning`。请求测试在 Codex 执行沙箱内停滞，中止后在沙箱外执行通过。
- 按上述带 `--reload` 的命令启动服务，真实 HTTP 请求确认 `/health`、`/docs`、`/openapi.json` 均返回 200；健康响应内容符合约定。
- 验证后已停止本次启动的服务；手动验收时需要重新启动。

已知依赖提示：当前 Starlette 的 TestClient 仍兼容 `httpx`，但提示应迁移到 `httpx2`。尝试从官方 PyPI 安装 `httpx2` 时连续遇到 TLS 连接中断，因此本阶段保留已验证的 `httpx==0.28.1`，没有屏蔽弃用提示。该提示不影响上述测试通过，后续网络恢复后再迁移并重新验证。

### 第 2 阶段

2026-11-14，完成以下检查：

- 完整后端测试：`11 passed, 1 warning`；包含新增的 8 项跨域测试，依赖弃用提示同第 1 阶段。
- `pip check`：通过。
- 前端安装成功，npm 安装检查报告 `0 vulnerabilities`；`npm run build` 通过。
- Vite 构建在执行沙箱内首次因文件路径访问限制报 EPERM，沙箱外构建成功，无需修改代码。
- 真实 HTTP：前端首页和健康接口均返回 200；后端对允许来源返回准确的 `Access-Control-Allow-Origin`。
- 使用本机 Chrome 独立临时配置进行真实浏览器检查：跨域读取成功、阻断请求后的错误提示、重试恢复、等待状态和 5 秒超时反馈均通过。
- 390px 窄屏无横向溢出；上述交互没有未捕获的页面运行异常。
- 验证后已停止本次启动的前后端服务及临时浏览器；手动验收时按上文重新启动两个服务。

### 第 3 阶段

2026-11-14，在独立临时副本中复现；没有复用原项目的 `.venv` 或 `node_modules`，两个本地 `.env` 均由示例文件复制：

- 用本机 Python 3.12.0 创建全新虚拟环境，按 `requirements-dev.txt` 安装固定版本依赖。
- 首次安装发现 pip 23.2.1 按 GBK 解码中文注释而失败；给两个依赖文件添加 UTF-8 编码声明后，原命令安装成功，未更改任何依赖版本。
- 干净环境中 `pip check` 通过，后端测试为 `11 passed, 1 warning`；弃用提示仍为第 1 阶段记录的 TestClient 依赖提示。
- 在新的前端目录执行 `npm ci` 成功，安装检查报告 `0 vulnerabilities`，随后构建通过。
- 按 README 命令从临时副本启动两个服务；首页、健康接口、API 文档及 OpenAPI 均正常，允许来源的跨域响应头正确。
- 真实 Chrome 检查通过：健康请求、失败提示、重试恢复、加载与 5 秒超时，以及 390px 窄屏布局，无未捕获的页面异常。
- 原项目初始化 `main` 分支；9 个应忽略路径、7 个应可跟踪路径的 Git 检查均通过；27 个候选源文件中未发现常见 API 密钥或私钥格式。
- 已停止本次启动的服务和临时浏览器，原项目依赖环境及本地配置未覆盖。

### Day 2 步骤 1

2026-11-15：

- 安装 SQLAlchemy、PyMySQL 及认证依赖，并将实际版本固定到运行依赖文件；`pip check` 通过。
- 完整后端测试：`27 passed, 1 warning`，其中新增 16 项数据库配置与 CLI 测试；弃用提示为原有 TestClient 依赖提示。
- 新增测试验证配置优先级、空凭据及端口范围、密码特殊字符、错误输出不回显输入、Engine/Session 懒连接、健康接口独立性及命令资源释放。
- 本地 `.env` 在原先不存在时创建，已验证被 Git 忽略；示例密码为空，用户在本机填写后执行真实连接检查。
- 首次真实连接检查返回退出码 `1`，仅提取驱动数值错误码确认是 MySQL `1045` 认证失败；当时程序使用 `enterprise_ai_hub_app`，用户截图中的管理连接配置使用 `root`。该错误本身不能说明目标库是否存在。
- 新增 1045 认证失败和 1049 库不存在的固定提示，不回显原始驱动异常或密码；相关回归用例已通过。
- 数据库认证失败时，按 README 启动后端并真实请求 `/health`，HTTP 200、响应内容正确；验证后已停止本次服务。
- 全部 30 个锁定包与当前虚拟环境一致。开发库和账号由用户在本机客户端准备，助手未执行建库或账号授权 SQL。
- 用户完成准备并报告成功后，助手重新执行 `python -X utf8 -m scripts.db check`，真实返回“数据库连接检查通过（SELECT 1）”，退出码 `0`。步骤 1 的数据库连接验收已通过；尚未执行业务表初始化或演示数据写入。
- 本步骤没有建库、建表或插入演示数据；前端代码保持原样。

### Day 2 步骤 2

2026-11-15：

- 用户确认执行步骤 2，补充了 CREATE、REFERENCES、INSERT，随后补充 INDEX 权限；助手没有修改账号密码或自动执行授权 SQL。
- 新增三张 ORM 表及结构预检查，`--dry-run` 首次识别三张缺失表；真实建表因缺少 INDEX 权限中断，表主体已落库。这验证了 MySQL DDL 不能整体回滚的限制。
- 比较结构时发现 MySQL 会显式反射继承的排序规则，以及非默认排序列上的相同字符集；修正等价格式比较，仍严格拒绝实际不同的类型、排序规则和约束，并添加回归测试。
- 补充 INDEX 授权后，仅补齐本次新建 tasks 表缺失的 `ix_tasks_status_due_date`；已有外键索引满足单列索引要求，未创建重复索引。没有删表或修改字段。
- 只读检查兼容后，连续两次执行 `init --apply` 均返回“无需创建：三张表已存在且结构兼容”。
- 默认测试为 `37 passed, 10 skipped, 1 warning`；显式启用真实 MySQL 后最终为 **`47 passed, 1 warning`**，10 项真实测试全部通过。`pip check` 通过，弃用提示仍为已有 TestClient 依赖提示。
- 真实测试覆盖关联对象、负责人可空、默认值、UTC 时间、非法状态/优先级、空标题、员工部门必填及外键有效性、事务回滚。CHECK 失败在当前驱动中归类为 OperationalError（3819），外键失败可能是 1216/1452；测试按具体约束错误码判断，没有放宽数据库约束。
- 最后只读确认 `departments`、`employees`、`tasks` 的记录数都为 **0**，没有提交测试记录或写入演示数据。未创建业务 API，未执行 Git 暂存、提交或推送。

### Day 2 步骤 3

2026-11-15：

- 开始前只读确认三表结构兼容且记录数全为 0；新增演示清单、预检查与事务填充、固定只读 ORM 查询及 CLI 入口，没有变更表结构、账号权限、依赖版本或本地 `.env`。
- 单元测试验证缺失项预览、三表归属冲突时写入前停止、已有业务字段保留、仅补缺失项、脏会话拒绝、开发库护栏和命令显式模式。
- 在空开发库先运行真实回滚测试；包括调用真实填充完成全部 flush 后故意抛错，核验三表计数不变、命名锁已释放，确认整批回滚路径。
- 真实 `seed --dry-run` 报告将插入 2 个部门、2 名员工、3 个任务；随后核对三表仍为 0，预览和测试未留存记录。
- 首次 `seed --apply` 实际提交 2、2、3 条演示记录；第二次执行新增数全部为 0，跳过 2、2、3 条，退出码均为 0。
- 真实 `query-examples` 返回两个员工与部门的关联、三条任务、一条 todo，以及三个状态各 1 条；未分配任务保留在结果中，关联字段为 null，创建时间带 UTC 的 Z 标识。
- 演示记录提交后，显式启用真实 MySQL 的完整测试结果为 **`71 passed, 1 warning`**：56 项普通测试与 15 项真实 MySQL 测试。警告仍是已有 TestClient 依赖弃用提示；`pip check` 通过。
- 比较最终全套测试前后三表全部持久化记录的摘要，相同；最终数量仍为 departments=2、employees=2、tasks=3，测试没有改动已有演示数据。
- 未创建业务 API 或登录功能，未执行 Git 暂存、提交或推送；建议验收后提交 `feat: add safe demo seed and ORM query examples`。

### Day 3

2026-11-16：

- 实现五个真实 MySQL 业务接口、Pydantic 请求响应、service 事务、负责人存在性检查、分页、UTC 序列化和脱敏错误处理。
- 本次在沙箱内运行请求测试时停滞，中止后在沙箱外运行通过；未修改依赖或屏蔽警告。
- 开发中普通测试结果为 `87 passed, 18 skipped, 1 warning`；随后补充两项提交失败及资源释放测试，最终显式启用 MySQL 的完整测试为 **`107 passed, 1 warning`**，即 89 项普通测试和 18 项真实 MySQL 测试。
- 比较最终全套测试前后三张表的全部持久化记录摘要，完全一致；最终记录数为 departments=2、employees=2、tasks=3。新增三个真实接口测试验证列表、创建、详情、默认值和失败校验，并在回滚后使用新连接确认无残留测试记录。
- 独立临时 Uvicorn 服务的真实 HTTP 检查：`/health`、`/docs`、`/openapi.json`、三个业务列表及已存在的任务详情均为 200；空白标题 POST 为 422。成功创建路径在真实 MySQL 接口集成测试中返回 201，并经另一请求读取验证。
- `pip check` 与 `git diff --check` 通过。唯一警告为原有 Starlette TestClient 对 httpx 的弃用提示。
- 临时服务已停止；未修改本地 `.env`、表结构、账号权限和前端页面，未执行 Git 暂存、提交或推送。Swagger 手动创建验收由用户按上文进行。

### Day 4

2026-11-17：

- 开发前普通测试基线为 `89 passed, 18 skipped, 1 warning`；新增状态修改、筛选和回滚覆盖后，普通测试为 **`118 passed, 24 skipped, 1 warning`**。
- 用户在 MySQL 管理客户端完成 `UPDATE (status)` 授权，只读检查确认权限范围为开发库的 tasks.status；程序未执行授权或修改本地配置。
- 显式启用真实 MySQL 的最终全套测试为 **`142 passed, 1 warning`**，其中 118 项普通测试、24 项真实 MySQL 测试，比 Day 3 新增 35 个用例。
- 新增真实测试覆盖三种状态、相同状态重复设置、其他字段保持不变、404、422、单条件与组合筛选、筛选后分页和状态更新后的筛选结果变化。
- 在真实 UPDATE 已 flush 后故意抛出异常，确认请求返回脱敏错误，下一次详情请求仍读到原状态，后续正常更新可以成功，验证了回滚及会话恢复。
- 完整测试前后三张表全部持久化记录摘要一致，数量均为 departments=2、employees=2、tasks=4；没有删除或修改已有业务记录。
- 使用独立本机 HTTP 服务及真实 MySQL 回滚事务验证：PATCH 成功为 200，重复设置与详情一致，筛选命中/空结果为 200，不存在任务为 404，非法状态或筛选为 422，Swagger 和 OpenAPI 为 200。
- HTTP 验证后停止临时服务、回滚测试事务，并用新连接检查测试记录为 0，再次确认原有数据摘要一致。`pip check`、`git diff --check` 通过，唯一警告仍为已有 TestClient 对 httpx 的弃用提示。
- 本步骤修改 8 个既有文件，未变更表结构、依赖版本或前端页面；未执行 Git 暂存、提交或推送。手动验收按 Day 4 章节进行。

### Day 5

2026-11-17：

- 新增任务管理、部门查询、员工查询和服务状态导航；创建表单、状态更新、筛选及目录选项均调用真实 FastAPI，后端继续使用 MySQL。
- 统一请求模块及各资源接口完成，Node 内置测试 **`20 passed`**，覆盖参数编码、422 字段映射、业务错误、取消/超时、写入结果不确定性、响应校验及目录跨页读取。
- `npm.cmd --prefix frontend run build` 通过。按页面异步加载后构建未出现大于 500kB 的 JS 分包提示；未增加依赖、未修改 package-lock.json。
- 真实 Chrome 浏览器结合真实 FastAPI + MySQL 验证导航、20 条分页、状态与负责人组合筛选、本地空标题校验、真实 POST 创建、真实 PATCH 更新，以及更新后的筛选结果变化。
- 通过浏览器网络故障注入，验证 422 字段错误与表单内容保留、GET 503 后重试、延迟读取时的加载提示、PATCH 503 后原状态保持和正常重试。故障注入仅用于测试失败分支，正常业务记录仍由真实接口获取。
- 已检查桌面、创建表单及 390px 截图，修正窄屏筛选标签间距；390px 页面无横向溢出，任务表格内部可横向滚动，浏览器没有未捕获运行异常。
- 浏览器测试使用独立标记的部门、员工和任务，服务器请求 Session 使用保存点，最外层事务最终回滚；临时浏览器、Vite 和 FastAPI 进程全部停止，测试前后持久化记录摘要一致，仍为 departments=2、employees=2、tasks=4。
- 浏览器联调结束后，后端完整回归为 **`142 passed, 1 warning`**，数据摘要再次确认一致；警告仍是原有 TestClient 对 httpx 的弃用提示。
- Day 5 新增或修改 17 个文件（含 README），其中 11 个新增文件；保留 Day 4 的 8 个工作区改动。未执行 Git 暂存、提交或推送，提交时需同时包含新增文件。

## 各阶段应理解的开发知识

### 第 1 阶段

1. **虚拟环境**：`.venv` 隔离当前项目依赖，与系统的其他 Python 项目分开。
2. **模块与包**：`app.main` 是模块路径，`__init__.py` 标记 Python 包；导入路径与文件系统路径相关但写法不同。
3. **函数和装饰器**：`def` 定义函数，`@router.get` 把函数注册为处理 GET 请求的接口。
4. **类型提示与数据验证**：返回类型提示帮助阅读代码，Pydantic 模型约束接口数据；`Literal` 表示允许的固定值。
5. **自动测试**：pytest 收集 `test_` 开头的函数，`assert` 判断实际结果是否符合约定。

### 第 2 阶段

1. **列表类型提示**：`list[str]` 表示字符串列表；Pydantic Settings 将 JSON 格式的环境变量解析为来源列表。
2. **中间件**：`CORSMiddleware` 在请求和响应经过路由前后参与处理，按配置设置跨域响应头。
3. **参数化测试与 fixture**：`pytest.mark.parametrize` 用一份测试验证多个来源；fixture 准备并隔离配置，避免本地 `.env` 影响测试。
4. **跨域与认证的区别**：CORS 决定浏览器能否读取跨域响应，不是身份认证。未知来源的普通 GET 仍可能返回 200，但没有允许跨域读取的响应头；本阶段不实现登录与业务权限。

### 第 3 阶段

1. **文件编码**：文件中的字节需要按正确编码解读。Python 源文件默认使用 UTF-8，但读取其他文本的工具可能受系统区域设置影响，需要显式声明编码。
2. **可复现依赖**：固定依赖版本，并在全新虚拟环境中安装，才能发现被已有环境掩盖的问题；`pip check` 检查依赖兼容关系，pytest 检查应用行为。
3. **路径与当前目录**：PowerShell 的相对路径由当前目录决定；配置模块使用 `Path(__file__)` 定位项目根目录，避免启动位置改变配置读取位置。
4. **源代码与本地环境**：Git 跟踪源码和依赖声明，虚拟环境与缓存可以根据声明重建；`.gitignore` 和 Git 提交历史承担不同职责。

### Day 2 步骤 1：三个理解问题

1. 为什么 `DatabaseSettings` 要独立加载，而不是在 `main.py` 导入时就要求填写数据库密码？
2. Engine 和 Session 分别负责什么？为什么成功创建 Engine 还不能证明 MySQL 已连通？
3. 密码包含 `@`、`#` 时，为什么使用 `URL.create()`，而不是直接拼接连接字符串？

下面是这三个问题的解释，先理解用途，再结合代码阅读，不需要一开始就独立回答。

**为什么独立加载数据库配置？** `/health` 检查后端程序能否响应，`scripts.db check` 检查数据库连接。前者不需要数据库密码。因此 `Settings` 管应用配置，`DatabaseSettings` 只在使用数据库时读取；缺少数据库配置时，健康接口仍能运行。

**Engine 和 Session 有什么区别？** Engine 管理数据库连接和连接池；Session 为一次业务操作提供查询、添加和修改对象的接口。可以先记住“Engine 管连接，Session 管操作”。后续通常先打开 Session，再操作数据，显式 `commit()` 提交，最后关闭会话。创建 Engine 本身通常不立即连接数据库，所以还需要真实执行 `SELECT 1` 验证。

**为什么使用 URL.create()？** 连接地址中 `@`、`:` 等符号有固定含义，密码也可能包含这些字符。把用户名、密码、主机等分别交给 `URL.create()`，由 SQLAlchemy 按地址规则处理，可以避免手工拼接产生歧义。`SecretStr` 用于减少密码误显示，并不代表密码被加密保存。

### Day 2 步骤 2：问题与解释

**1. `Mapped[int | None]` 和 `nullable=True` 分别是什么意思？** 前者是 Python 类型提示，表示属性可以是整数或 `None`；后者是数据库列定义，允许 SQL 的 NULL。任务未分配负责人时，`assignee_id` 可以为 `None`；员工的 `department_id` 是 `Mapped[int]` 且 `nullable=False`，必须填写有效部门 ID。`None` 与整数 `0` 不相同，外键也不会把不存在的员工 ID 自动当作“未分配”。

**2. `ForeignKey` 与 `relationship()` 为什么都需要？** `ForeignKey` 在数据库中约束 ID 必须引用有效记录，直接执行 SQL 时也生效；`relationship()` 帮助 Python 代码通过 `employee.department` 访问对象。可以理解为“外键保证数据有效，关联属性方便代码操作”。类映射表、属性映射列、对象对应记录；关联对象本身不是新增的一列。

**3. 为什么改了模型后，重复运行初始化不会自动修改已有表？** 模型描述期望结构，不等于自动迁移命令。初始化先比较结构，相同则跳过，缺失才创建；发现差异直接停止，避免修改已有数据。后续真正需要变更结构时，应单独列出迁移方案并确认，不能靠删除重建解决。

### Day 2 步骤 3：问题与解释

**1. 为什么重复执行不会增加同样的演示数据？** 每条演示记录有固定主键和稳定标记。程序先完整检查三表，存在且标记匹配就跳过，缺失才创建；主键或标记冲突则停止。这种在相同前提下重复操作仍得到相同结果的性质称为幂等。员工姓名和任务标题在业务上可以重复，所以不能只靠“查到一个同名对象”判断身份。这里的标记只识别演示清单，绝不代表登录认证。

**2. `flush()`、`commit()`、`rollback()` 分别是什么？** `session.add()` 把新对象交给会话；`flush()` 将待执行 SQL 发给数据库，但还没有完成持久化提交；`commit()` 提交整个事务；`rollback()` 撤销事务内尚未提交的数据变更。本代码按外键顺序 flush，再由 `with session.begin()` 在正常结束时提交，异常时回滚。填充函数自己不提交，方便调用方统一控制事务。建表 DDL 的隐式提交限制仍与这些数据写入不同。

**3. 查询任务为什么要使用 `outerjoin()`？** 普通内连接要求两边都匹配，会漏掉负责人为空的任务；左外连接保留左边的任务，右边没有匹配员工时返回 null。`where(Task.status == "todo")` 添加筛选条件，`group_by()` 与 `count()` 汇总状态数量。查询函数用 `no_autoflush` 防止查询时顺带写入未保存对象，并把日期和 UTC 时间转换为可以 JSON 序列化的字符串。

<a id="day3-qa"></a>

### Day 3：知识问答

**1. 为什么标题、状态和优先级由 Schema 校验，而负责人是否存在由 service 校验？**

Schema 定义接口接受和返回的数据结构。`TaskCreate` 继承 Pydantic 的 `BaseModel`，通过 `Field` 限制标题长度，通过 `Literal` 限制状态和优先级的可选值，并用 `field_validator` 去除标题首尾空白。这些检查只依赖请求内容，无需查询数据库。例如，标题为纯空格、状态为 `blocked` 时，输入校验失败，接口返回 422，不执行创建任务的 service。

负责人是否存在依赖数据库当前的数据。`assignee_id=1` 可以通过“正整数”的格式检查，但员工表里未必有 ID 为 1 的员工。因此 `create_task()` 会调用 `session.get(Employee, payload.assignee_id)` 查询；查不到时抛出 `AssigneeNotFoundError`，由应用的异常处理器映射为 422。负责人为 null 时允许任务暂不分配，不做这次存在性查询。

各层在本项目中的分工是：路由接收请求并调用 service；Schema 校验输入和组织输出；service 检查业务条件并管理事务；Model 描述数据库表；DB 模块提供连接和 Session。`TaskCreate` 表示创建请求，`Task` 是数据库模型，`TaskRead` 是对外响应。例如，`Task(**payload.model_dump())` 把已校验的请求字段用于构造待保存的 ORM 对象；`TaskRead.model_validate(task)` 根据保存后的对象生成响应数据。

对应代码：[请求与响应 Schema](backend/app/schemas/task.py)、[任务 service](backend/app/services/tasks.py)、[任务路由](backend/app/api/tasks.py)、[异常到 HTTP 状态码的映射](backend/app/main.py)。

**2. 已经检查了负责人存在，为什么还需要数据库外键？**

业务查询反映的是查询时看到的数据。假设请求 A 检查员工存在后，请求 B 删除该员工并提交，请求 A 随后尝试插入引用该员工的任务，就可能产生并发冲突。同一个事务里的普通查询也不代表该员工一直被锁住。

外键让 MySQL 在实际写入时检查引用关系。当负责人在插入前已经被删除，数据库会拒绝无效引用。当前 service 捕获 `IntegrityError` 并抛出 `TaskConflictError`，接口返回脱敏的 409，提示重新核对负责人。`with session.begin()` 在异常退出时回滚事务；只有事务正常提交后，接口才返回 201。提前查询可以给出明确的“负责人不存在”提示，外键则保证并发操作或其他客户端写入时的数据有效性。

还要区分删除的发生顺序：如果任务已经成功创建，之后员工才被删除，当前外键的 `ondelete="SET NULL"` 会保留任务并清空负责人。这与创建时引用不存在的员工是两种情况。

对应代码：[负责人外键与删除规则](backend/app/models/task.py)、[创建事务与冲突处理](backend/app/services/tasks.py)。

**3. service 执行 commit 后，真实 MySQL 接口测试为什么仍能回滚？**

正常运行时，`get_session()` 为每个请求提供独立 Session。创建任务的 service 使用 `with session.begin()`，正常离开这个代码块时自动提交，异常时自动回滚。提交成功的任务会真实保存；请求结束后关闭 Session，不会撤销已经提交的数据。因此通过 Swagger 成功创建的任务会保留在数据库中。

真实接口测试额外创建了一层由测试管理的外部事务，步骤如下：

1. 测试 fixture 获取真实 MySQL 连接，调用 `connection.begin()` 开启外层事务。
2. 使用 `app.dependency_overrides[get_session]` 替换请求的 Session 依赖，让每个请求使用同一条测试连接。
3. 请求 Session 设置 `join_transaction_mode="create_savepoint"`，在外层事务中使用保存点。此时 service 的提交会释放自己的保存点，改动仍属于尚未提交的外层事务；后续使用这条连接的请求可以读到新任务。
4. 测试结束时，fixture 调用外层事务的 `rollback()`，撤销本次测试的部门、员工和任务记录。
5. 使用新连接查询，确认带本次测试唯一标记的记录数为 0，验证测试没有留下业务记录。

这里验证的仍是真实 MySQL、真实 SQL 和真实 service 提交流程。能够最终回滚，是因为测试控制了外层事务；普通请求没有这层测试事务。回滚也不会恢复已消耗的自增 ID，因此测试后出现 ID 间隔是正常现象。

对应代码：[请求 Session 的管理](backend/app/db/dependencies.py)、[创建事务](backend/app/services/tasks.py)、[真实 MySQL 接口测试及回滚 fixture](backend/tests/test_business_api_mysql.py)。

建议阅读顺序：先看 `TaskCreate` 的字段定义，再从 `post_task()` 跟到 `create_task()`，最后阅读测试中的 `api_mysql` fixture，分别理解“请求如何校验”“任务如何保存”“测试如何回滚”。

<a id="day4-qa"></a>

### Day 4：知识问答

**1. 为什么用 PATCH 修改状态？非法状态和找不到任务分别由哪一层处理？**

PATCH 用于修改资源的部分字段。本接口的请求体只接受 status，因此客户端提交 `{"status":"done"}` 就能修改状态，无需再次提交标题、负责人等其他字段。`TaskStatusUpdate` 的 `extra="forbid"` 会拒绝夹带标题等额外字段，service 也只给 `task.status` 赋值。三个合法状态复用同一个 `TaskStatus` 类型，避免创建、筛选、修改分别定义不同的可选值。

非法状态是请求内容不符合接口契约：FastAPI 使用 Pydantic 校验，返回 422 和字段错误列表，此时更新 service 尚未执行。合法请求进入 `patch_task_status()`，路由再调用 `update_task_status()`；如果数据库中没有这个任务，service 抛出 `TaskNotFoundError`，事务回滚后由 `main.py` 的异常处理器转成 404 和 `{"detail":"任务不存在"}`。service 无需依赖 FastAPI 的 HTTPException，业务错误与 HTTP 状态码的映射集中在应用层。

因此，合法正整数 ID 但任务不存在时是 404，路径 ID 为 abc、0 或请求体状态为 blocked 时是 422。业务查找失败与输入校验失败分别保留已有的错误格式，Swagger 声明对应响应。

对应代码：[状态与筛选 Schema](backend/app/schemas/task.py)、[任务路由](backend/app/api/tasks.py)、[状态修改 service](backend/app/services/tasks.py)、[异常处理器](backend/app/main.py)。

**2. 为什么已经给 task.status 赋值，还要 flush 和提交？事务如何避免失败后留下部分修改？**

给 ORM 对象赋值首先改变的是 Python 会话中的对象。`flush()` 把待执行的 UPDATE 发送给 MySQL，但数据仍在当前事务内；`refresh()` 重新读取数据库中的字段；`with session.begin()` 正常退出才提交事务。代码把 return 放在事务块之后，因此提交阶段失败也不会向客户端报告 200。

查找时的 `with_for_update=True` 会锁住目标行，让对同一任务的并发状态更新按行串行执行。锁会在事务结束时释放；本次功能允许三个合法状态直接切换，按顺序到达的后续请求仍可以再次修改状态。

事务中的任一步骤发生异常都会回滚，已经 flush 的 UPDATE 也会撤销。真实测试先确认当前事务已读到新状态，再故意让 refresh 阶段抛出异常；下一次请求必须读到旧状态，证明更新没有部分保留。测试的最外层事务随后继续回滚它自己创建的全部记录，不碰原有任务。这里操作的是 InnoDB 业务数据，Day 2 中建表 DDL 的隐式提交限制仍应单独理解。

应用账号目前仅新增 tasks.status 列的 UPDATE 权限，与“只修改状态”的实现对应。其他任务字段保持原值，重复设置同一状态返回相同内容。

对应代码：[状态更新事务](backend/app/services/tasks.py)、[真实 UPDATE 后抛错及回滚测试](backend/tests/test_business_api_mysql.py)、[提交失败响应测试](backend/tests/test_business_api.py)。

**3. status 和 assignee_id 同时筛选为什么用 AND？为什么必须先筛选再分页？**

`GET /tasks?status=todo&assignee_id=1` 表示“负责人为 1 的待办任务”，两个条件都要满足。若改成 OR，其他人的待办任务、或负责人为 1 但已经完成的任务也会混进来。service 只在参数出现时增加对应的 where 条件；省略参数就不限制该字段，合法条件没有匹配数据时返回空数组。

查询的含义相当于下面的 SQL；status 和 assignee_id 使用绑定参数，不直接拼接用户输入：

```sql
SELECT * FROM tasks
WHERE status = :status AND assignee_id = :assignee_id
ORDER BY id
LIMIT :limit OFFSET :offset;
```

先筛选，再按 ID 排序并分页，才能得到符合条件的数据页。假设原始前 100 条都不属于员工 1，但第 101 条符合条件，若先取原始前 100 条再用 Python 筛选，就会错误地返回空列表。`TaskListQuery` 继承已有分页字段，再增加两个可选筛选字段；URL 中的负责人 ID 会解析成整数，并检查范围。

对应代码：[TaskListQuery](backend/app/schemas/task.py)、[列表查询条件](backend/app/services/tasks.py)、[组合筛选与分页的真实测试](backend/tests/test_business_api_mysql.py)。

建议阅读顺序：先看 `TaskStatusUpdate` 与 `TaskListQuery`，再分别跟踪 PATCH 路由到更新事务、GET 路由到筛选查询，最后阅读真实回滚测试，核对接口行为与数据库行为的对应关系。

<a id="day5-qa"></a>

### Day 5：知识问答

**1. ref、reactive 和 v-model 在这些页面里分别做什么？填写表单后，任务就保存了吗？**

`ref` 用于保存可变化的页面状态，例如任务数组、加载标记、当前筛选和弹窗是否打开。JavaScript 中通过 `.value` 读写 ref，模板会自动取出其中的值。`reactive` 让整个对象的字段可被 Vue 跟踪，创建表单使用 `reactive` 保存 title、status、assignee_id 等字段，直接修改 `form.title` 就会触发相关界面的更新。

`v-model` 把输入控件与状态连接起来：用户输入会修改变量，变量变化也会显示在控件中。TaskForm 的 `v-model` 则通过 modelValue 属性和 update:modelValue 事件与父页面同步弹窗开关。填写过程只改变浏览器内存，任务要经过 `createTask()` 发送 POST、后端校验和 MySQL 提交后才保存。成功响应带有真实 ID，页面据此提示创建成功；刷新浏览器仍能读到这条记录，才说明持久化链路可用。

对应代码：[创建表单](frontend/src/components/TaskForm.vue)、[任务页面状态](frontend/src/views/TasksView.vue)、[导航容器](frontend/src/App.vue)。

**2. 为什么把 fetch 封装到统一 API 模块？VITE_API_BASE_URL 为什么只能保存公开地址？**

每个业务页面都需要处理后端地址、查询参数、JSON、HTTP 状态码、取消和超时。如果分别写在页面里，错误提示和处理规则容易不一致。`client.js` 集中完成这些公共工作，`tasks.js` 等资源模块再负责具体路径与响应检查；页面主要处理加载状态、用户操作和数据展示。读取目录选项也通过真实分页 API 完成，不在界面里填充假员工或假部门。

例如后端 422 的 detail 为数组时，客户端根据 `loc` 找到 title 等字段，生成 fieldErrors；TaskForm 把错误显示到对应 ElFormItem。detail 为“负责人不存在”等字符串时，则展示业务提示。中文状态标签和英文枚举值分别管理，界面显示“进行中”，请求实际发送 in_progress。

`VITE_API_BASE_URL` 在开发时被 Vite 读取，构建时进入前端资源。浏览器能读取这些资源，所以这里只配置后端公开地址。数据库账号密码仍由 FastAPI 从项目根目录 `.env` 读取；前端通过 HTTP 调用后端，后端再访问 MySQL。更改前端环境变量后需要重启 Vite 或重新构建。

对应代码：[统一 API 客户端](frontend/src/api/client.js)、[任务 API](frontend/src/api/tasks.js)、[目录分页](frontend/src/api/employees.js)、[前端公开配置示例](frontend/.env.example)。

**3. 为什么状态更新要等待服务端成功？快速筛选为何要取消旧请求，创建失败为何不能自动重试？**

用户选择新状态后，网络请求和数据库提交都可能失败。页面先禁用该任务行的操作，等待 PATCH 成功，再重新读取当前筛选结果。失败时保留旧状态并提示错误，可以避免界面显示“已完成”但数据库仍是“待办”。如果新状态不再满足当前筛选，刷新后任务从当前列表消失是正确行为。

读取请求的返回顺序可能不同于发送顺序。例如先查询待办，再立刻查询已完成；第一次请求若较慢，可能在第二次之后才返回。页面使用 AbortController 取消旧请求，并核对请求序号，只有当前查询的响应能写入状态。切换页面时也取消读取，避免离开的页面继续更新界面。

创建任务的 POST 没有自动去重机制。超时或连接中断只表示浏览器没确认结果，后端可能已经保存；自动重发会产生重复任务。因此请求模块不自动重试写入，提交按钮在请求期间禁用，结果不确定时提示先刷新核实。后端的数据库事务负责一次请求内部的提交与回滚，前端的加载和请求管理则负责让用户看到与实际结果一致的反馈。

对应代码：[状态更新与请求序号](frontend/src/views/TasksView.vue)、[超时和写入结果不确定性](frontend/src/api/client.js)、[防重复提交与错误保留](frontend/src/components/TaskForm.vue)、[请求模块测试](frontend/tests/api-client.test.js)。

参考：[FastAPI 跨域说明](https://fastapi.tiangolo.com/tutorial/cors/)、[Vite 入门](https://vite.dev/guide/)、[Element Plus 使用指南](https://element-plus.org/en-US/guide/quickstart.html)、[SQLAlchemy 结构反射](https://docs.sqlalchemy.org/en/21/core/reflection.html)、[SQLAlchemy 会话与事务](https://docs.sqlalchemy.org/en/21/orm/session_basics.html)、[ORM SELECT 查询](https://docs.sqlalchemy.org/en/21/orm/queryguide/select.html)、[MySQL 命名锁](https://dev.mysql.com/doc/refman/8.0/en/locking-functions.html)、[MySQL DDL 隐式提交](https://dev.mysql.com/doc/refman/8.0/en/implicit-commit.html)。

每阶段完成后先验收，再推进下一阶段。
