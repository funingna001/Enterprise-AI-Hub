# 开发记录与学习问答

### 按天开发进度

- [Day 1](#day-1) 第 1 阶段已完成：FastAPI 健康接口、环境配置、自动测试和后端启动说明。
- Day 1 第 2 阶段已完成：Vue 3 + Vite + Element Plus 首页、跨域配置及前后端真实联通。
- Day 1 第 3 阶段已完成：干净环境复现、完善 Windows 文档、本地 Git 初始化及忽略规则检查。
- [Day 2](#day-2) 步骤 1 已完成：独立 MySQL 配置、SQLAlchemy Engine/Session 和真实 MySQL 只读连接检查。
- Day 2 步骤 2 已完成：三张业务表、约束与关系、结构预检查及显式安全初始化。
- Day 2 步骤 3 已实现，等待验收：演示数据清单、安全重复填充、只读 ORM 查询与事务回滚测试。
- [Day 3](#day-3) 已实现，等待亲自验收：部门、员工、任务列表、任务详情和创建任务 API，按 API → Schema / Service → Model / DB 分层。
- [Day 4](#day-4) 已实现，等待亲自验收：任务状态修改、按状态和负责人筛选、事务回滚与真实 MySQL 测试。
- [Day 5](#day-5) 已实现，等待亲自验收：业务导航、真实任务列表、创建表单、状态更新、部门/员工查询及统一 API 请求模块。
- [Day 6](#day-6) 已完成并验收：任务统计看板、后端真实聚合、统一筛选与同步刷新、统计失败重试及创建到更新再到刷新的闭环。

### 后续阶段进度

- [后续阶段一](#stage-1) 已实现，等待亲自验收：部门、员工完整 CRUD、详情与表单、删除规则、任务负责人联动及真实 MySQL 回滚验证。
- 后续阶段一补充已实现：任务负责人重新分配、主动清空，以及未分配任务筛选与统计。
- [后续阶段二](#stage-2) 已实现并完成自动验收，等待亲自验收：Alembic 三表基线、独立 TEST_DB_* 配置、空库迁移、升级回退和开发库保护。
- [后续阶段三](#stage-3) 已实现，独立测试库亲自验收通过：登录和会话撤销、三类角色权限、组织数据隔离、账号管理和操作审计。开发库应用步骤见 [Windows PowerShell 运行说明](#stage-3-run)。

<a id="day-development"></a>

## Day 1–6 开发记录

Day 1 包含三个子阶段，Day 2 包含三个数据库开发步骤。每项的验证记录和开发知识随对应章节保留。

<a id="day-1"></a>

### Day 1：项目初始化与前后端联通

当前安装与启动命令见 [Windows 11 后端启动步骤](README.md#windows-setup)。

#### Day 1 第 1 阶段：后端基础与健康接口

##### 验证记录

2026-11-14，在 Windows 11、Python 3.12.0 的项目虚拟环境中完成：

- `pip check`：通过，未发现依赖冲突。
- pytest：`3 passed, 1 warning`。请求测试在 Codex 执行沙箱内停滞，中止后在沙箱外执行通过。
- 按 [Windows 11 后端启动说明](README.md#windows-setup) 中带 `--reload` 的命令启动服务，真实 HTTP 请求确认 `/health`、`/docs`、`/openapi.json` 均返回 200；健康响应内容符合约定。
- 验证后已停止本次启动的服务；手动验收时需要重新启动。

已知依赖提示：当前 Starlette 的 TestClient 仍兼容 `httpx`，但提示应迁移到 `httpx2`。尝试从官方 PyPI 安装 `httpx2` 时连续遇到 TLS 连接中断，因此本阶段保留已验证的 `httpx==0.28.1`，没有屏蔽弃用提示。该提示不影响上述测试通过，后续网络恢复后再迁移并重新验证。

##### 开发知识

1. **虚拟环境**：`.venv` 隔离当前项目依赖，与系统的其他 Python 项目分开。
2. **模块与包**：`app.main` 是模块路径，`__init__.py` 标记 Python 包；导入路径与文件系统路径相关但写法不同。
3. **函数和装饰器**：`def` 定义函数，`@router.get` 把函数注册为处理 GET 请求的接口。
4. **类型提示与数据验证**：返回类型提示帮助阅读代码，Pydantic 模型约束接口数据；`Literal` 表示允许的固定值。
5. **自动测试**：pytest 收集 `test_` 开头的函数，`assert` 判断实际结果是否符合约定。

#### Day 1 第 2 阶段：前端首页与跨域联通

##### 验证记录

2026-11-14，完成以下检查：

- 完整后端测试：`11 passed, 1 warning`；包含新增的 8 项跨域测试，依赖弃用提示同 Day 1 第 1 阶段。
- `pip check`：通过。
- 前端安装成功，npm 安装检查报告 `0 vulnerabilities`；`npm run build` 通过。
- Vite 构建在执行沙箱内首次因文件路径访问限制报 EPERM，沙箱外构建成功，无需修改代码。
- 真实 HTTP：前端首页和健康接口均返回 200；后端对允许来源返回准确的 `Access-Control-Allow-Origin`。
- 使用本机 Chrome 独立临时配置进行真实浏览器检查：跨域读取成功、阻断请求后的错误提示、重试恢复、等待状态和 5 秒超时反馈均通过。
- 390px 窄屏无横向溢出；上述交互没有未捕获的页面运行异常。
- 验证后已停止本次启动的前后端服务及临时浏览器；手动验收时按[当前启动说明](#stage-3-run)重新启动两个服务。

##### 开发知识

1. **列表类型提示**：`list[str]` 表示字符串列表；Pydantic Settings 将 JSON 格式的环境变量解析为来源列表。
2. **中间件**：`CORSMiddleware` 在请求和响应经过路由前后参与处理，按配置设置跨域响应头。
3. **参数化测试与 fixture**：`pytest.mark.parametrize` 用一份测试验证多个来源；fixture 准备并隔离配置，避免本地 `.env` 影响测试。
4. **跨域与认证的区别**：CORS 决定浏览器能否读取跨域响应，不是身份认证。未知来源的普通 GET 仍可能返回 200，但没有允许跨域读取的响应头；本阶段不实现登录与业务权限。

#### Day 1 第 3 阶段：干净环境复现与 Git 初始化

##### 验证记录

2026-11-14，在独立临时副本中复现；没有复用原项目的 `.venv` 或 `node_modules`，两个本地 `.env` 均由示例文件复制：

- 用本机 Python 3.12.0 创建全新虚拟环境，按 `requirements-dev.txt` 安装固定版本依赖。
- 首次安装发现 pip 23.2.1 按 GBK 解码中文注释而失败；给两个依赖文件添加 UTF-8 编码声明后，原命令安装成功，未更改任何依赖版本。
- 干净环境中 `pip check` 通过，后端测试为 `11 passed, 1 warning`；弃用提示仍为Day 1 第 1 阶段记录的 TestClient 依赖提示。
- 在新的前端目录执行 `npm ci` 成功，安装检查报告 `0 vulnerabilities`，随后构建通过。
- 按 README 命令从临时副本启动两个服务；首页、健康接口、API 文档及 OpenAPI 均正常，允许来源的跨域响应头正确。
- 真实 Chrome 检查通过：健康请求、失败提示、重试恢复、加载与 5 秒超时，以及 390px 窄屏布局，无未捕获的页面异常。
- 原项目初始化 `main` 分支；9 个应忽略路径、7 个应可跟踪路径的 Git 检查均通过；27 个候选源文件中未发现常见 API 密钥或私钥格式。
- 已停止本次启动的服务和临时浏览器，原项目依赖环境及本地配置未覆盖。

##### 开发知识

1. **文件编码**：文件中的字节需要按正确编码解读。Python 源文件默认使用 UTF-8，但读取其他文本的工具可能受系统区域设置影响，需要显式声明编码。
2. **可复现依赖**：固定依赖版本，并在全新虚拟环境中安装，才能发现被已有环境掩盖的问题；`pip check` 检查依赖兼容关系，pytest 检查应用行为。
3. **路径与当前目录**：PowerShell 的相对路径由当前目录决定；配置模块使用 `Path(__file__)` 定位项目根目录，避免启动位置改变配置读取位置。
4. **源代码与本地环境**：Git 跟踪源码和依赖声明，虚拟环境与缓存可以根据声明重建；`.gitignore` 和 Git 提交历史承担不同职责。

<a id="day-2"></a>

### Day 2：MySQL、业务表与演示数据

#### Day 2 步骤 1：MySQL 连接检查

##### 1. 安装新增依赖

更新代码后，在项目根目录执行已有的依赖安装命令即可：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
& '.\backend\.venv\Scripts\python.exe' -m pip install --index-url https://pypi.org/simple -r '.\backend\requirements-dev.txt'
& '.\backend\.venv\Scripts\python.exe' -m pip check
```

本步骤固定 SQLAlchemy 2.1.8、PyMySQL 1.2.4，并包含 `PyMySQL[rsa]` 所需的认证依赖，以支持 MySQL 8 常见认证方式。原有运行、测试依赖版本保持不变。

##### 2. 在本地填写数据库配置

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

##### 3. 执行只读检查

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

##### 4. Engine 与 Session 的职责

`create_database_engine()` 创建连接管理器，真正获取连接时才访问 MySQL。`pool_pre_ping` 在复用连接时检查连接是否仍可用，`utf8mb4` 用于连接字符集。

`create_session_factory()` 创建会话工厂。后续业务使用 `with factory() as session` 管理会话，显式提交或回滚；工厂不会自动提交业务数据。创建 Engine 或 Session 本身都不能作为数据库已连通的证据。

##### 验证记录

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

Day 2 步骤 1 开始时工作区干净。该步骤没有执行暂存、提交或推送。验收通过后建议单独提交：`feat: add mysql connection configuration and check command`。

##### 开发知识

1. 为什么 `DatabaseSettings` 要独立加载，而不是在 `main.py` 导入时就要求填写数据库密码？
2. Engine 和 Session 分别负责什么？为什么成功创建 Engine 还不能证明 MySQL 已连通？
3. 密码包含 `@`、`#` 时，为什么使用 `URL.create()`，而不是直接拼接连接字符串？

下面是这三个问题的解释，先理解用途，再结合代码阅读，不需要一开始就独立回答。

**为什么独立加载数据库配置？** `/health` 检查后端程序能否响应，`scripts.db check` 检查数据库连接。前者不需要数据库密码。因此 `Settings` 管应用配置，`DatabaseSettings` 只在使用数据库时读取；缺少数据库配置时，健康接口仍能运行。

**Engine 和 Session 有什么区别？** Engine 管理数据库连接和连接池；Session 为一次业务操作提供查询、添加和修改对象的接口。可以先记住“Engine 管连接，Session 管操作”。后续通常先打开 Session，再操作数据，显式 `commit()` 提交，最后关闭会话。创建 Engine 本身通常不立即连接数据库，所以还需要真实执行 `SELECT 1` 验证。

**为什么使用 URL.create()？** 连接地址中 `@`、`:` 等符号有固定含义，密码也可能包含这些字符。把用户名、密码、主机等分别交给 `URL.create()`，由 SQLAlchemy 按地址规则处理，可以避免手工拼接产生歧义。`SecretStr` 用于减少密码误显示，并不代表密码被加密保存。

#### Day 2 步骤 2：三表与安全初始化

##### ORM 与 SQL 表的对应关系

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

##### 初始化前权限与命令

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

##### 如何运行测试与手动验收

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

##### 验证记录

2026-11-15：

- 用户确认执行步骤 2，补充了 CREATE、REFERENCES、INSERT，随后补充 INDEX 权限；助手没有修改账号密码或自动执行授权 SQL。
- 新增三张 ORM 表及结构预检查，`--dry-run` 首次识别三张缺失表；真实建表因缺少 INDEX 权限中断，表主体已落库。这验证了 MySQL DDL 不能整体回滚的限制。
- 比较结构时发现 MySQL 会显式反射继承的排序规则，以及非默认排序列上的相同字符集；修正等价格式比较，仍严格拒绝实际不同的类型、排序规则和约束，并添加回归测试。
- 补充 INDEX 授权后，仅补齐本次新建 tasks 表缺失的 `ix_tasks_status_due_date`；已有外键索引满足单列索引要求，未创建重复索引。没有删表或修改字段。
- 只读检查兼容后，连续两次执行 `init --apply` 均返回“无需创建：三张表已存在且结构兼容”。
- 默认测试为 `37 passed, 10 skipped, 1 warning`；显式启用真实 MySQL 后最终为 **`47 passed, 1 warning`**，10 项真实测试全部通过。`pip check` 通过，弃用提示仍为已有 TestClient 依赖提示。
- 真实测试覆盖关联对象、负责人可空、默认值、UTC 时间、非法状态/优先级、空标题、员工部门必填及外键有效性、事务回滚。CHECK 失败在当前驱动中归类为 OperationalError（3819），外键失败可能是 1216/1452；测试按具体约束错误码判断，没有放宽数据库约束。
- 最后只读确认 `departments`、`employees`、`tasks` 的记录数都为 **0**，没有提交测试记录或写入演示数据。未创建业务 API，未执行 Git 暂存、提交或推送。

##### 开发知识

**1. `Mapped[int | None]` 和 `nullable=True` 分别是什么意思？** 前者是 Python 类型提示，表示属性可以是整数或 `None`；后者是数据库列定义，允许 SQL 的 NULL。任务未分配负责人时，`assignee_id` 可以为 `None`；员工的 `department_id` 是 `Mapped[int]` 且 `nullable=False`，必须填写有效部门 ID。`None` 与整数 `0` 不相同，外键也不会把不存在的员工 ID 自动当作“未分配”。

**2. `ForeignKey` 与 `relationship()` 为什么都需要？** `ForeignKey` 在数据库中约束 ID 必须引用有效记录，直接执行 SQL 时也生效；`relationship()` 帮助 Python 代码通过 `employee.department` 访问对象。可以理解为“外键保证数据有效，关联属性方便代码操作”。类映射表、属性映射列、对象对应记录；关联对象本身不是新增的一列。

**3. 为什么改了模型后，重复运行初始化不会自动修改已有表？** 模型描述期望结构，不等于自动迁移命令。初始化先比较结构，相同则跳过，缺失才创建；发现差异直接停止，避免修改已有数据。后续真正需要变更结构时，应单独列出迁移方案并确认，不能靠删除重建解决。

#### Day 2 步骤 3：演示数据与只读查询

##### 清单、标记与重复执行规则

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

##### Windows PowerShell 命令

先审阅预览，再执行填充和查询：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub\backend'
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.db seed --dry-run
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.db seed --apply
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.db query-examples
```

首次空库预览中 `to_insert` 为 departments=2、employees=2、tasks=3。现在本机已经填充，再执行时应是 `inserted` 全为 0，`skipped` 为 2、2、3。没有 `--dry-run` 或 `--apply` 的 `seed` 命令会在加载配置前报参数错误。

填充只需要 SELECT、INSERT，步骤 2 的账号已经具备，不需要 UPDATE 或 DELETE；本步骤没有自动修改账号权限或本地配置。

##### 查询示例在做什么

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

##### 亲自验收

1. 刷新数据库客户端，三表记录数应为 2、2、3，员工和任务均可见 `[DEMO]` 标记。
2. 重复运行 `seed --apply`，确认没有新增，原创建时间和业务字段保持不变。
3. 运行 `query-examples`，确认任务 3 的负责人为 null、三个状态各 1 条；结果中的演示员工只是业务记录，不是登录身份。

```sql
SELECT id, name FROM departments ORDER BY id;
SELECT id, name, department_id FROM employees ORDER BY id;
SELECT id, title, assignee_id, status, priority, due_date, created_at
FROM tasks ORDER BY id;
```

##### 验证记录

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

##### 开发知识

**1. 为什么重复执行不会增加同样的演示数据？** 每条演示记录有固定主键和稳定标记。程序先完整检查三表，存在且标记匹配就跳过，缺失才创建；主键或标记冲突则停止。这种在相同前提下重复操作仍得到相同结果的性质称为幂等。员工姓名和任务标题在业务上可以重复，所以不能只靠“查到一个同名对象”判断身份。这里的标记只识别演示清单，绝不代表登录认证。

**2. `flush()`、`commit()`、`rollback()` 分别是什么？** `session.add()` 把新对象交给会话；`flush()` 将待执行 SQL 发给数据库，但还没有完成持久化提交；`commit()` 提交整个事务；`rollback()` 撤销事务内尚未提交的数据变更。本代码按外键顺序 flush，再由 `with session.begin()` 在正常结束时提交，异常时回滚。填充函数自己不提交，方便调用方统一控制事务。建表 DDL 的隐式提交限制仍与这些数据写入不同。

**3. 查询任务为什么要使用 `outerjoin()`？** 普通内连接要求两边都匹配，会漏掉负责人为空的任务；左外连接保留左边的任务，右边没有匹配员工时返回 null。`where(Task.status == "todo")` 添加筛选条件，`group_by()` 与 `count()` 汇总状态数量。查询函数用 `no_autoflush` 防止查询时顺带写入未保存对象，并把日期和 UTC 时间转换为可以 JSON 序列化的字符串。

<a id="day-3"></a>

### Day 3：业务 API MVP

#### 分层与文件

- `app/api/departments.py`、`employees.py`、`tasks.py` 接收 HTTP 参数并调用 service。
- `app/schemas/department.py`、`employee.py`、`task.py` 定义响应，`TaskCreate` 校验创建请求；`error.py` 定义分页参数和错误响应。
- `app/services/departments.py`、`employees.py`、`tasks.py` 执行查询、负责人存在性检查和任务创建事务；`exceptions.py` 定义业务异常。
- `app/db/dependencies.py` 为每个请求提供独立 Session，每个应用复用一个延迟创建的连接池，关闭应用时释放连接池。
- `app/main.py` 注册路由、业务异常与脱敏数据库异常处理，并允许指定来源的 POST JSON 预检。
- 复用 Day 2 的三张 ORM 模型，不修改表结构。应用启动不建表、不填充演示数据，`/health` 和 Swagger 不要求数据库配置。

#### API 契约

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
- `description`、`due_date` 可省略或为 null。描述的 UTF-8 编码不能超过 MySQL TEXT 的 65535 字节容量。创建待办或进行中任务时，截止日期可选北京时间的今天或未来日期。创建已完成任务时也可选过去日期，用于补录。
- 请求拒绝额外字段；`id`、`created_at` 由数据库生成。
- service 在同一事务内检查负责人并插入，完成提交后才返回 201；失败回滚。重复发送 POST 会创建多条任务，请勿连续点击 Execute。

#### Windows PowerShell 运行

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

#### Swagger 亲自验收

1. 启动后端，打开 [Swagger](http://127.0.0.1:8000/docs)。先运行 `GET /departments`、`GET /employees` 和 `GET /tasks` 的 Try it out → Execute，确认 200，并记录实际存在的员工 ID。
2. 在 `POST /tasks` 输入下面请求；把 `assignee_id` 替换为上一步的员工 ID，或填 null。点击一次 Execute，预期 201，响应有新 ID、UTC 创建时间和 Location 响应头。**这一步会真实保存一条手动验收任务。**

```json
{
  "title": "手动验收：整理业务需求",
  "description": "通过 Swagger 验证创建接口",
  "assignee_id": 1,
  "status": "todo",
  "priority": "medium",
  "due_date": null
}
```

3. 使用新 ID 调用 `GET /tasks/{id}`，确认 200 且字段一致。刷新任务列表或数据库客户端，确认已持久化；任务较多时使用 offset 翻页。
4. 分别把标题改成纯空格、status 改成 blocked、priority 改成 urgent，预期 422。填写查询确认不存在的正整数负责人 ID，预期 422；详情查询不存在的任务 ID，预期 404。
5. 省略负责人或填 null 创建任务，确认允许未分配；省略 status、priority，确认默认 todo、medium。

本阶段未提供删除接口，手动验收记录会保留。Day 3 阶段的前端为健康状态页；Day 5 已增加任务管理页面，业务接口也可通过 Swagger 或 PowerShell 使用。

#### 三个理解问题

1. 为什么标题、枚举校验放在 Schema，而负责人存在性检查放在 service？这两类校验分别依赖什么信息？
2. 为什么先检查负责人仍然需要数据库外键？如果另一个事务在检查后删除了员工，会发生什么？
3. service 执行 commit 后，真实接口测试为什么仍能回滚？请求 Session、保存点和外层事务分别由谁管理？

对应答案、代码位置和阅读顺序见下方的 [Day 3 知识问答](#day3-qa)。

#### 验证记录

2026-11-16：

- 实现五个真实 MySQL 业务接口、Pydantic 请求响应、service 事务、负责人存在性检查、分页、UTC 序列化和脱敏错误处理。
- 本次在沙箱内运行请求测试时停滞，中止后在沙箱外运行通过；未修改依赖或屏蔽警告。
- 开发中普通测试结果为 `87 passed, 18 skipped, 1 warning`；随后补充两项提交失败及资源释放测试，最终显式启用 MySQL 的完整测试为 **`107 passed, 1 warning`**，即 89 项普通测试和 18 项真实 MySQL 测试。
- 比较最终全套测试前后三张表的全部持久化记录摘要，完全一致；最终记录数为 departments=2、employees=2、tasks=3。新增三个真实接口测试验证列表、创建、详情、默认值和失败校验，并在回滚后使用新连接确认无残留测试记录。
- 独立临时 Uvicorn 服务的真实 HTTP 检查：`/health`、`/docs`、`/openapi.json`、三个业务列表及已存在的任务详情均为 200；空白标题 POST 为 422。成功创建路径在真实 MySQL 接口集成测试中返回 201，并经另一请求读取验证。
- `pip check` 与 `git diff --check` 通过。唯一警告为原有 Starlette TestClient 对 httpx 的弃用提示。
- 临时服务已停止；未修改本地 `.env`、表结构、账号权限和前端页面，未执行 Git 暂存、提交或推送。Swagger 手动创建验收由用户按上文进行。

<a id="day3-qa"></a>

#### 知识问答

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

<a id="day-4"></a>

### Day 4：任务状态与条件筛选

#### 新增和扩展的 API 契约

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

#### 实现文件和事务范围

- `app/schemas/task.py`：新增 `TaskStatusUpdate` 和继承分页字段的 `TaskListQuery`，复用同一个 `TaskStatus` 枚举。
- `app/api/tasks.py`：接收参数并调用 service，声明 PATCH 的响应与错误契约。
- `app/services/tasks.py`：构造绑定参数的筛选查询；在 `with session.begin()` 内锁定任务行、修改 status、flush、refresh 并生成响应，完成提交后才返回结果。
- `app/main.py`：允许指定来源发起 PATCH JSON 请求，复用已有异常处理器。
- `tests/test_business_api.py`、`test_business_api_mysql.py`、`test_cors.py`：验证接口、非法输入、筛选、状态更新、回滚、资源恢复和预检。

`session.get(Task, id, with_for_update=True)` 对目标行加锁，使并发状态修改按行串行执行。请求只允许 status，service 也只给该字段赋值；发生查找失败、flush/refresh 或提交异常时，事务回滚。响应中的 200 只在提交成功后返回。本步骤不修改表结构和依赖版本。

#### 数据库权限

现有账号需要 SELECT 和任务状态列的 UPDATE 权限；集成测试还会使用已具备的 INSERT。用户已在管理客户端补充以下最小授权，程序不会自行执行授权：

```sql
GRANT UPDATE (status) ON enterprise_ai_hub_dev.tasks
TO 'enterprise_ai_hub_app'@'127.0.0.1';
```

新环境使用实际专用库和账号名，由管理账号准备权限；不要向应用配置管理账号密码。

#### Windows PowerShell 运行与测试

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

#### Swagger 和 PowerShell 亲自验收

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

#### 错误如何经过各层

1. FastAPI/Pydantic 校验请求体、路径和查询参数；不合法时返回 422，不执行更新 service。字段错误保留当前框架的 detail 列表格式。
2. 合法参数进入路由，路由调用 service。service 在事务中找不到任务时抛出 `TaskNotFoundError`，事务退出并回滚，`main.py` 的异常处理器转换为 404 和固定业务说明。
3. service 执行数据库写入时，完整性异常转换为 `TaskConflictError`，返回 409；其余数据库异常在事务回滚后交给现有 SQLAlchemy 异常处理器，返回脱敏 503 或 500。客户端不接收 SQL、凭据或驱动异常原文。

三个问题及完整解释见下方 [Day 4 知识问答](#day4-qa)。

#### 验证记录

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

<a id="day4-qa"></a>

#### 知识问答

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

<a id="day-5"></a>

### Day 5：业务前端与浏览器验收

本机已验证 Node.js 24.21.0、npm 11.19.0。前端使用 Vue 3.5.45、Vite 8.3.8、Element Plus 2.14.8，直接依赖固定版本，间接依赖由 `package-lock.json` 锁定。

#### 页面与接口对应

| 导航 | 页面行为与数据来源 |
| --- | --- |
| 任务管理 | GET /tasks 列表、状态与负责人 AND 筛选；POST /tasks 创建；PATCH /tasks/{id}/status 修改状态 |
| 部门查询 | GET /departments 读取 ID、名称并分页 |
| 员工查询 | GET /employees 读取员工，结合部门接口展示所属部门 |
| 服务状态 | GET /health 显示真实健康请求结果及最近检查时间 |

所有业务记录和负责人选项来自 FastAPI；前端仅定义状态、优先级的中文标签。列表响应为数组，每页展示 20 条，请求 21 条用于判断是否还有下一页。Day 6 增加独立统计接口，页面总数从该接口读取；不使用本页数组长度推算总数。负责人、部门选项按每批 100 条读取完整目录，不只取第一页。

创建弹窗包含标题、描述、负责人、初始状态、优先级和截止日期。负责人提交数字 ID，留空提交 null；日期格式为 YYYY-MM-DD。标题去除首尾空白后校验 1～200 个字符，描述按 UTF-8 字节校验 TEXT 容量。后端 422 字段错误映射到表单，字符串业务错误显示提示；失败保留填写内容。

`api/client.js` 统一读取 VITE_API_BASE_URL、编码查询参数、发送 JSON、处理 HTTP/网络/超时错误，并区分取消请求。业务请求超时为 10 秒，健康请求为 5 秒。页面切换会取消读取；切换筛选还校验请求序号，避免旧响应覆盖新结果。创建和状态更新不自动重试，操作期间禁用相应按钮。写请求超时或连接中断时提示“操作结果尚未确认”，需要刷新核实后再决定是否重试。

状态修改等待服务器成功响应后重新读取当前筛选页；失败保留原状态。状态从待办变为已完成时，如果当前筛选为待办，该任务将从结果中移除。组织目录加载失败时有独立提示和重试，任务仍可按员工编号显示；创建时可以显式选择未分配。

#### 改动文件与原因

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

#### 1. 安装前端依赖

在项目根目录执行；本阶段开发时已安装，首次获取项目时执行即可：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
npm.cmd --prefix frontend ci
```

#### 2. 准备前端公开配置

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

#### 3. 同时运行前后端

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

后端通过 `CORSMiddleware` 精确允许 `http://localhost:5173` 和 `http://127.0.0.1:5173`，当前开放 GET、POST、PATCH、DELETE 和 Content-Type 请求头，不启用凭证。前端直接请求后端，没有通过开发代理绕过跨域检查。如果更改前端端口，需要同时修改 Vite 配置和根 `.env` 的 `CORS_ORIGINS`，再重启两个服务。

#### 4. 手动验收

1. **查看真实列表**：打开 http://127.0.0.1:5173/，默认进入任务管理。对照 Swagger 的 GET /tasks 或数据库客户端核对 ID、标题、状态、负责人、优先级、日期。未分配负责人显示“未分配”，日期为空显示“—”。
2. **检查导航和组织目录**：依次点击部门查询、员工查询，核对部门名称和员工归属。再进入服务状态，确认“后端服务已连接”和 enterprise-ai-hub，点击“重新检查”核对检查时间变化。
3. **检查筛选和分页**：回到任务管理，分别选择状态、负责人，再组合选择；清空筛选应恢复列表。更改筛选后回到第 1 页。数据超过 20 条时下一页可点击；数据不足时按钮禁用。空结果应显示明确提示。
4. **本地校验**：点击“创建任务”，直接确认或填写纯空格标题，预期标题下显示错误，弹窗保留。标题超长或描述超出字节限制也不能提交。
5. **真实创建**：填写“Day 5 手动验收”，选择真实员工或留空，指定状态、优先级和可选日期。点击一次“确认创建”，提交期间按钮显示加载，成功后显示新 ID。列表按 ID 升序排列，新任务可能在后面的页，或受当前筛选条件限制；可清空筛选后翻页，或按返回 ID 在 Swagger 查询。刷新浏览器和数据库客户端，确认已保存。
6. **状态修改**：在任务行的状态控件中修改为进行中、已完成，核对成功提示和刷新后的状态；当任务不再满足当前状态筛选时，应从当前结果中消失。
7. **请求失败与恢复**：停止后端，点击“刷新任务与统计”，预期明确失败提示，页面不填充假数据。重启后端后点击重试加载任务，应恢复真实列表。服务状态页也可用“重新检查”验证恢复。正常读取超时为 10 秒，健康检查为 5 秒。
8. **查看请求与字段校验**：按 F12 打开 Network，查看创建请求的 Payload 和 Response，确认状态值、数字负责人 ID 和服务器响应。自动浏览器测试通过注入符合后端格式的 422 响应验证字段错误展示和内容保留；正常表单会提前拦截空标题。后端真实 422 行为由 pytest 接口测试单独验证。
9. **窄屏与控制台**：用浏览器设备工具切换到 390px 宽度，检查导航、筛选和弹窗；任务表格可在表格区域横向滚动。Console 不应出现未捕获的页面异常。

手动创建和修改使用真实开发库，会保留记录。自动浏览器测试使用自己的事务和独立测试记录，结束后回滚；不会撤销你通过正常页面保存的内容。发生创建超时或网络中断时，先刷新或按标题核实，避免重复创建。

只打开前端而没有启动后端时，错误提示是预期行为。前端构建成功也不能代替真实接口联通验收。

#### 5. 前端测试与构建检查

```powershell
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

测试使用 Node 内置测试工具，覆盖查询编码、请求类型、422 错误、取消、超时、写入结果不确定性、响应校验和目录分页。构建成功后输出到 `frontend/dist/`。本阶段在本地运行，不部署网站。

三个问题及完整解释见下方 [Day 5 知识问答](#day5-qa)。

#### 验证记录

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

<a id="day5-qa"></a>

#### 知识问答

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

<a id="day-6"></a>

### Day 6：真实任务统计看板

#### 接口与统计口径

`GET /tasks/stats` 返回当前筛选下全部匹配任务的数量，数据由 MySQL 按状态聚合；不读取演示清单、不在前端累计数量。

| 参数 | 约定 |
| --- | --- |
| status | 可选：todo、in_progress、done；不传表示全部状态 |
| assignee_id | 可选：1～2147483647 的整数；不传表示全部负责人，包含未分配任务 |
| unassigned | 可选，默认 false；true 表示只查询负责人为空的任务，不能同时指定 assignee_id |

状态与负责人条件同时提供时取 AND 交集；unassigned=true 使用数据库 IS NULL 查询。接口不提供分页参数；额外传入 offset、limit 不影响统计。列表与统计复用相同的筛选模型和 WHERE 条件，统计总数覆盖全部匹配记录。非法或冲突筛选返回 422；数据库不可用返回脱敏的 503，其他数据库错误返回脱敏的 500。

响应示例（实际值随数据库变化）：

```json
{"total":25,"todo":12,"in_progress":8,"done":5}
```

`total = todo + in_progress + done`。缺少的状态补 0；无匹配任务时四项均为 0。选择“待办”后，统计只覆盖匹配的待办任务，其他两项为 0。统计路由注册在 `/tasks/{id}` 前，避免把 stats 当成整数 ID。

#### 前端联动和异常处理

- 在原任务页显示任务总数、待办、进行中、已完成四张卡片；桌面四列、窄屏两列。
- 筛选、清空筛选、翻页、创建成功、状态更新成功及“刷新任务与统计”都会用同一份筛选快照重新读取列表和统计。翻页只改变列表范围，不改变统计范围。
- 读取时取消上一轮请求，并核对请求序号；一轮请求结束后分别展示两个接口的结果。列表或统计任一失败时，另一部分仍可展示；失败部分有独立提示和重试入口。
- 加载和统计失败时显示“—”，不会把失败伪装为 0，也不会继续显示旧筛选下的数值。统计恢复后，重新显示真实值。
- 创建期间禁用提交并阻止重复进入提交函数；更新期间禁用该行状态操作。写入不自动重试，超时或连接中断时先刷新核实，避免重复创建。
- 创建或修改已成功、随后读取失败时，成功提示仍表示写入已完成；应重试读取，不要再次创建。

#### 改动文件与原因

| 文件 | 原因 |
| --- | --- |
| backend/app/schemas/task.py | 共享筛选模型与四项统计响应 |
| backend/app/services/tasks.py | 共用筛选条件，单次分组聚合全部匹配记录 |
| backend/app/api/tasks.py | 统计静态路由、参数及 Swagger 响应说明 |
| backend/tests/test_business_api.py | 静态路由、空统计、参数、脱敏失败及 OpenAPI 回归 |
| backend/tests/test_business_api_mysql.py | 真实筛选、跨页统计、未分配任务和创建更新刷新闭环 |
| frontend/src/api/tasks.js | 统计请求及非负整数、总数关系校验 |
| frontend/src/components/TaskStats.vue | 四项卡片、加载、失败和重试入口 |
| frontend/src/views/TasksView.vue | 统一筛选快照、同步刷新、分别处理列表和统计失败 |
| frontend/src/style.css | 卡片样式与 390px 两列适配 |
| frontend/tests/api-client.test.js | 统计参数、真实零值、无效响应及失败恢复测试 |
| README.md | Day 6 接口、运行命令、验收与实际结果 |

沿用现有表结构、依赖和创建表单，不增加 AI 功能。

#### Windows PowerShell 运行命令

窗口 A 启动后端：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
& '.\backend\.venv\Scripts\python.exe' -m uvicorn app.main:app --app-dir backend --reload --reload-dir backend/app --host 127.0.0.1 --port 8000
```

窗口 B 启动前端：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
npm.cmd --prefix frontend run dev
```

窗口 C 检查统计（无需写入）：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/tasks/stats'
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/tasks/stats?status=todo'
# 把 1 换成 GET /employees 返回的真实员工 ID。
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/tasks/stats?status=todo&assignee_id=1'
```

普通测试与构建不要求先启动服务：

```powershell
& '.\backend\.venv\Scripts\python.exe' -X utf8 -m pytest backend/tests -q
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

真实 MySQL 全套测试要求已初始化的 `_dev` 或 `_test` 库及本地有效凭据。测试使用保存点和外层事务回滚；自增 ID 可能出现间隔：

```powershell
$env:EAH_RUN_MYSQL_TESTS = '1'
try {
    & '.\backend\.venv\Scripts\python.exe' -X utf8 -m pytest backend/tests -q
} finally {
    Remove-Item Env:EAH_RUN_MYSQL_TESTS -ErrorAction SilentlyContinue
}
```

#### 需要亲自验证的操作

1. 打开 [任务页](http://127.0.0.1:5173/) 和 [Swagger](http://127.0.0.1:8000/docs)，核对看板四项与 `GET /tasks/stats`，检查总数等于三个状态之和。
2. 分别筛选状态、负责人，再组合筛选；列表和看板应同时变化。若匹配任务超过 20 条，翻页后看板数量应保持不变。
3. 选择一名真实负责人并筛选待办，记录此时数量。创建一条“Day 6 手动验收”待办任务并分配给该人；待办数应加 1。新记录按 ID 升序排列，可能需要翻页。
4. 把新任务改为进行中，确认任务离开待办列表、待办数减 1；切换到进行中筛选后找到该任务，再改为已完成。清空状态筛选时，总数保持不变，各状态数量相应转移。
5. 刷新整个浏览器，重新设置相同负责人筛选，核对该任务仍为已完成，统计与 Swagger 一致。
6. 选择无匹配结果的条件，确认明确空列表提示且四项为 0。停止后端再点击刷新，确认显示失败和“—”；重启后点击重试恢复。
7. 创建时连续点击确认，观察 F12 Network 只发出一次 POST；用 390px 宽度检查卡片为两列且页面不横向溢出。

正常页面手动创建和更新会保存在开发库中。本次自动测试与浏览器演示使用独立测试事务，结束后回滚，不保留演示记录。

三个理解问题与解释见下方 [Day 6 知识问答](#day6-qa)。

#### 验证记录

2026-11-17：

- 开发前基线：后端 `118 passed, 24 skipped, 1 warning`；前端 Node 测试 `20 passed`。
- 增加 `/tasks/stats`、共享筛选模型与真实聚合服务；新路由先于 `/tasks/{id}`。统计覆盖全部匹配任务，包含未分配任务；无匹配记录时补齐四项 0。
- 普通后端回归为 **`136 passed, 26 skipped, 1 warning`**；显式启用真实 MySQL 后为 **`162 passed, 1 warning`**，包含 136 项普通测试与 26 项真实 MySQL 测试。比原有代码增加 18 项普通测试、2 项真实 MySQL 测试。
- 前端 Node 测试为 **`23 passed`**，新增统计参数、无效响应与失败恢复覆盖；`npm.cmd --prefix frontend run build` 通过。
- 真实 Chrome + Vite + FastAPI + MySQL 完成 **14 项浏览器验收**，覆盖接口文档、静态路由、跨页统计、组合筛选、空结果、真实创建及重复点击、PATCH 失败保留状态、状态流转、整页刷新、加载、统计和列表各自 503 重试、快速筛选、桌面与 390px 布局。没有未捕获的页面异常。
- 跨页演示使用 25 条独立任务：第一页 20 条、第二页 5 条，看板始终为 `total=25,todo=12,in_progress=8,done=5`。创建一条任务并完成待办→进行中→已完成后，刷新读到 `total=26,todo=12,in_progress=8,done=6`。
- 故障注入仅用于 HTTP 失败和延迟分支；正常创建、更新与刷新均访问真实 MySQL。浏览器测试的请求 Session 采用保存点，由测试最外层事务统一回滚。
- 后端全套测试及浏览器演示前后，三张表的全部持久化记录摘要一致；数量保持 **departments=2、employees=2、tasks=5**。临时 Chrome、Vite、FastAPI 已停止，演示记录不留在业务库中。
- 后端 TestClient 在沙箱内无输出后中止，改在正常本地权限下运行通过；Vite 初次构建遇到沙箱 realpath EPERM，同样在正常本地权限下通过。测试警告仍是原有 TestClient 对 httpx 的弃用提示。
- 本次新增或修改 11 个仓库文件，没有改动表结构、依赖版本及本地 `.env`，未执行 Git 暂存、提交或推送。

<a id="day6-qa"></a>

#### 知识问答

**1. 为什么不能用 `tasks.length` 作为任务总数？列表和统计怎样保证筛选口径一致？**

`tasks` 只保存当前页，最多 20 条。即使数据库里匹配 25 条，第一页数组长度仍是 20。列表使用 `TaskListQuery`，统计使用 `TaskFilters`；前者继承后者，两个 service 查询复用 `_apply_filters()`，保证状态、负责人条件都在数据库中以 AND 组合。统计执行 `GROUP BY status` 和 `COUNT(id)`，不带分页；缺少的状态由后端补 0，总数由各状态数量相加得到。前端只显示接口结果并校验总数关系，不根据当前页推算。两个 GET 仍是独立读取，不表示它们共享同一个并发事务快照。

对应代码：[筛选与统计 Schema](backend/app/schemas/task.py)、[查询与聚合 service](backend/app/services/tasks.py)、[前端响应校验](frontend/src/api/tasks.js)。

**2. 为什么 `/tasks/stats` 必须写在 `/tasks/{id}` 前？把 id 声明为整数还不够吗？**

路由先按路径规则匹配，匹配后才校验参数。`/tasks/{id}` 的动态段可以先接住字符串 stats，随后整数校验会返回 422，不会自动回头尝试后面的静态路由。把 `/tasks/stats` 提前注册，才能让统计请求进入统计处理函数。接口测试同时验证 stats 返回 200、详情路由仍正常，以及 OpenAPI 只为统计声明 status、assignee_id 两个参数。

对应代码：[任务路由](backend/app/api/tasks.py)、[接口及 OpenAPI 回归](backend/tests/test_business_api.py)。

**3. 为什么创建或更新成功后，还要重新请求列表和统计？旧请求与失败又怎样处理？**

POST、PATCH 的响应只表示这一次写入保存后的任务，不包含当前筛选下的完整数量。任务可能因为状态变化离开当前列表，因此页面在成功后重新调用 GET，而不是本地给某个数字加减。读取时保存同一份筛选快照，通过 AbortController 取消旧请求，并校验请求序号；只有最新一轮能更新界面。`Promise.allSettled()` 让列表与统计各自保留真实成功或失败结果。统计加载或失败显示“—”，只有真实空结果才显示 0。写请求不自动重试，提交期间的同步标记还能阻止重复点击发出第二次 POST。

对应代码：[列表与统计联动](frontend/src/views/TasksView.vue)、[看板状态展示](frontend/src/components/TaskStats.vue)、[已有提交保护](frontend/src/components/TaskForm.vue)、[真实闭环测试](backend/tests/test_business_api_mysql.py)。

<a id="follow-up-stages"></a>

## 后续阶段一至四

这一组从 Day 6 之后开始，阶段编号独立于 Day 1 的三个子阶段。

<a id="stage-1"></a>

### 后续阶段一：部门与员工完整 CRUD

Day 6 已由用户验收，本阶段补齐组织管理业务。沿用现有三张表和外键，无表结构迁移，不引入登录、RAG 或 Agent。

#### API 与校验规则

| 方法 | 部门路径 | 员工路径 | 成功响应 |
| --- | --- | --- | --- |
| GET | /departments | /employees | 200，保留原有数组及 offset/limit 分页 |
| GET | /departments/{id} | /employees/{id} | 200，资源详情 |
| POST | /departments | /employees | 201，资源详情及 Location 响应头 |
| PATCH | /departments/{id} | /employees/{id} | 200，修改后的资源详情 |
| DELETE | /departments/{id} | /employees/{id} | 204，无响应体 |

- 名称去除首尾空白后为 1～100 个字符。部门名称唯一，匹配规则遵循现有 MySQL 排序规则和唯一约束；员工姓名允许重复，业务操作始终使用 ID。
- 创建部门的请求体为 `{"name":"研发部"}`；创建员工为 `{"name":"张三","department_id":1}`，其中部门 ID 必须来自真实部门记录。
- 请求体中的 department_id 严格要求 1～2147483647 的整数，拒绝布尔值、数字字符串及 null。路径 ID 同样限制范围。
- 部门 PATCH 必须提供 name；员工 PATCH 可以只提供 name 或 department_id，也可以同时提供。省略字段保持原值，显式 null、空请求和不支持的字段返回 422。
- 有效 ID 对应的资源不存在返回 404；引用不存在的部门返回 422；重复部门名、有员工的部门删除及并发约束冲突返回 409。数据库错误脱敏，不返回驱动原文或凭据。
- 更新和删除先锁定目标记录，检查和写入共用 service 事务，正常提交后才返回成功。数据库唯一约束及外键继续处理并发冲突。

#### 删除影响与任务联动

部门仍有员工时返回 409，不级联删除员工或任务。请先将员工调到其他部门，或明确删除员工，再删除空部门。

删除员工前页面会提示：员工将被删除，关联任务保留并变为未分配。该行为由现有 `tasks.assignee_id ON DELETE SET NULL` 保证，不在应用中批量删除任务。删除不改变任务状态，因此不按负责人筛选时，任务总数及各状态总数保持不变；按已删除员工 ID 筛选时返回空结果。

再次进入任务管理页会重新读取部门、员工目录。负责人选项和已分配任务显示员工 ID，允许区分同名员工；任务请求仍提交数值 assignee_id。员工改名、调整部门或删除后，重新读取即可看到最新信息。

#### 前端交互

- 部门管理、员工管理均提供详情、新增、编辑和删除确认，详情与编辑前读取真实详情接口。
- 员工表单从真实分页部门接口加载全部可选部门；加载失败可以重试，没有部门时先创建部门。
- 表单失败保留内容并展示字段错误；写入期间禁用重复操作及关闭弹窗。读取支持取消及请求序号检查。
- 删除确认前不发送 DELETE。删除后刷新列表；如果当前页变空且不是第一页，自动退回前一页。
- 写入不自动重试。超时或连接中断时按提示先刷新核实，不把结果不确定解释为确定失败。
- DELETE 返回 204，由统一请求模块按空响应处理；跨域白名单明确允许 DELETE，并保留未知来源及未配置方法的拒绝测试。

#### 应用账号最小权限

用户已使用数据库管理账号执行以下授权，助手随后只读检查确认生效。新环境按实际数据库、账号和连接主机替换后执行；已有环境不必重复。程序不自动扩权或修改账号密码。

```sql
GRANT UPDATE (name), DELETE
ON `enterprise_ai_hub_dev`.`departments`
TO 'enterprise_ai_hub_app'@'127.0.0.1';

GRANT UPDATE (name, department_id), DELETE
ON `enterprise_ai_hub_dev`.`employees`
TO 'enterprise_ai_hub_app'@'127.0.0.1';
```

沿用已有 SELECT、INSERT 和任务状态列 UPDATE 权限。无需新增任务表 DELETE 权限，也不通过应用账号执行管理授权。

#### 改动文件与原因

本阶段涉及 25 个仓库文件（包含与 Day 6 重叠修改的文件），四个新增文件为两个表单和两个组织接口测试文件。

| 文件 | 原因 |
| --- | --- |
| backend/app/schemas/department.py、employee.py | 创建与部分更新的严格输入校验 |
| backend/app/services/departments.py、employees.py、exceptions.py | CRUD、事务、404/409/422 业务异常与删除规则 |
| backend/app/api/departments.py、employees.py | 八项新增操作、Location、204 空响应及 OpenAPI |
| backend/app/main.py | 集中映射业务异常，允许 DELETE 跨域请求 |
| backend/tests/test_organization_api.py、test_organization_api_mysql.py | 新增 72 项普通测试、10 项真实 MySQL 测试 |
| backend/tests/test_business_api.py、test_cors.py | 更新接口集合与 DELETE 预检，继续拒绝未配置的方法 |
| frontend/src/api/departments.js、employees.js、client.js | CRUD 请求、响应校验和名称/部门字段错误提示 |
| frontend/src/components/DepartmentForm.vue、EmployeeForm.vue | 新增编辑表单、内容保留与重复提交保护 |
| frontend/src/views/DepartmentsView.vue、EmployeesView.vue | 详情、编辑、删除确认、失败恢复与末页退页 |
| frontend/src/components/TaskForm.vue、views/TasksView.vue | 在负责人标签加入员工 ID，区分同名员工 |
| frontend/src/App.vue、style.css | 管理导航、行操作与详情弹窗布局 |
| frontend/tests/api-client.test.js | 新增四项组织接口请求与错误处理测试 |
| README.md | 阶段一契约、权限、运行、验收、实际结果和知识问答 |

#### Windows PowerShell 运行与检查

窗口 A：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
& '.\backend\.venv\Scripts\python.exe' -m uvicorn app.main:app --app-dir backend --reload --reload-dir backend/app --host 127.0.0.1 --port 8000
```

窗口 B：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
npm.cmd --prefix frontend run dev
```

窗口 C 运行普通测试及构建（无需先启动两个服务）：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
& '.\backend\.venv\Scripts\python.exe' -X utf8 -m pytest backend/tests -q
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

显式启用真实 MySQL 测试：

```powershell
$env:EAH_RUN_MYSQL_TESTS = '1'
try {
    & '.\backend\.venv\Scripts\python.exe' -X utf8 -m pytest backend/tests -q
} finally {
    Remove-Item Env:EAH_RUN_MYSQL_TESTS -ErrorAction SilentlyContinue
}
```

仍使用已有 `_dev` 或 `_test` 数据库保护及事务回滚机制；独立测试库配置属于后续阶段。真实测试可能消耗自增 ID，回滚不会使 ID 连续。

#### 亲自验收流程

1. 打开 [业务页面](http://127.0.0.1:5173/) 和 [Swagger](http://127.0.0.1:8000/docs)，检查两个管理页面及 GET/POST/PATCH/DELETE。
2. 使用专门的验收名称创建部门 A、B，打开详情，再编辑 A 的名称；创建重名部门应得到明确冲突提示。
3. 在 A 创建员工，确认支持同名员工但 ID 不同。编辑姓名并将其中一名员工调整到 B，查看详情确认保存。
4. 尝试删除仍有员工的部门，确认返回 409 且记录保留。取消一次删除确认，检查 Network 没有发送 DELETE。
5. 为验收员工创建一条任务；确认负责人选项含姓名、部门及 ID。删除该员工后重新进入任务页，核对任务仍存在、负责人为未分配，任务总数不减少。
6. 删除其余验收员工后，再删除本次创建的空部门 A、B。仅操作自己的验收记录，不删除原有演示部门和员工。
7. 检查空名称、超长名称、失败后表单内容保留、重复点击、服务中断后重试，以及 390px 窄屏布局。数据超过 20 条时验证分页和删除末页最后一条后的退页。

正常页面保存和删除会真实提交。自动接口测试与浏览器演示使用独立测试记录，结束后回滚；它们不会撤销你在正常页面进行的操作。

三个理解问题及解释见下方 [后续阶段一知识问答](#organization-stage1-qa)。

#### 验证记录

2026-11-17：

- 用户确认 Day 6 验收通过，并确认阶段一实施方案；用户先行执行最小授权 SQL。助手只读核实 departments 的 name 列 UPDATE/表级 DELETE、employees 的 name/department_id 列 UPDATE/表级 DELETE 均已生效，未执行授权或更改凭据。
- 在既有两项组织列表操作上增加八项 CRUD 操作，全部业务 API 操作数为十五（不含 `/health`）；沿用三张业务表及现有外键，没有修改表结构、依赖版本或本地配置。
- 普通后端完整回归：**`208 passed, 36 skipped, 1 warning`**；显式启用真实 MySQL 的完整回归：**`244 passed, 1 warning`**。本阶段新增 72 项普通测试及 10 项真实 MySQL 测试，覆盖输入、部分更新、删除影响、最终数据库约束和写入回滚。
- 前端 Node 测试：**`27 passed`**，比 Day 6 增加四项组织接口测试；`npm.cmd --prefix frontend run build` 通过。
- 真实 Chrome + Vite + FastAPI + MySQL 完成 **23 项浏览器检查**：接口文档和 DELETE 预检、部门及员工 CRUD、同名员工与 ID、字段省略、确认前取消、重复点击、删除部门 409、删除员工保留任务、任务目录重新读取、详情失败重试、列表失败重试、部门选项失败恢复、过期请求取消、分页及删除末页退页、桌面与 390px 布局。没有未捕获的页面异常。
- 完整浏览器演示通过：创建两个部门 → 创建两名同名员工 → 修改姓名和部门 → 创建关联任务 → 删除员工 → 任务负责人变为 null 且总数不减少 → 删除其余测试员工与空部门。POST、PATCH、DELETE 及正常读取均操作真实 MySQL。
- 503 和延迟分支使用浏览器响应注入；空列表展示也使用隔离响应注入，没有清空原有部门。数据库约束及回滚另由真实 MySQL 测试验证。
- 后端完整回归与两轮浏览器检查前后，三张表的全部持久化记录摘要均一致，保持 **departments=2、employees=2、tasks=7**。所有测试数据最终回滚，临时 Chrome、Vite、FastAPI 已停止。
- 已检查管理页面、员工详情、窄屏页面和表单截图。跨域允许 DELETE，同时继续拒绝未配置的 PUT；唯一后端警告仍为原有 Starlette TestClient 对 httpx 的弃用提示。
- 本阶段涉及 25 个仓库文件；保留此前 Day 6 的未提交改动，未暂存、提交、推送或部署。业务页面的个人验收按上文进行，正常手动操作会提交到开发库。

<a id="organization-stage1-qa"></a>

#### 知识问答

**1. 为什么有员工的部门不能删除，删除员工却能保留任务？**

这由两种不同的外键删除规则决定。`employees.department_id` 指向部门且使用 RESTRICT，部门仍被员工引用时，MySQL 拒绝删除。`tasks.assignee_id` 允许为空，并使用 SET NULL，员工删除时 MySQL 清空关联任务的负责人，任务自身仍保留。service 提前检查可以给出清晰提示，数据库外键则负责处理并发操作和其他客户端写入。删除员工不改变任务状态，全部任务的统计数量不减少；以该员工 ID 筛选时则没有结果。

对应代码：[删除部门](backend/app/services/departments.py)、[删除员工](backend/app/services/employees.py)、[任务外键](backend/app/models/task.py)、[真实完整流程与回滚](backend/tests/test_organization_api_mysql.py)。

**2. PATCH 中省略字段和传入 null 有什么区别，为什么要使用 exclude_unset？**

`{"name":"新姓名"}` 表示只修改姓名，原部门应保留；`{"department_id":2}` 表示只调整部门，原姓名应保留。两个字段都是业务必填，显式传入 null 会被 Schema 拒绝，空请求和额外字段也会返回 422。`EmployeeUpdate` 允许字段省略，`model_fields_set` 记录实际提交的字段，service 使用 `model_dump(exclude_unset=True)` 只取这些字段，避免把未提交字段的内部默认值误写入数据库。前端编辑表单也只发送真正改变的字段。

对应代码：[员工更新 Schema](backend/app/schemas/employee.py)、[员工 service](backend/app/services/employees.py)、[员工编辑表单](frontend/src/components/EmployeeForm.vue)。

**3. 删除确认、防重复提交与数据库事务分别保证什么？**

删除确认让用户在发出请求前了解影响；同步的 submitting/deleting 标记阻止连续点击发送第二次请求；service 事务保证一次请求内的检查、写入和提交整体成功或回滚。三者处理不同环节。当前创建接口没有请求级幂等键，连接中断或超时不能证明服务器没有保存，因此页面不自动重发写请求，而提示先刷新核实。真实删除回滚测试会先验证员工已删除、任务负责人已被外键清空，再故意抛错，确认回滚后员工和原任务负责人都恢复。

对应代码：[部门表单](frontend/src/components/DepartmentForm.vue)、[删除确认与状态](frontend/src/views/EmployeesView.vue)、[请求错误处理](frontend/src/api/client.js)、[真实 DELETE 后回滚测试](backend/tests/test_organization_api_mysql.py)。

#### 阶段一补充：任务负责人重新分配

任务列表的负责人列现在可以选择其他员工或“未分配”。提交期间禁用同一行的状态和负责人操作，成功后重新读取列表及统计，失败时保留原负责人并显示提示。部门/员工目录加载失败时暂不允许修改负责人，可先重试目录读取。

##### 接口及筛选

`PATCH /tasks/{id}/assignee` 只修改负责人，返回保存后的任务（200），其他字段保持原值。必须提供 assignee_id，严格整数表示分配，null 表示清空；省略、布尔值、数字字符串和额外字段返回 422。任务不存在返回 404，员工不存在返回 422，并发外键冲突返回 409。更新在带行锁的事务中完成，提交后才返回成功。

```json
{"assignee_id": 2}
```

```json
{"assignee_id": null}
```

负责人筛选区分“全部负责人”“未分配”“具体员工”：

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/tasks?unassigned=true'
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/tasks/stats?unassigned=true&status=done'
```

全部负责人不传这两个负责人参数；未分配传 unassigned=true；具体员工传 assignee_id。不可同时传 unassigned=true 和 assignee_id。未分配表示负责人为空，与任务业务状态分别管理；改负责人不改变状态。任务被分配后从“未分配”结果中消失；清空后从原员工的结果中消失，均为正常筛选行为。

用户已执行额外的最小列权限授权，程序没有自行扩权：

```sql
GRANT UPDATE (assignee_id) ON `enterprise_ai_hub_dev`.`tasks`
TO 'enterprise_ai_hub_app'@'127.0.0.1';
```

##### 修改文件与验证

- backend/app/schemas/task.py：新增负责人更新请求，扩展共享筛选并拒绝冲突组合。
- backend/app/services/tasks.py、api/tasks.py：负责人更新事务、IS NULL 条件及新接口。
- frontend/src/api/tasks.js、views/TasksView.vue：负责人编辑、清空、三种筛选及保存后刷新。
- backend/tests/test_business_api.py、test_business_api_mysql.py、frontend/tests/api-client.test.js：输入与错误、字段保留、删除后重新分配、主动清空和真实回滚测试。
- README.md：本补充说明及最新验证记录。

2026-11-17 实测：普通后端 **224 passed, 38 skipped**；前端 **29 passed**，生产构建通过；真实任务、组织和跨域回归 **199 passed**。后端仍有一个原有 TestClient/httpx 弃用警告。

显式启用真实 MySQL 的全部测试为 **259 passed, 3 failed**。三项失败均属于已有演示填充测试：当前库新增的 [DEMO] 部门（首先检测到 ID 155）不属于固定演示清单，触发 `DemoSeedConflictError` 安全保护。未重命名、覆盖或删除这些业务记录，也未弱化填充保护或跳过失败来声称全套通过。

真实 Chrome + FastAPI + MySQL 的 **8 项检查通过**：删除原员工后变为未分配、组合筛选与统计、写入失败保留原值、重新分配后的筛选变化、主动清空、整页刷新及无未捕获异常。失败分支使用隔离 503 响应注入，其余操作访问真实数据库。测试及浏览器演示前后三表摘要保持一致，保留 **4 个部门、4 名员工、7 个任务**；演示数据已回滚，临时服务已停止。

##### 亲自验收及三个理解问题

按前文命令启动两个服务，创建专用验收员工 A、B 和由 A 负责的任务；删除 A 后，筛选“未分配”找到任务，再分配给 B，切换到 B 的筛选并刷新浏览器。最后主动清空负责人，确认任务回到“未分配”列表且状态不变。正常页面操作会真实保存。

1. 为什么“全部负责人”和“未分配”不能都用省略 assignee_id 表示？答：前者不限制负责人，后者要求数据库 assignee_id IS NULL，查询含义不同。
2. 为什么重新分配后任务会离开当前列表？答：它不再满足原负责人或未分配条件，页面重新读取数据库后的结果是正确变化。
3. 为什么更新只返回成功还不够，要重新读取统计？答：负责人改变会影响筛选范围内的数量，列表和统计应使用相同条件重新查询。

<a id="stage-2"></a>

### 后续阶段二：数据库迁移与独立测试环境

本阶段只建立工程基础，不增加业务接口或前端功能。固定 Alembic 1.20.1、Mako 1.4.3、MarkupSafe 3.0.4，沿用已有 SQLAlchemy、PyMySQL 版本。

#### 迁移、初始化与版本管理

- `app/db/baseline.py` 保存 `0001_business` 三表结构快照；历史迁移不读取未来的 ORM 模型。后续表结构变更新增 revision，不能修改已发布的基线快照。
- 新空库通过 `upgrade --apply` 创建三张表及版本表；已有完整三表先校验字段、主键、约束、索引、字符集、引擎和外键规则，再通过 `baseline --apply` 登记。部分缺表、未知对象、不兼容结构和未知版本均需先核对。
- 已有三表但没有版本的数据库不能直接升级，防止重复建表；baseline 也不会补表或修复已有结构。
- 开发库本次只增加 `alembic_version` 表并登记 `0001_business`，不改变原三表和业务记录。应用启动不执行迁移。
- 旧初始化入口只保留结构检查。迁移和演示填充共用同一数据库命名锁，避免这两个显式工具同时修改同一库。
- 直接 Alembic 命令会被项目环境脚本拒绝，请通过受保护的 `scripts.migrate` 入口操作。ini 文件不保存连接 URL 或密码。
- MySQL DDL 可能隐式提交，失败后先检查当前版本和实际结构，再决定恢复步骤；不能假定 Python 事务会撤销已经生效的 DDL。

#### 测试库和专用账号准备

请使用数据库管理客户端，先检查目标名称是否已存在：

```sql
SELECT SCHEMA_NAME FROM information_schema.SCHEMATA
WHERE SCHEMA_NAME = 'enterprise_ai_hub_test';
SELECT User, Host FROM mysql.user
WHERE User = 'enterprise_ai_hub_test_app';
```

发现已有对象时先核对用途和权限，不重建、不重置密码。确认可新增后执行（密码在本机替换，不发到聊天或提交仓库）：

```sql
CREATE DATABASE enterprise_ai_hub_test
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'enterprise_ai_hub_test_app'@'127.0.0.1'
    IDENTIFIED BY '<在本机替换为新密码>';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX, REFERENCES
ON enterprise_ai_hub_test.*
TO 'enterprise_ai_hub_test_app'@'127.0.0.1';
```

该账号只授权测试库，不授予开发库访问权限，也不需要 DROP 表权限。程序不会自行建库、创建账号或执行授权。

在项目根 `.env` 中追加独立配置，保留已有 `DB_*`：

```dotenv
TEST_DB_HOST=127.0.0.1
TEST_DB_PORT=3306
TEST_DB_NAME=enterprise_ai_hub_test
TEST_DB_USER=enterprise_ai_hub_test_app
TEST_DB_PASSWORD="<本机填写测试账号密码>"
```

`TestDatabaseSettings` 仅读取 `TEST_DB_*`，缺失时拒绝真实测试，不回退开发配置。库名必须以 `_test` 结尾，不能与开发库同名，也不能复用开发账号；建立连接后核对实际 DATABASE()。原五个真实数据库测试模块使用统一的连接保护。

若返回 MySQL 1045，说明当前凭据未通过账号认证；先在管理客户端核对测试账号的 User、Host，并用 127.0.0.1、3306 和 `.env` 中同一密码单独验证登录。使用 `ALTER USER` 修改密码后，`.env` 也需同步；`.env` 不会反向修改 MySQL 账号密码。迁移 CLI 会指出 TEST_DB_USER、TEST_DB_PASSWORD 等待核对字段，不打印密码或驱动原文。1049 表示目标库不存在，权限不足会另行提示，均不自动建库或扩权。

#### Windows PowerShell：安装、预览和版本检查

以下数据库工具命令从 backend 目录运行，不依赖启动 FastAPI：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
& '.\backend\.venv\Scripts\python.exe' -m pip install --index-url https://pypi.org/simple -r '.\backend\requirements-dev.txt'
& '.\backend\.venv\Scripts\python.exe' -m pip check
Set-Location -LiteralPath '.\backend'
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target dev history
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target dev plan
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target dev status
```

`history` 显示已发布版本；`plan`/`status` 只读返回实际表、缺失业务表、当前版本和仓库 head。`--target` 必须显式指定。SQL 预览不连接数据库，也不代表实际目标已经通过结构检查：

```powershell
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test sql
```

已有完整开发库首次登记（本阶段已执行成功的环境无需重复；重复登记同一基线不会重建业务表）：

```powershell
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target dev baseline --apply
```

独立空测试库首次建立结构：

```powershell
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test plan
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test upgrade --apply
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test status
```

开发库将来升级也通过 `--target dev upgrade --apply`，每次先查看迁移文件及数据库影响，并准备适当备份。已登记数据库升级到当前 head 是幂等检查，不会重新创建三表。

#### 回退演练与恢复边界

三表基线的 `downgrade` 明确拒绝删除业务表。本阶段不允许开发库回退，也不允许测试库回退到 base 或使用 `-1` 隐含删除基线；只能指定明确的已有目标版本。

测试文件在临时迁移目录中组合基线和 `0002_probe_index`：升级时增加 `ix_eah_migration_probe` 非唯一索引，回退时只删除该演示索引，最终恢复 `0001_business`。演示 revision 只在 tests/migration_fixtures 中，不进入真实版本 head，也不应用到开发库。表中原有记录必须保持相同。

当前只有基线版本，因此正式目录没有可回退的业务变更。未来新增可逆版本并审阅后，测试库可使用以下命令指定回退目标；涉及删字段或其他数据丢失的版本必须先另行说明影响：

```powershell
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test downgrade --revision 0001_business --apply
```

若遇到 DDL 部分完成：先停止后续写操作，记录 status/plan 和数据库实际结构，核对失败版本的 upgrade/downgrade，再在测试库验证恢复步骤。不要自动 stamp 到 head 或删表重建。版本登记不等于迁移已执行。

#### 运行测试与亲自验收

在项目根目录运行普通测试；默认不连接 MySQL：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
& '.\backend\.venv\Scripts\python.exe' -X utf8 -m pytest backend/tests -q
```

测试库迁移完成后显式运行真实测试，包括索引升级/回退演练：

```powershell
$env:EAH_RUN_MYSQL_TESTS = '1'
try {
    & '.\backend\.venv\Scripts\python.exe' -X utf8 -m pytest backend/tests -q
} finally {
    Remove-Item Env:EAH_RUN_MYSQL_TESTS -ErrorAction SilentlyContinue
}
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

业务测试仍在测试库使用事务/保存点回滚；仅迁移演练会真实提交测试库版本与索引变更，并在 finally 中恢复基线。演示填充测试会在自己的事务中先创建父子记录，不依赖开发库固定 ID。测试前后应比较开发库三表数据摘要、SHOW CREATE TABLE 中的自增计数和结构，确认均无变化。

亲自验收：查看 dev/test 的 status；确认两库各有自己的版本记录；运行真实测试，核对开发库任务数量和 ID 计数不变；正常启动前后端验证部门、员工 CRUD、任务状态、负责人、筛选及统计。浏览器正常业务操作仍使用开发库，不会因为测试配置而改用测试库。

#### 改动文件及代码理解

2026-11-18 验证记录：

- Alembic 1.20.1 安装成功，`pip check` 通过；离线 SQL 包含三张表、唯一/CHECK/外键约束、索引及版本记录。
- 后端完整真实回归 **297 passed, 1 warning**，包含 258 项普通测试与 39 项真实 MySQL 测试；前端 **29 passed**，生产构建通过；警告仍为原有 TestClient/httpx 弃用提示。
- 开发库 plan 结构兼容，已通过受保护入口登记 `0001_business`；登记前后三表记录摘要、SHOW CREATE TABLE 和自增计数完全相同。仅增加迁移版本表。
- 用户自行准备测试库、专用账号及 TEST_DB_*。最初连接返回 1045，核对账号及本机密码后连接成功；认证错误提示和脱敏测试已补充。程序未创建账号、修改密码或执行授权。
- 真实检查发现测试库最初没有表，运行 upgrade --apply 后建立三张业务表及 alembic_version，版本为 0001_business；随后业务回归全部在独立测试库执行。
- 迁移演练在临时版本目录升级到 0002_probe_index，验证非唯一索引存在，再回退到 0001_business，验证索引移除且记录保持一致。演练不进入正式版本 head，不操作开发库。
- 之前开发库保留标记冲突导致的三项演示填充测试，在独立测试库中全部通过。测试库三张业务表在测试结束后记录数均为 0，版本表保留基线。
- 普通模式最终结果 **258 passed, 39 skipped, 1 warning**。真实浏览器 **23 项检查通过，无未捕获异常**；浏览器临时服务的业务 Session 也明确使用 TEST_DB_*，没有改用开发配置。首次浏览器脚本沿用了“开发库始终有部门”的预期，在独立空测试库中调整为“部门加载成功但为空时保存继续禁用”，随后完整通过，业务代码无需变更。
- 浏览器正常流程访问真实 MySQL，失败、延迟和空列表分支使用隔离响应注入。所有业务测试记录回滚，示例索引已移除，两库最终版本均为 0001_business；临时 Chrome、FastAPI、Vite 已停止。
- 最终只读比较与阶段二开始时完全一致：开发库保留 4 个部门、4 名员工、7 个任务，三表自增下一值分别为 255、252、456，结构和记录摘要不变。测试账号实际尝试读取开发库被 MySQL 拒绝。证明当前真实测试及浏览器检查没有消费开发库 ID。
- 已保留原有工作区改动，没有提交、推送、部署或增加业务功能。

| 文件 | 原因 |
| --- | --- |
| backend/requirements.txt、.env.example、app/core/config.py | 固定迁移依赖、独立测试配置示例与 Settings |
| backend/alembic.ini、migrations/env.py、script.py.mako、versions/0001_business.py | 版本脚本、迁移环境及受保护入口 |
| backend/app/db/baseline.py、migrations.py、testing.py | 冻结基线、兼容性检查、命名锁、测试库连接保护 |
| backend/app/db/initialize.py、scripts/db.py、scripts/migrate.py | 初始化改为只读，迁移命令统一入口 |
| backend/tests/conftest.py、test_test_database_config.py、test_migrations.py | 共享配置及误连、失败和迁移保护测试 |
| backend/pytest.ini | 明确业务回滚与迁移恢复两种独立测试方式 |
| backend/tests/test_migrations_mysql.py、migration_fixtures/0002_probe_index.py | 独立测试库真实升级回退演练 |
| 五个已有真实数据库测试模块、test_db_initialization.py | 切换测试连接及旧入口回归；修正空库测试前提 |
| README.md | 当前命令、准备、职责划分、验收及实测记录 |

1. 为什么已有三张表也不能直接 stamp？答：stamp 仅写版本记录，必须先检查实际结构，否则后续迁移会以错误的结构前提执行。
2. 为什么必须把测试库与开发库分开，事务回滚还不够吗？答：回滚不恢复已消耗的自增 ID，DDL 也不保证整体回滚；独立库和专用账号减少环境相互影响。
3. 为什么历史迁移不用当前 ORM metadata？答：模型会继续变化，历史版本必须始终代表当时的结构；新变化通过新的 revision 表达。

<a id="stage-3"></a>

### 后续阶段三：登录、角色权限和组织隔离

#### 登录态与审计

登录使用用户名和密码。后端以随机盐和 Argon2id 保存密码哈希，用随机会话令牌的 SHA-256 摘要在数据库标识会话。原始令牌只在 HttpOnly、SameSite=Strict Cookie 中传输。在生产环境设置 `APP_ENV=production` 并使用 HTTPS。开发时前端和后端使用同一主机名（都用 `127.0.0.1`），并把前端的实际来源配置进 `CORS_ORIGINS`。前端每次请求携带 Cookie，启动时调用 `GET /auth/me` 恢复登录态。CSRF 值只留在页面内存，写操作通过 `X-CSRF-Token` 提交。

`AUTH_SESSION_SECONDS` 默认为 28800 秒，允许 60 到 86400 秒。退出删除当前会话，禁用账号、调整角色或更换绑定撤销该账号的全部会话。登录过期、被撤销或未登录时接口返回 401，前端清理页面数据并回到登录页。权限不足或 CSRF 校验失败返回 403，超出数据范围的详情及修改返回 404，无效关联返回 422。

操作审计记录账号 ID、对象类型与 ID、操作类型、UTC 时间和结果。成功的业务写入与审计一起提交，失败先回滚业务，再单独尝试写失败审计。无法验证身份的登录失败没有操作者 ID，也不出现在组织管理员的日志中。审计不保存密码、令牌、请求体或密钥。审计属于业务操作记录，数据库不可用时失败记录也可能无法写入。

#### 权限矩阵

| 操作 | 普通员工 | 部门负责人 | 组织管理员 |
| --- | --- | --- | --- |
| 部门、员工列表与详情 | 所属部门及本人 | 本部门 | 本组织 |
| 创建、修改或删除部门、员工 | 无权限 | 无权限 | 本组织 |
| 任务列表、详情、统计 | 分配给自己 | 本部门 | 本组织 |
| 更新任务状态 | 分配给自己 | 本部门 | 本组织 |
| 创建、分配、清空负责人 | 无权限 | 本部门 | 本组织 |
| 删除任务 | 无权限 | 无权限 | 本组织 |
| 账号、角色、绑定及操作审计 | 无权限 | 无权限 | 本组织 |

组织是数据隔离边界，部门是组织内的工作单元。组织来自会话确定的账号。复合外键限制员工、任务和账号的关联对象必须在同一组织。部门名称按组织唯一。任务分配给员工后归入其部门，清空负责人后保留部门。管理员将负责人换到本组织另一部门，或移动员工时，已分配任务随负责人调整部门。管理员可创建指定部门的未分配任务，也可留在组织任务池。部门仍有员工或任务时禁止删除。

账号与员工同组织内至多一对一绑定。普通员工、部门负责人启用时需要绑定员工，组织管理员可以独立于员工。已有账号绑定的员工必须先解绑。解绑禁用账号并撤销会话，删除未绑定员工保留任务、清空负责人。系统保留至少一名有效组织管理员。用户名全局唯一，创建时忽略首尾空白并转为小写。

#### API 和 Swagger

| API | 行为 |
| --- | --- |
| `POST /auth/login` | 接受 JSON 用户名和密码。成功设置 Cookie，返回用户、组织、员工归属、权限与 CSRF 值 |
| `GET /auth/me`、`POST /auth/logout` | 读取当前会话或撤销当前会话，退出成功返回 204 |
| `GET /accounts`、`POST /accounts`、`PATCH /accounts/{id}` | 本组织分页查询、新建账号、调整角色或启用状态、绑定或解绑 |
| `GET /audit-logs` | 本组织操作审计，按最新操作优先分页 |
| `POST /tasks`、`DELETE /tasks/{id}` | 创建可指定任务部门，组织管理员可删除任务 |
| 部门、员工、任务其他接口 | 保持已有分页和筛选，统一校验会话、角色和组织；任务响应增加 `department_id` |

在 Swagger 中先执行 `POST /auth/login`，浏览器保存 Cookie。调用写接口时把返回的 `csrf_token` 填入 `X-CSRF-Token`。如需恢复当前 Cookie 的配套值，调用 `GET /auth/me`。接口沿用 `{"detail": ...}` 错误格式。 [Swagger](http://127.0.0.1:8000/docs) · [OpenAPI](http://127.0.0.1:8000/openapi.json)

#### 迁移、权限与恢复

`0002_identity` 保留三张业务表、原 ID 和业务字段。所有现有记录归入初始组织 `initial`（ID 1）。有负责人的旧任务按负责人部门填充任务部门，未分配的旧任务进入组织任务池。新表为 `organizations`、`user_accounts`、`login_sessions`、`audit_logs`。迁移不生成账号或密码，应用启动也不会自动迁移。

先停应用及其他数据库写入，并用 MySQL 备份工具保留开发库的结构、数据及版本表。迁移账号需能在目标库创建新表和索引，修改三张业务表并回填组织字段，同时有外键引用权限。项目使用独立 MySQL 账号，迁移入口检查当前账号的直接授权。环境中的开发账号缺少 `ALTER` 和回填所需的表级 `UPDATE`，需要由 MySQL 管理员准备相应迁移权限。运行时另外需要读写账号及会话、追加审计、更新任务部门和删除任务。建议使用有时间限制的独立迁移账号执行 DDL，应用账号按下列操作授权。

| 表 | 运行所需授权 |
| --- | --- |
| `organizations` | SELECT。命令行创建新组织另外需要 INSERT |
| `departments` | SELECT、INSERT、UPDATE(name)、DELETE |
| `employees` | SELECT、INSERT、UPDATE(name, department_id)、DELETE |
| `tasks` | SELECT、INSERT、UPDATE(status, assignee_id, department_id)、DELETE |
| `user_accounts` | SELECT、INSERT、UPDATE(role, active, employee_id) |
| `login_sessions` | SELECT、INSERT、DELETE |
| `audit_logs` | SELECT、INSERT |

MySQL 的行锁查询还要求执行账号对所锁表具有 SELECT 和至少一种写入或锁表权限。使用独立账号时为只需读取并加锁的 `organizations` 授予适当权限（例如数据库级 `LOCK TABLES`，或表级 `UPDATE`）。迁移不执行任何账号授权。[MySQL 行锁查询说明](https://dev.mysql.com/doc/refman/8.0/en/innodb-locking-reads.html)

开发库恢复使用已核实的升级前备份，先在独立库恢复并检查，再决定如何切换连接。迁移中途出错时先运行 `status` 并核对实际结构，MySQL DDL 可能已经部分生效。受保护 CLI 只允许测试库回退到 `0001_business`。回退预检会拒绝丢失额外组织、不能从旧字段重建的任务部门、账号、会话或审计记录。满足前置条件时，回退只撤销新约束、字段和本版本新表。测试账号如无四张新表的 DROP 权限，回退会在 DDL 前停止。

<a id="stage-3-run"></a>

#### Windows PowerShell 运行

先在独立测试库迁移和回归。以下命令从项目根目录开始，不要求激活虚拟环境。

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
Push-Location '.\backend'
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test sql --revision '0001_business:head'
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test plan
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test upgrade --apply
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test status
Pop-Location

$env:EAH_RUN_MYSQL_TESTS = '1'
try {
    & '.\backend\.venv\Scripts\python.exe' -X utf8 -m pytest backend/tests -q
} finally {
    Remove-Item Env:EAH_RUN_MYSQL_TESTS -ErrorAction SilentlyContinue
}
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

开发库准备好备份和迁移账号后，从 backend 目录执行。每条命令成功后再运行下一条。

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub\backend'
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target dev plan
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target dev upgrade --apply
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target dev status
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.accounts --target dev --username local-admin --apply
```

最后一条命令需要能隐藏输入的交互式终端，密码不走命令行。可用 `--organization <标识> --new-organization-name <名称>` 初始化另一组织及其首个管理员。一般员工和负责人账号通过管理员的“账号管理”页建立。

在两个 PowerShell 窗口分别从项目根目录运行：

```powershell
& '.\backend\.venv\Scripts\python.exe' -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
npm.cmd --prefix frontend run dev
```

#### 2026-11-19 验证记录

- 后端普通模式 270 项通过，43 项真实 MySQL 用例按配置跳过。启用独立测试库后共 313 项通过，其中 43 项连接真实 MySQL。两次均有现存的 TestClient/httpx 弃用提示。
- 前端 31 项通过，生产构建通过。真实 Chrome 验证了三种角色登录、范围和按钮差异、任务状态更新和创建、页面刷新恢复、账号与审计页面、跨组织拒绝、退出后返回 401，以及 390px 布局。无未捕获的页面异常，临时数据库写入均回滚。
- 独立测试库从 `0001_business` 升至 `0002_identity`，最终结构复核通过。临时索引升级和回退演练通过。测试账号未获 DROP 权限，正式版本回退请求在执行 DDL 前被拒绝，因此完整版本回退待有权限的独立环境验证。
- 用户在独立测试库完成亲自验收。普通员工的任务范围、状态修改和部门负责人的分配操作符合预期。两个组织可创建同名部门，任务列表与统计按组织隔离。跨组织读取返回 404，跨组织分配返回 422，退出后读取受保护接口返回 401。禁用员工账号后原会话失效，管理员可查询对应的操作审计。
- 开发库仍为 `0001_business`，只读核对为 4 个部门、4 名员工、7 个任务。现有账号缺少迁移权限，开发库升级、对现有记录的实际回填和首个管理员初始化待具备权限后执行。

#### 亲自验收与代码理解

1. 用首个管理员登录 [工作空间](http://127.0.0.1:5173)，先核对原有部门、员工和任务仍可查询。
2. 选择同部门两条员工记录，分别建立普通员工和部门负责人账号。创建一条分配任务和一条未分配部门任务。用普通员工验证只看到自己的任务且可以改状态，用负责人验证部门任务和统计及分配入口。
3. 登录第二组织，检查同名部门可以存在，第一组织的任务和统计不可见。从 Swagger 尝试关联第一组织部门或负责人，检查返回 422。退出后再调用任务列表应返回 401。
4. 用管理员检查成功和拒绝操作记录。尝试删除绑定员工，验证 409。解绑后在旧会话验证该账号已失效，再删除验收员工。

三个问题：

1. 为什么 Cookie 中的随机令牌与 MySQL 保存的会话摘要不同，退出后旧 Cookie 为什么无法再登录？
2. 为什么任务部门要独立保存，列表与统计如何使用同一组权限条件？
3. 以禁用账号为例，审计与业务事务如何提交，为什么写入结果不确定时需要先刷新核实？

### 阶段四：任务详情、检索、协作记录与归档

#### 接口与业务规则

- `PATCH /tasks/{id}` 支持部分编辑。省略字段保持原值，描述、截止日期和负责人可传 `null` 清空。状态继续使用原状态更新接口。
- 标题关键词、截止日期区间、逾期、状态、负责人和归档筛选均在数据库执行。日期区间含首尾，逾期按北京时间判断，截止日期早于今天且任务未完成时成立。列表按 ID 升序过滤后分页，统计使用相同筛选条件且不受分页影响。
- `POST /tasks/{id}/comments` 从登录会话读取评论作者。评论可查看和发表，不能编辑或删除。`GET /tasks/{id}/history` 显示操作者、时间、新旧字段值及变更来源。
- 组织管理员可在组织内、部门负责人可在本部门内编辑和归档。员工可在任务分配给自己时发表评论和更新状态。重新分配后，访问范围随当前负责人立即变化。归档任务仍可查看详情、评论和历史。永久删除会同时删除协作记录，页面的删除按钮会提示此影响。
- 默认列表和统计排除归档任务，归档视图只显示归档任务。归档不改变待办、进行中或已完成状态。恢复后评论、历史和业务状态均保留。

#### 数据迁移与回退

阶段四新增 `0003_task_collaboration`，在 `tasks` 增加可空的 `updated_at` 和 `archived_at` 字段，并创建 `task_comments`、`task_history` 表。既有任务 ID 和字段保留，迁移后新字段为空，所有旧任务默认在未归档视图。历史在变更实际发生时记录，包括删除员工触发的负责人清空。该记录和员工删除在同一事务中完成。

先检查 `0002_identity` 的独立 `_test` 数据库，再执行增量迁移。不会删表、重建表或提高应用账号权限。MySQL DDL 可能部分生效，若升级中断，先查询 `status` 和 `plan`。开发库目前仍处于 `0002_identity`，其迁移账号缺少前序组织迁移权限，阶段四没有在开发库执行。回退可能丢失协作记录、归档标记和更新时间。迁移会先检查数据损失风险与所需权限，仅测试库可指定版本回退。

#### Windows PowerShell 运行

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
Push-Location '.\backend'
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test history
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test status
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test plan
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test upgrade --apply
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test status
Pop-Location
$env:EAH_RUN_MYSQL_TESTS = '1'
try {
    & '.\.venv\Scripts\python.exe' -X utf8 -m pytest backend/tests -q
} finally {
    Remove-Item Env:EAH_RUN_MYSQL_TESTS -ErrorAction SilentlyContinue
}
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

普通后端回归可单独运行 `& '.\backend\.venv\Scripts\python.exe' -X utf8 -m pytest backend/tests -q -m 'not mysql'`。真实 MySQL 测试仅使用独立测试库。

#### 阶段四验证记录

- 普通后端测试：286 项通过，44 项 MySQL 测试按默认配置跳过。
- 独立 MySQL 测试：44 项通过，覆盖双用户评论、权限、历史、员工删除、逾期边界、归档恢复和列表统计一致。测试事务回滚后无演示数据残留。
- 前端 Node 测试：36 项通过，生产构建通过。
- Chrome 浏览器：负责人在 1280px 视口、员工在 390px 视口完成双账号操作，验证评论署名、状态更新、编辑及字段清空、重新分配后的权限变化、历史、归档视图和统计同步，无未捕获页面异常。
- 开发库只读状态仍为 `0002_identity`，原有 4 个部门、4 名员工、7 个任务未迁移。阶段四数据库迁移仅在隔离测试库中实测。Windows 沙箱曾阻止 Vite 读取已安装依赖，获准重试后构建通过。已有 TestClient/httpx 弃用提示仍然存在。

#### 亲自验收与代码理解

登录负责人和员工两个账号。负责人创建任务并分配给员工，员工发表评论并更新状态。负责人编辑任务、清空日期、重新分配给另一名员工，检查旧负责人失去访问权限。查看历史记录后归档任务，再通过归档视图恢复，核对默认视图及统计。

#### 阶段四学习笔记 · 跟一次任务交接

假设你是部门负责人，甲负责的任务需要交给乙。打开任务详情，把负责人改为乙，再点「保存修改」。沿着这一次点击读代码，就能看清为什么一人的操作会改变另一个人能看到的页面。

1. **页面发出了什么？** 详情抽屉先比较表单和原任务。这次只改负责人，就只发送类似 `{"assignee_id": 乙的员工ID}` 的内容到 `PATCH /tasks/{id}`。接口从 URL 知道改哪条任务，从请求体知道改哪几个字段，从登录会话知道谁在操作。理解这三种信息的来源，就能读懂项目里其他编辑接口。[表单的 saveEdit](frontend/src/components/TaskDetailDrawer.vue) · [任务路由](backend/app/api/tasks.py)
2. **后端怎样决定能不能改？** 服务层检查当前账号有无编辑权限，在该账号可见范围内找到任务并锁住这一行，检查归档状态和新负责人的可见范围。行锁让两个同时修改同一任务的写请求依次处理；只提交改过的字段，也能避免旧表单把另一个人刚改好的标题写回去。[任务服务的 edit_task 和 _update_task](backend/app/services/tasks.py)
3. **一次保存写进了哪里？** 后端比较数据库里的旧值和请求的新值，将任务负责人改为乙，同时写一条字段历史，记录甲、乙、操作者和时间。两项写入使用同一个事务：如果最后提交失败，两项一起回滚。这里就能理解为什么历史记录可信。甲先前写的交接评论属于单独一次请求，仍随任务保留。[字段历史的 apply_changes](backend/app/services/task_history.py)
4. **为什么甲的页面会变？** 保存成功后，操作页面重新请求详情、列表和统计。甲以普通员工身份下次刷新时，后端按当前负责人查询，任务从甲的列表消失；乙可以打开任务并看到交接评论。由此也能解释为什么列表与看板要复用同一套查询条件，只有列表再加分页。[任务列表与统计](backend/app/services/tasks.py)

**读完自检：如果负责人已保存，但浏览器在收到响应前断网，能断定修改失败吗？** 不能。数据库提交和浏览器收到响应是两个时刻。先刷新详情、核对当前负责人和历史，再决定是否重试。可以在浏览器开发者工具的「网络」（Network）面板观察一次正常交接，找出那条 PATCH 请求和保存后的 GET 请求。

**交接时还会遇到的业务问题**

**1. 员工甲写了交接评论，任务转给乙以后，谁还能看这条评论？**

评论随任务保留，作者仍是甲。乙成为负责人后能看到之前的交接说明并继续评论。甲如果是普通员工，移交后刷新就不能再打开任务详情、评论和历史。部门负责人和组织管理员继续按各自的管理范围访问。

**2. 想知道“截止日期为什么推迟、是谁改的”，应该看哪里？**

变更历史可以查到谁在什么时候把日期从哪天改到哪天。延期原因需要经办人在评论里说明，例如“供应商改到周五交货”。修改日期和写入对应历史在同一事务中完成，保存失败时两者一起回滚。评论是单独发表的，即使有人评论“准备延期”，也要看任务日期是否已实际修改。

**3. 只改任务标题，会把原来的截止日期清空吗？**

只改标题时，保存请求省略截止日期，原日期保留。要取消期限，需要在编辑页主动清空日期并保存，对应接口显式提交 `due_date: null`。清空后，这项任务仍保留原业务状态，也会退出「仅逾期」筛选。

**4. 今天到期的任务算逾期吗？为什么翻页后逾期总数没有变？**

按北京时间，今天到期的任务当天仍在期限内。如果到第二天还处于待办或进行中，就计入逾期。假设你有权查看的未归档任务里有 23 项符合「仅逾期」，第一页显示 20 项，第二页显示 3 项，两页看板都应显示 23。列表与看板使用同一套权限和筛选条件，翻页只改变当前展示的记录。

**5. 一项进行中的任务暂时收起来，归档后还能接着做吗？**

可以。归档后它从默认列表和统计移入归档视图，业务状态仍是「进行中」。归档期间可以阅读原有评论和历史；恢复后可以继续改状态、写评论。如果还需要保留交接记录，应使用归档。管理员执行永久删除则会连同评论和历史一起删除。

每阶段完成后先验收，再推进下一阶段。

## 阶段五 · 知识文档接入与索引

在导航中打开「知识文档」，上传 UTF-8（可带 BOM）的 TXT 或 Markdown，每个版本最多 2 MiB。服务端按实际字节数校验，拒绝不支持的扩展名、非法编码、PDF 和二进制控制字符。扫描件、图片和 OCR 超出本阶段范围。上传成功表示原文及待处理记录已提交。点击「刷新列表与处理进度」可查询 worker 的处理结果。空白文档能保存原文，处理时会报告没有可切分的文本。

### 权限与接口

| 接口 | 行为 |
|---|---|
| `POST /documents?filename=…&scope=…` | 以 `application/octet-stream` 发送原文，默认 private，返回 201 和版本详情。 |
| `GET /documents`、`GET /documents/{id}` | 在当前组织和可见范围内分页列出文档，详情包含上传账号、大小、摘要、版本号、状态、进度、失败原因及生效版本。 |
| `POST /documents/{id}/versions?filename=…` | 追加新版本。文档行锁保护递增版本号。 |
| `GET /documents/{id}/versions/{number}/download` | 按当前权限下载该版本的原始字节。 |
| `PATCH /documents/{id}` | 用 JSON 字段 scope 调整访问范围，历史版本与索引同时应用新范围。 |
| `POST /documents/{id}/versions/{number}/retry` | 将失败版本重新入队，其他状态返回 409。 |
| `DELETE /documents/{id}` | 删除文档及全部原文、片段、向量，成功返回 204。 |

上传者管理自己的文档。组织管理员管理本组织文档。部门负责人可管理所属部门设置为 department 的文档。organization 对本组织可见，department 对所属部门可见，private 限上传者和组织管理员。文档部门取创建时的部门，无部门账号可选 private 或 organization。组织和操作者来自会话，跨组织请求返回 404。写入沿用会话 Cookie、CSRF 和审计。页面在请求期间禁用重复提交，写入结果不确定时需先刷新核实。

### 处理与引用

worker 从 MySQL 领取待处理或租约过期的版本。状态依次为 pending、processing、ready，解析或向量生成失败时为 failed。每批最多 16 个片段，更新进度并续租。进程中断后其他 worker 可在 3 分钟租约到期后接手。发布时再次检查租约和文档，已删除的文档、已失去领取权的作业均无法发布。

按段落及行边界切分，每片最多 1000 个字符。超长单行可产生多个同源行片段，以序号区分。单版本超过 8192 片会报告失败。Markdown 额外保存 ATX 标题路径。引用可用文档 ID、版本号、片段序号、起止行和章节定位。重复处理使用版本 ID 与片段序号唯一约束，一个片段对应一条向量记录。片段、模型名、维度、向量及生效版本在同一事务发布。新版本失败时旧的可用版本仍生效。

默认索引实现保存于 MySQL。读取入口 `MysqlIndex.visible_entries(actor)` 联结片段、版本和文档，限定生效版本及当前可见范围，并返回组织、部门、上传者与范围。旧版本可下载，但其索引退出当前检索集合。外部模型按后端配置的完整 URL 接收 `model` 和 `input` 数组，并返回含 `index`、`embedding` 的 `data` 数组。代码校验顺序、数量、维度和有限数值。接入真实服务前在本地配置 `EMBEDDING_URL`、`EMBEDDING_MODEL`、`EMBEDDING_DIMENSION` 和服务所需的 `EMBEDDING_KEY`。地址应指向企业批准接收文档文本的端点。未配置服务时会将非空文档标为失败，配置后可重试。

### 主要改动与迁移

- `backend/app/api/documents.py`、`schemas/document.py`、`services/documents.py` 和 `models/document.py` 实现访问控制、原文管理和版本接口。
- `services/document_worker.py`、`services/document_index.py` 和 `backend/scripts/document_worker.py` 实现领取、切分、向量生成和索引发布。配置项在 `backend/app/core/config.py` 和根目录 `.env.example`。
- `backend/migrations/versions/0004_knowledge_documents.py` 使用 `backend/app/db/knowledge_v4.py` 的结构定义新增四张表。原文以 MEDIUMBLOB 随版本保存，列表不读取原文。旧业务表无需回填。升级前备份目标库，迁移账号需具备新表 CREATE、被引用表 REFERENCES 等权限，运行账号需能读写文档业务表。MySQL DDL 中断后先检查版本与实际表结构。测试库回退目标为 `0003_task_collaboration`，已有文档时拒绝回退；空库回退需新表 DROP 权限。
- `frontend/src/views/DocumentsView.vue` 和 `frontend/src/api/documents.js` 提供上传、详情、范围、版本、下载、重试与删除；统一客户端增加原始文件上传和二进制下载，应用导航增加知识文档入口。

### Windows PowerShell 复现

以下命令使用独立测试库。在项目根目录运行后端和前端回归。

```powershell
Push-Location backend
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test status
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test upgrade --apply
Pop-Location
$env:EAH_RUN_MYSQL_TESTS = '1'
try {
    & '.\backend\.venv\Scripts\python.exe' -X utf8 -m pytest backend/tests -q
} finally {
    Remove-Item Env:EAH_RUN_MYSQL_TESTS -ErrorAction SilentlyContinue
}
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

手动验收时，三个 PowerShell 窗口分别从项目根目录运行下列命令。第一个窗口将 API 绑定到通过独立测试库校验的连接池；使用测试账号登录，页面写入会保存在测试库。

```powershell
# 窗口一
Set-Location backend
& '.\.venv\Scripts\python.exe' -X utf8 -c "import uvicorn; from app.main import app; from app.db.testing import create_test_database_engine; from app.db.session import create_session_factory; db=app.state.database; db.engine=create_test_database_engine(); db.factory=create_session_factory(db.engine); uvicorn.run(app,host='127.0.0.1',port=8000)"

# 窗口二
Set-Location backend
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.document_worker --target test

# 窗口三
npm.cmd --prefix frontend run dev
```

**亲自验收**：上传带两个标题的 Markdown，刷新并核对状态，下载核对原文。上传第二版，检查生效版本；用同部门另一个账号查看，然后收紧为 private 并刷新另一账号。用空白 TXT 验证解析失败，用未配置模型的非空 TXT 验证服务失败；配置真实模型后对后者重试，并核对模型和维度。最后删除专用验收文档。

### 2026-11-21 验收记录

自动化回归中，后端 339 项通过（普通测试 294 项，独立 MySQL 测试 45 项），前端 37 项通过，生产构建通过。向量生成在回归中使用测试替身。Chrome 双账号演示验证了上传、追加版本、下载、收紧访问范围和删除，演示事务已回滚。测试库已从 0003 升至 0004，并验证了存在文档时拒绝回退。正式 0004 的完整降级尚未执行。后端测试保留既有 TestClient 弃用提示。

当天随后在 Windows 本机完成了真实模型联调。Ollama 运行 `qwen3-embedding:0.6b`，通过 `http://127.0.0.1:11434/v1/embeddings` 返回 1024 维向量。测试库中，`测试文档1.txt`、`测试文档2.txt`、`测试文档3.txt` 均显示「可用 · 100%」，生效版本均为 1。三份文档分别有 1、6、21 个片段，每个片段都有一条 1024 维向量，共 28 条。此次核对验证了从上传到索引落库的流程；检索质量和云端服务延迟尚未评测。

### 阶段五学习笔记 · 跟一份文档从上传到索引生效

用当天的 `测试文档2.txt` 串起这条流程。验收时它只有一个生效版本，却在数据库里有 6 个片段、6 条向量。要解释这些数字，先把上传请求和后台处理接起来看。

1. **浏览器把文件交给谁？** 在列表页点「上传文档」，页面将文件字节发给 API；在详情页点「上传新版本」，请求地址里还会带原文档 ID。后端核对身份、范围、格式和大小，保存原始字节和版本记录，将版本设为 `pending`。接口返回 201 时，数据库已有原文，可以下载。此时允许页面显示「待处理 0%」。[上传页面](frontend/src/views/DocumentsView.vue) · [上传服务](backend/app/services/documents.py)
2. **浏览器结束请求后，谁接着做？** 单独运行的 worker 从同一个测试库领取待处理版本，把它改为 `processing`。这张版本表也承担了待办队列的作用。领取时写入有过期时间的标记；如果 worker 中断，另一个进程能接手。原进程恢复后，只有标记仍属于它才能发布结果。这就是这里用“租约”的原因。[领取和发布的 process_one](backend/app/services/document_worker.py)
3. **原文怎样变成向量？** worker 先按段落和行切分，并记住每个片段的来源，再把片段文本分批发给本机 Ollama。模型给每个片段返回一组数字，用来表示文本的语义。这个例子里的 6 是片段数量，1024 是每个向量包含的数字数量。worker 在写库前核对返回数量、维度和数值，避免把无效结果当成索引发布。[切分函数 split_document](backend/app/services/document_worker.py) · [模型调用与向量校验](backend/app/services/document_index.py)
4. **什么时候用户才能看到「可用」？** 模型返回结果后，worker 在同一个事务中保存片段和向量、设置生效版本，并写入 `ready` 和 100% 进度。刷新页面后才能看到这次提交的状态。如果模型调用失败，版本记录会留下失败原因；点重试会把同一个版本重新放回队列。如果已有成功版本，它在新版处理期间继续生效。

**读完自检：碰到「能下载，但还没有生效版本」，先查哪一段？** 能下载说明上传和原文保存已经成功。先刷新详情看最新状态。一直待处理，就查 worker 是否运行、是否与 API 连接同一个库；如果显示失败，就看失败原因，再检查文件内容或 Ollama 配置。这个排查顺序直接来自数据流。

**围绕这条流程的业务问题**

**1. 上传后把电脑上的文件移走，知识库还能下载它吗？**

可以。上传时系统把该版本的原始字节存入测试库。移动、重命名或删除电脑上的文件，都不会改变已上传的版本。如果修改了本地正文，想让知识库采用新内容，需要在文档详情中上传新版本。

**2. 同一份制度修订后改了文件名，应该从哪里上传？**

打开原制度的详情，选择「上传新版本」。例如给《报销制度.txt》上传《报销制度修订稿.md》，两版共用同一个文档 ID，列表继续显示原文档名，版本详情保留各自的文件名。只有从列表页选择「上传文档」，才会创建独立文档，即使文件同名。

**3. 列表已经显示 v2，查询时就一定能用到新版吗？**

列表的 v2 表示最新上传的版本。进入详情，点击「刷新列表与处理进度」，查看 v2 是否为「可用 · 100%」，以及「生效版本」是否为 2。举例说，v1 已生效而 v2 处理失败时，索引继续使用 v1。修复失败原因后对 v2 点「重试处理」即可。如果是首次上传且处理失败，则暂时没有生效版本。

**4. 三份文件为什么会产生 28 条向量？以后怎样找到对应原文？**

系统按片段生成向量。一份文件可以有多个片段，每条向量的 1024 维描述的是这一个片段。沿着下表的关联，可以从向量查回文档、版本和原文位置。

| 业务上要找什么 | 查哪张表 | 怎样关联 |
|---|---|---|
| 文档名称、权限和生效版本 | `knowledge_documents` | 文档主键 `id` |
| 某版的上传原文和处理状态 | `document_versions` | `document_id` 指向文档 |
| 片段正文、起止行和 Markdown 章节 | `document_chunks` | `version_id` 指向版本 |
| 片段的模型、维度和向量 | `document_vectors` | `chunk_id` 指向片段 |

**5. 文档从「部门可见」改成「仅上传者」后，同事还能下载旧版或通过索引找到内容吗？**

普通同事下次访问时，系统按文档的当前权限校验历史版本下载和索引读取。收紧权限立即生效，无需重新生成向量。上传者和本组织管理员仍可访问；已经下载到同事电脑上的副本无法通过更改权限收回。

**6. 在页面删除文档、再上传同名文件，是恢复原来的记录吗？**

页面确认删除后，数据库会一起删除文档、各版本原文、片段及向量，操作审计保留删除记录。按正常页面流程重新上传会分配新的自增文档 ID，原 ID 留下空号。新文档从 v1 开始，每个版本的片段序号也从 1 开始；这些序号只在各自的文档或版本内有意义。


<a id="stage-6"></a>

## 后续阶段六 · 最小可用 RAG

### 2026-11-22 开发与验收环境

用户确认首版方案后实施。实施前只读核对测试库为 `0004_knowledge_documents`，Ollama 仅安装 `qwen3-embedding:0.6b`。本阶段独立测试库已升级至 `0005_rag`，结构检查通过。运行环境沿用 Windows PowerShell、Python 3.12、Vue/Vite，真实向量调用使用本机 Ollama 的 1024 维 embeddings 接口。

新增两张表，`task_documents` 保存任务与文档的唯一关联，`rag_requests` 保存账号内唯一请求编号、问题摘要哈希、处理状态、引用字符范围、模型标识、耗时、用量和错误类别。记录中只保存引用定位信息及技术统计。相同请求编号遇到不同问题返回 409，已完成请求会按当前权限重新构造答案。处理中请求返回可重试的 409，超过三分钟的未完成记录提示重新提问。已记录的失败需使用新编号重试。

### 改动文件及原因

| 文件或入口 | 本阶段职责 |
| --- | --- |
| `backend/app/api/rag.py`、`schemas/rag.py` | 提问、定位引用、任务关联的参数、响应与 OpenAPI 契约 |
| `services/rag.py` | 请求去重、事务边界、重新认证、结果与技术统计落库 |
| `services/rag_retrieval.py` | 权限与生效版本过滤、余弦排序、上下文限额、原句摘录和引用重建 |
| `services/rag_chat.py` | 可选生成服务、固定系统消息、受限 JSON 输出与逐字引用校验 |
| `services/task_documents.py` | 按任务编辑权限关联文档，列表和提问继续执行文档自身访问检查 |
| `services/document_index.py` | 复用索引入口，补充模型超时类别和实际可取得的 token 用量 |
| `db/rag_v5.py`、`models/rag.py`、`migrations/versions/0005_rag.py` | 新表、唯一约束、外键和受保护回退 |
| `db/migrations.py`、`models/__init__.py` | 注册新模型，按数据库实际版本检查结构 |
| `core/config.py`、根目录 `.env.example` | 检索参数和可选生成模型参数 |
| `app/main.py` | 注册路由、允许 PUT 的 CORS 预检、问答响应禁用缓存 |
| `frontend/src/api/rag.js` | 统一问答、来源、关联请求，校验回答基础契约 |
| `components/KnowledgeQuestion.vue`、`TaskKnowledge.vue` | 提问、引用、原文、任务关联，加载、空结果、失败及重复提交处理 |
| `components/TaskDetailDrawer.vue`、`views/DocumentsView.vue` | 接入任务与知识库页面 |
| `tests/test_rag.py`、`test_rag_mysql.py`、前端 `tests/rag.test.js` | 排序、限额、服务失败、引用、防越权和真实数据库回归 |
| 既有 `test_business_api.py`、`test_cors.py`、迁移测试及探针 | 更新接口集合、PUT 预检和最新迁移基点 |
| `scripts/rag_cases.json`、`evaluate_rag.py` | 固定质量评测与真实运行记录 |
| `scripts/rag_browser_demo.py`、`rag_browser_demo.cjs` | 用 Chrome 操作实际页面，连接真实 MySQL 和向量服务 |
| `README.md`、本文件 | 当前进度、目录、运行命令、验收和学习记录 |

### 接口与数据库影响

新增 `POST /rag/questions`，请求包含 UUID `request_id`、问题和可选 `task_id`。响应为 `answered` 或 `insufficient`，携带答案与来源。引用包含文档、版本、片段序号、章节和行号。新增 `GET /documents/{id}/versions/{number}/chunks/{ordinal}`，只读取当前可见的生效版本。任务关联使用 `GET /tasks/{id}/documents` 及 `PUT/DELETE /tasks/{id}/documents/{document_id}`，读取支持分页。

0005 仅新增两张表，旧记录无需回填。升级前应备份目标库，迁移账号需要新表 CREATE 与被引用表 REFERENCES 权限，运行账号需要相应读写权限。关联跟随任务或文档删除级联清理，问答引用记录保留到账号删除。文档删除后旧问答无法重新取得已删除原文。

正式回退目标为 `0004_knowledge_documents`。两张新表任一有数据时拒绝回退；空表回退需 DROP 权限。实际测试库空表回退演练在权限预检查阶段发现缺少 `task_documents:DROP` 和 `rag_requests:DROP`，执行停止，版本保留 0005。程序没有扩展账号权限。已有数据拒绝回退的保护分支已通过真实数据测试，DDL 用 Mock 防止影响共享测试结构。开发库 0005 迁移尚未执行。

### Windows PowerShell 运行

完整启动、回归、真实质量评测与 Chrome 演示命令已集中写入 README 的“阶段六运行与配置”。日常演示需要 API、独立文档 worker、前端三类应用进程，以及 MySQL 和 Embedding 服务。普通 API 启动命令按 DB_* 配置连接目标库，测试验收需使用 README 中明确绑定 TEST_DB_* 的 API 命令。

独立测试库迁移的复现命令如下，先阅读 plan 再执行明确授权的 upgrade。

```powershell
Push-Location backend
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test plan
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test upgrade --apply
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test status
Pop-Location
```

### 实际测试结果

后端完整业务回归和模型契约补测覆盖普通测试及独立 MySQL 测试。普通测试检查排序、阈值、上下文限额、字段边界、生成响应校验、超时与错误脱敏。真实数据库流程验证任务关联、跨组织隔离、重复请求、服务失败、模型调用期间权限收紧、生效版本变化、删除和来源失效。测试数据使用专用事务回滚。最终计数见下方最终核对记录。

前端 39 项测试通过，生产构建通过。Chrome 无头模式连接真实测试库及本机 Ollama，实际完成“上传 → worker 可用 → 提问 → 展示引用 → 打开原文 → 无依据说明 → 另一组织不可检索及来源 404”，也验证了任务详情关联后提问。演示账号和文档在退出外层事务后回滚。浏览器脚本使用真实 cookie 登录与 CSRF。

生成服务尚未配置，真实生成模型的质量、延迟、用量与提示注入抵抗效果尚未实测。生成协议、超时、失败和伪造引用分支用测试替身验证。默认摘录回答在模型语义检索后还使用词语重合判断，对复杂推理、同义改写和多片段综合回答能力有限。

### 固定问题质量评测

`scripts/rag_cases.json` 保存资料、固定问题、参考答案短语和预期来源序号。评测通过 `scripts.evaluate_rag` 真实上传、处理并调用问答 API，分别检查检索命中、参考答案是否出现、引用是否来自本次检索且能打开原文、无依据问题的处理和响应耗时。

本次真实运行使用 top_k 5、上下文 4000 字符、最低余弦分数 0.55、`qwen3-embedding:0.6b`、1024 维和 `extract-v1`。

| 固定问题 | 本次耗时 | 实际结果 |
| --- | --- | --- |
| 差旅报销申请必须在返程后多久提交？ | 95 ms | 命中差旅片段 1，包含“十个工作日”，引用校验通过 |
| 报销凭证应附哪些材料？ | 118 ms | 命中差旅片段 2，包含“电子发票和行程单”，引用校验通过 |
| 机房访客入场前必须做什么？ | 92 ms | 命中机房片段 1，包含登记及蓝色访客证，引用校验通过 |
| 下周火星气温是多少？ | 104 ms | 空检索，依据不足 |
| 报销支持数字货币支付吗？ | 105 ms | 空检索，依据不足 |
| 雪松采购计划的内部代号是什么？ | 111 ms | 答案仅存在于其他组织，空检索，依据不足 |

这次小型固定集的三道有依据问题均命中参考片段、回答包含参考内容且引用有效，三道无可用依据问题均返回不足。记录保留具体题目和结果，尚未对真实企业资料、大规模数据、多轮问题或云端模型质量作出测量。

### 需要亲自验证的操作

用自己准备的制度资料上传并等待可用，问一个正文明确写出的事实，打开来源核对原文与行号。再询问正文没有的信息，确认依据不足。用任务负责人视角从详情关联文档并提问，随后让文档上传者收紧范围，刷新另一账号，确认关联列表和后续查询均失去访问。若准备使用生成模型，配置端点后重跑固定质量评测。

### 学习笔记 · 从提问到引用

在知识库页输入“差旅报销申请必须在返程后多久提交”，前端生成请求 UUID，通过统一 API 模块发送。身份依赖验证 Cookie、CSRF 和当前账号后，`services/rag.py` 先按账号与 UUID 查问答请求表，保存 running 记录并提交。这样客户端网络中断后可以用同一个编号重试。

调用 Embedding 期间数据库事务已经结束，组织锁也释放，其他用户可以继续修改文档权限。模型返回后重新认证、开始新的数据库视图，通过 `rag_retrieval.candidate_query` 过滤当前组织、文档范围、ready 状态、生效版本、模型与维度，再计算余弦分数。最多保留五个片段、四千字符。默认 `extract` 选择有足够问题词重合的完整原句。可选生成模型只能选择真实原文片段，后端把其输出转为字符范围。

返回前再次重新认证并通过 `materialize` 检查任务和全部引用仍可访问，保存引用坐标、耗时和用量后提交。页面展示原句及引用，点击“打开来源”会发送新的 GET 请求，再核对文档权限和生效版本，返回完整片段正文。入口依次是 `KnowledgeQuestion.vue`、`api/rag.js`、`api/rag.py`、`services/rag.py` 和 `rag_retrieval.py`。

### 学习笔记 · 从任务关联到限定查询

有 tasks:edit 权限的用户在任务详情选择文档，前端 PUT 到关联接口。`task_documents.change` 在同一事务里锁定可见任务，检查其未归档、当前账号有编辑权限、文档本人可读，然后写唯一关联并记录操作审计。重复关联不会产生两条记录。

普通任务查看者从详情提问时，请求同时带任务 ID。后端先校验任务，再将候选文档限制在关联子查询中，同时套用此人的文档访问条件。任务与文档的权限分别起作用。文档范围收紧后，关联记录仍可留存，读取和查询会根据当前用户隐藏不可访问的文档。任务删除或文档删除时，数据库外键自动清理对应关联。

### 当天流程难点与问答

**为什么给问题生成 UUID？**

请求超时可能发生在后端已经生成答案并提交记录之后。UUID 让同一账号的重试找到原记录，避免再次调用模型。后端仍会按最新权限恢复引用，如果来源变化则返回 409，提示重新提问。

**为什么模型请求前后要结束事务和重新认证？**

外部服务可能耗时几十秒。持续持有组织锁会阻塞该组织写操作，旧事务视图也可能继续看到调用前的权限。短事务保存请求状态，模型调用在事务之外进行，随后重新认证并读取当前可见资料。回答返回前再检查一次，覆盖模型调用期间的权限、版本和任务变化。

**引用存在于原文，就能证明答案一定正确吗？**

逐字校验能证明来源与摘录的对应关系。回答是否真正解决问题，还需判断条件、否定词和上下文，因此评测同时记录参考答案、预期来源和无依据处理。默认版本适合正文直接陈述的单段事实，复杂问题需要更丰富的评测和生成模型实测。

**任务可见，为什么关联的文档可能看不到？**

任务和知识文档各自有组织及访问规则。关联只记录两者的关系，文档读取、检索和打开来源都会再验证文档权限。管理员、部门负责人、普通员工可能看到不同的关联列表。

**只保存引用坐标，怎样重新展示答案？**

每条引用保存片段 ID 与起止字符位置，重试时重新取得当前可读片段并截取相同原句。模型选取的原句也转换为这一表示。记录还保留模型配置名称、耗时与服务实际返回的用量。模型别名对应的底层权重如有替换，需要运维另外固定服务版本。


### 最终核对记录

2026-11-22 最终后端完整运行结果为 355 项通过，其中普通测试 309 项、独立 MySQL 测试 46 项，总耗时 19.61 秒。前端 39 项通过，最新 Vite 生产构建通过。补充了关联列表过期请求取消，以及任务归档或恢复后重新读取关联选项。最新构建再次通过 Chrome 完整演示，演示实际运行 6.25 秒。后端和演示仍有既有 Starlette TestClient/httpx 弃用提示。

实际迁移目标仅为 TEST_DB_* 指向的独立测试库，最终版本 0005_rag。正式 0005 的 DROP 回退因权限不足未完成。开发库迁移、真实生成模型联调、大规模检索性能和复杂问题回答质量仍待验证。

### 2026-11-22 补充验收 · 授权后的正式回退演练

管理员补充表级授权后，再次核对独立库 enterprise_ai_hub_test。测试账号 enterprise_ai_hub_test_app@127.0.0.1 对 task_documents 和 rag_requests 均具备 DROP 和 CREATE 权限，两张表各有 0 条记录。正式迁移命令成功从 0005_rag 回退至 0004_knowledge_documents，状态清单确认两张阶段六表已移除。随后重新升级至 0005_rag，两张表均已恢复。独立运行 status 显示 current 与 head 均为 0005_rag，missing 为空。本次操作仅涉及独立测试库，前次空表回退受权限阻止的待验项已完成。


## 阶段七 · 第一版只读助手

### 2026-11-23 实施与现场

用户确认方案后实施。开发库现场版本为 0002_identity，独立测试库由 0005_rag 升级至 0006_agent_runs。本机安装 qwen3-embedding:0.6b，生成模型未配置。本阶段使用后端固定计划和摘录检索，提供待办、当前可见任务统计、任务详情和关联资料查询。任务编号通过独立字段传入。复杂自然语言规划、综合生成建议质量尚未验证。

### 文件与接口

新增 api/agent.py、schemas/agent.py、services/agent.py、services/agent_tools.py，分别负责认证接口、严格请求与响应契约、有界执行、受控工具分发。新增 db/agent_v6.py、models/agent.py、0006_agent_runs.py，保存执行编号、账号、问题哈希、任务编号、状态、步骤工具名、技术摘要与耗时。问题原文仅在本次后台执行期间传递，持久记录使用摘要哈希。引用记录沿用 rag_requests，结果读取重新检查当前权限。

新增 frontend/src/api/agent.js、views/AgentView.vue，App.vue 增加导航。页面显示加载、失败、部分完成、取消、耗时和引用。相同输入的网络不确定重试保留请求编号，终态后再次执行使用新编号。任务和统计结果按当前数据重新查询。

更新 main.py 路由和禁止缓存名单、models/__init__.py 注册及 db/migrations.py 历史结构检查。新增 test_agent.py、test_agent_mysql.py、frontend/tests/agent.test.js，更新原接口集合、建表依赖顺序断言和迁移探针。浏览器演示脚本增加助手统计验收。README 目录树已补充上述主要入口，脚本逐项核对81个路径均存在。启动命令集中于 README 阶段七运行及阶段六测试库启动段。

POST /agent/runs 返回 202 与执行编号，GET /agent/runs/{id} 读取本人执行，POST /agent/runs/{id}/cancel 取消本人执行。所有写请求沿用 Cookie 与 CSRF，工具逐次从当前会话重认证，复用 tasks 和 rag service 的权限过滤。参数禁止模型或客户端指定运行身份。

### 限额、事务与失败

最多三步及三次调用，执行期限90秒，检索最多五片段和四千字符，问题最多1000字符，待办列表最多20条。知识工具固定摘录模式，资料正文进入检索和引用流程。文档指令不能添加工具或增加调用次数。

每步先提交 running，再调用工具，结束时清理会话缓存、重新认证并锁定执行记录。取消写终态，工具返回后检查终态并丢弃返回结果。在途外部请求结束仍需等待其服务超时。API BackgroundTasks 承载执行，进程中断后由后续读取检查90秒期限并标记超时。失败分支仅保存固定错误文本，完成一部分后失败标为 partial。取消、超时和失败可使用新请求编号重新开始。

独立测试库升级成功，旧表无需回填。正式空表回退因缺少 agent_runs:DROP、agent_steps:DROP 在预检查阶段停止，库保持0006且结构完整。程序没有扩大账号权限。回退演练尚待管理员授权后完成。有数据回退保护位于迁移 downgrade。开发库升级尚未执行。

### 实际验证

后端完整普通测试与真实MySQL回归共368项通过，其中普通318项、真实MySQL50项，16.93秒。随后补充OpenAPI响应模型的受影响接口回归125项通过。测试覆盖参数与身份注入、工具白名单、固定步数、正常待办、跨组织记录读取和取消404、请求编号冲突、失败脱敏、超时、开始前取消和执行中取消。真实业务数据在专用外层事务退出时回滚。

前端40项通过。Vite生产构建通过。Chrome已通过助手统计页面以及上传、worker索引、问答引用、任务关联和跨组织不可访问的原有完整演示，演示数据回滚。助手任务详情、关联资料摘录和引用展示也已通过Chrome实际验收。真实生成模型未配置，综合建议质量和大规模性能尚未实测。保留既有Starlette/httpx弃用提示。

### 学习流程与问答

用户打开助手输入“查看我负责的待办任务”，AgentView.vue生成UUID，经api/agent.js提交。api/agent.py验证登录与CSRF，services/agent.py保存执行与步骤并提交事务，然后后台执行。agent_tools.py用会话绑定的employee_id调用tasks.list_tasks，权限过滤与普通任务列表一致。执行记录保存条数摘要，页面轮询读取状态时重新查询当前可见待办。可在任务页核对负责人和todo状态。

用户提交关联资料问题并填写任务编号，计划先读取任务，再检索关联知识。每步重新认证，rag service同时验证任务权限、关联关系、文档可见范围和生效版本。后台保存引用请求编号，读取执行结果时从当前可见原文重建答案。资料权限收紧后，历史执行也无法继续恢复不可见引用。入口为services/agent.py的execute/read、agent_tools.py的invoke及rag_retrieval.materialize。

**为什么取消后还要检查数据库状态？**

取消请求与工具请求可能并行。取消接口锁定记录并提交cancelled，工具完成后必须清理ORM缓存并重新读取终态，否则可能用旧running对象覆盖取消。真实测试曾捕获旧状态问题，修复后执行中取消测试通过。

**为什么历史结果重新读取当前数据？**

角色、任务分配和资料权限会改变。记录只保存技术摘要与引用定位，展示时重新运行权限过滤。统计显示的是当前可见数据，因此可能与最初执行时不同。

**本阶段的处理建议如何产生？**

先读取任务，再从关联文档提取与问题相关的原句并展示来源。首版沿用受控摘录能力，遇到依据不足会明确返回不足。生成式综合建议需要后续配置和质量评测。


### 需要亲自验证

按README启动测试库API、worker和前端，登录绑定员工的账号查询待办，并与任务页核对。选择已有任务填写编号，询问关联资料中的事实并核对引用。使用另一组织账号确认无法读取原执行编号，收紧文档权限后刷新执行结果检查引用失效。若准备完成正式空表回退演练，需管理员按表授予agent_runs和agent_steps的DROP权限，再按明确目标执行回退与恢复升级。

### 2026-11-23 补充验收 · 阶段七正式回退演练

在独立测试库 enterprise_ai_hub_test 核实迁移账号 enterprise_ai_hub_test_app@127.0.0.1 对两张新表具备 DROP、CREATE 权限，并对 agent_runs 具备 REFERENCES 权限。回退前 agent_runs、agent_steps 各有 0 条记录。正式回退至 0005_rag 后，两张新表均已移除。重新升级并单独执行 status，确认两张表均已恢复，current 与 head 均为 0006_agent_runs，missing 为空。此前因缺少 DROP 权限而待验的项目已完成。

## 阶段八 · 受控任务写入

### 2026-11-23 开发与验收

基于当前工作区已验收的阶段七实现。开始时实查独立测试库为 0006_agent_runs，开发库为 0002_identity。用户确认创建任务、调整负责人和修改状态三种操作后实施。页面采用结构化操作选择和字段输入，后端生成预览，确认有效期五分钟。任务归档、删除等工具仍在本阶段范围之外。

| 改动入口 | 用途 |
| --- | --- |
| api/agent_proposals.py、schemas/agent_proposal.py、main.py | 注册提议、状态查询和四种决定，复用 Cookie、CSRF、错误格式及 OpenAPI |
| services/agent_proposals.py、services/tasks.py | 生成预览，保存确认，重新校验权限和数据，复用创建和更新的事务内逻辑 |
| models/proposal.py、models/__init__.py、db/proposals_v7.py、db/migrations.py、0007_agent_proposals.py | 定义提议和事件表，保护旧库版本检查及非空表回退 |
| App.vue、AgentView.vue、TaskProposal.vue、api/agent.js、TaskDetailDrawer.vue | 进入任务助手，核对预览、确认、拒绝、取消，显示执行后的真实统计和助手历史来源 |
| test_proposals_mysql.py、test_business_api.py、test_migrations_mysql.py、迁移探针、rag_browser_demo.cjs | 验证权限、数据变化、回滚、契约和浏览器完整流程 |

**流程一 · 创建任务与网络重试。** 在任务助手选择创建任务，填写标题生成提议。后端按当前用户、组织和请求 UUID 去重，推导所属部门，把操作参数、预览和期限绑定到摘要。在页面确认后依次提交 confirm 与 execute。后端锁定组织及提议行，只接受已确认状态。任务、带 agent_create 来源的历史、成功审计、最终任务编号与执行事件一起提交。重复执行读取同一结果编号。页面调用任务详情和任务统计接口显示最新数据。同一标签页刷新后按当前账号和组织恢复最近提议。代码入口为 TaskProposal.vue、agent_proposals.submit/decide 和 tasks.create_in_transaction。

**流程二 · 调整负责人时数据变化。** 提议同时展示当前和目标负责人、所属部门及其影响。执行时重新取得登录身份、任务行和目标员工，检查当前值与预览时的任务版本。负责人、部门、任务状态、权限或归档状态等变化导致重新校验失败时，提议作废并要求重新预览。成功路径复用 tasks.update_in_transaction，任务历史 source 为 agent_assign 或 agent_status，页面标注“助手代为执行”。

**为什么确认和执行是两次请求？** 确认记录是持久化的用户决定。执行请求读取这个决定，校验摘要和到期时间。连接中断后查原编号，executed 可查看结果，confirmed 可以再次执行同一提议。收到 409 时结合最新状态判断是否需要重新预览；修改参数生成替代提议后，旧确认失效。

**为什么事务要包含最终结果？** 如果先提交任务再保存结果，两个步骤之间断线会造成任务存在但客户端以为需要重试。这里在同一个事务内完成，工具写入异常时回滚到保存点并记录失败。真实 MySQL 用例在任务写入后注入审计错误，核实任务状态和历史一起回滚。

**验证结果。** 全量后端 378 项通过，其中普通 318 项、真实 MySQL 60 项。阶段八新增的 10 项数据库用例覆盖未确认、他人确认、篡改、过期、数据与权限变化、替换、拒绝、取消、成功写入、重复执行及事务回滚。前端 40 项通过，生产构建通过。Chrome 在独立库实际完成创建提议、确认、显示新任务和统计、重复执行、核对同名任务仅一条、刷新页面恢复同一已执行提议，也通过既有知识流程。验收账号和业务记录随测试外层事务回滚。浏览器覆盖创建流程，负责人及状态变更通过真实数据库接口测试。后端有既有 Starlette/httpx 弃用提示。

**迁移与回退。** 独立测试库已升级到 0007_agent_proposals，新增 agent_proposals、agent_proposal_events。原业务表无需回填。正式回退仅允许两表为空，目标为 0006_agent_runs。本次因测试账号缺少两表 DROP 权限而在 DDL 之前停止，复查 current 与 head 均为 0007_agent_proposals，missing 为空。开发库未迁移。

**复现及手动验收。** PowerShell 启动、完整回归与浏览器命令见 README 的阶段六启动段和阶段八运行段。可用测试库部门负责人账号生成一份调整负责人提议，确认前从另一窗口修改任务，再回到助手执行，检查页面要求重新预览。新提议确认后可到任务历史核对助手来源。已逐项核实 README 目录树的 89 个路径。

### 阶段八补充验收 · 正式回退与恢复

独立测试库 enterprise_ai_hub_test 的迁移账号已具备两张新表的 DROP、CREATE 权限以及 agent_proposals 的 REFERENCES 权限。回退前 agent_proposals 和 agent_proposal_events 各有 0 条记录。正式回退到 0006_agent_runs 后两表均已移除，重新升级到 0007_agent_proposals 后两表均已恢复。独立执行 status 确认 current 与 head 一致，missing 为空。此前受权限限制的正式回退演练通过。

<a id="stage-9"></a>

## 阶段九 · 系统交付、恢复与实验复现

### 2026-11-23 实施基线

确认方案后，在已有阶段七、八改动上开发。实查开发库为 `0002_identity`，独立测试库为 `0007_agent_proposals`。本阶段没有业务 DDL 或数据回填。普通提交的自动回归与显式启动的真实模型实验使用不同工作流。浏览器回归默认使用固定向量、独立 MySQL 和真实页面。真实模型实验使用本机 Ollama。

### 从运维探针到请求追踪

访问 `/ready` 时，`backend/app/api/health.py` 通过应用的数据库会话读取 Alembic 版本。版本一致才返回 ready。读取失败会返回脱敏的 503。HTTP 中间件 `backend/app/core/observability.py` 在响应头加入本次请求编号，将路由模板、响应耗时、状态码和错误位置写入 JSON 日志。运维可先按路由定位 5xx，再用响应头编号定位单次请求。全程只读。

实测两个库的 `/health` 均为 200。独立库 `/ready` 返回 200，编号 `1b4ad1f6b205440a8c18094e8c307e78`。开发库 `/ready` 返回 503 和“数据库迁移版本未就绪”，编号 `86e4fbe2757a40edb289562090e9109d`。两次响应头与各自日志一致。用开发库复现这项差异时，直接运行只读检查即可。

**为什么健康接口可以成功，部署仍应等待？** 存活探针只需 API 进程能接收 HTTP。旧库同样能建立数据库连接，但缺少 Agent 等模块所需的表。就绪探针多查一次迁移版本，容器可以据此决定何时开始转发业务流量。版本一致后的模型、权限和后台处理链由浏览器回归继续检验。

### 从上传原件到恢复后的引用

演练使用两个新建的临时 MySQL 实例。先在源实例迁移建表，登录后上传固定文本，让 worker 生成向量和片段，再从问答接口取得引用。停止写入后，`backend/scripts/mysql_archive.py` 导出数据库并记录清单。恢复时校验备份哈希、实例标识、目标库名与空库条件，通过后才导入。随后 `backend/scripts/restore_drill.py` 核对表行数、迁移版本和原件字节，使用恢复后的会话下载文档、打开原引用并重新提问。

**为什么还要在恢复后登录、打开来源？** SQL 导入成功只能说明服务器接受了写入。原件能否下载取决于文档、版本、身份和访问权限能否对应。按原引用定位还依赖生效版本、片段及行号。演练重新调用这些接口，可核对用户实际拿到的内容。测试使用固定向量以便比较恢复前后结果；真实检索模型有独立的质量实验。

### 交付入口

| 材料 | 可复核内容 |
| --- | --- |
| [架构、数据与接口](docs/architecture.md) | 新探针、响应头、日志统计、模型用量口径及数据库关系 |
| [部署与恢复手册](docs/deployment.md) | PowerShell 启停、升级、迁移、备份、隔离恢复命令与实际结果 |
| [演示流程](docs/demo.md) | 可重放浏览器入口和人工逐步核对项目 |
| [实验报告](docs/experiments.md)与[原始结果](docs/results/stage-nine.json) | 数据、模型、配置、实验命令、逐例回答与 Agent 操作结果 |

### 本次验收与待验证项

- 后端普通测试 331 项通过（8.88 秒），显式启用的独立 MySQL 测试 60 项通过（11.46 秒）。包括当前库与旧版本就绪检查、未知路由和异常脱敏、代理前缀、模型用量统计与恢复保护。测试仍有一条既有的 Starlette TestClient/httpx 弃用提示。
- 前端 40 项测试通过，Vite 生产构建通过。Chrome 默认固定向量回归与显式 `--real-model` 本机向量回归均通过，覆盖上传、索引、问答、来源、跨组织隔离、任务关联、助手执行和确认重放。未配置生成模型。
- 两个隔离的 MySQL 8.0.41 实例完成实际备份恢复。20 张表共 12 行与清单相符，45 字节的原件与源文件相同。下载和引用接口均返回 200，重新提问与原答案一致。
- 固定 8 题中，关闭检索的摘录器答对 3 题，词法检索和两种切分上限的向量检索均答对 8 题，有依据的 5 题均取得正确引用。6 项 Agent 场景均达到预期。样本和回答器限制、用量及成本口径见实验报告。
- 本机 Windows 和 WSL Ubuntu 均未发现 Docker 命令，Compose 镜像构建和全栈启动等待具备 Docker 的主机验证。GitHub 托管工作流尚未触发。开发库本次只读检查，仍为 `0002_identity`。

**需要亲自核对哪些环节？** 在目标 Docker 主机按部署手册完成启动、HTTPS 登录与上传，核对实际域名、证书和模型网络连通性。项目推送并启用 Actions 后查看容器及普通回归作业，按需手动触发质量工作流并下载逐题结果。若采用收费生成模型，使用对应模型和实际单价另做实测。
