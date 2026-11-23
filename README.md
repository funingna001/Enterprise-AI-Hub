# Enterprise AI Hub

企业智能任务与知识协作平台，用于本科毕业设计、AI 应用工程求职作品和长期技术积累。

项目方向是企业任务管理、RAG 企业知识库和 AI Agent 任务执行。采用模块化单体架构，逐步完成可测试的业务闭环。

## 当前进度

阶段九增加自动回归、Compose 部署配置、API 请求追踪、备份恢复演练及固定数据实验。数据库结构继续使用 `0007_agent_proposals`。从 [架构、数据模型与接口](docs/architecture.md)、[部署与恢复](docs/deployment.md)、[演示流程](docs/demo.md) 和 [实验报告](docs/experiments.md) 可直接进入相应交付材料。本机验收记录与环境限制见 [阶段九笔记](LEARNING_NOTES.md#stage-9)。

前六天和后续阶段一至六的开发流程、验收记录及学习问答见[开发记录与学习问答](LEARNING_NOTES.md)。阶段六已提供权限限定的知识检索、摘录回答、可定位引用和任务知识关联，并在独立测试库完成本机模型评测及 Chrome 验收。

阶段九从仓库根目录分别运行以下 PowerShell 命令。真实 MySQL 回归需要已迁移的独立测试库。浏览器命令需要先构建前端并安装 Chrome。容器启动与恢复演练的前置配置见[部署手册](docs/deployment.md)。

```powershell
& '.\backend\.venv\Scripts\python.exe' -X utf8 -m pytest backend/tests -m 'not mysql' -q
$env:EAH_RUN_MYSQL_TESTS = '1'
try {
    & '.\backend\.venv\Scripts\python.exe' -X utf8 -m pytest backend/tests -m mysql -q
} finally { Remove-Item Env:EAH_RUN_MYSQL_TESTS }
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
Push-Location backend
try {
    & '.\.venv\Scripts\python.exe' -X utf8 -m scripts.rag_browser_demo
} finally { Pop-Location }
```

当前提供组织内任务、目录、账号与操作审计 API，以及 MySQL 检查、迁移和演示数据工具。Day 2 的固定演示业务记录包含 2 个部门、2 名员工和 3 个任务。登录账号需独立创建。RAG 默认使用摘录式回答，可配置生成模型选取原文依据。阶段八任务助手支持确认后创建任务、调整负责人和修改状态。阶段七提供只读查询，支持待办查询、可见任务统计及任务关联资料摘录。`GET /health` 仅表示应用可以响应 HTTP 请求，不表示 MySQL、模型服务或其他依赖健康。`APP_ENV=production` 会启用 HTTPS 专用会话 Cookie。

## 技术与边界

数据库命令已在后续阶段二调整：新环境建表统一使用 `scripts.migrate`；旧 `scripts.db init --apply` 会拒绝执行，只保留 `init --dry-run` 结构检查。真实数据库测试只使用独立 `TEST_DB_*` 配置和账号，不再连接开发库。Day 开发记录及后续阶段一中的命令和测试结果按当时环境保留。当前数据库和登录操作见[后续阶段三](LEARNING_NOTES.md#stage-3)。

- 后端：Python、FastAPI、Pydantic、Pydantic Settings。
- 测试：pytest、HTTPX、FastAPI TestClient。
- 数据库：MySQL、SQLAlchemy、PyMySQL；ORM 模型映射组织、部门、员工、任务、账号、会话和审计记录。
- 前端：Vue 3、Vite、Element Plus；使用原生 `fetch`，只通过 API 访问后端。
- 后续 AI：RAG 与 Agent 通过清晰接口扩展；Agent 通过受控工具调用业务服务，不直接执行任意 SQL。

后续业务遵循 API → Service → Model / DB 的调用关系。当前已有实际 Model / DB 模块，业务 API 和 Service 随后续业务逐步增加；初始化通过显式 CLI 执行，应用启动不会自动建表。

## 当前目录

以下列出截至阶段九的主要目录和入口。

```text
Enterprise AI Hub/
├── README.md
├── LEARNING_NOTES.md              # 开发记录、验收流程与学习问答
├── .env.example                   # 后端配置示例
├── .gitattributes
├── .gitignore
├── .github/
│   ├── actions/test-mysql/action.yml  # 临时 MySQL 与迁移
│   └── workflows/
│       ├── ci.yml                 # 普通、数据库、浏览器和容器回归
│       └── model-quality.yml      # 手动运行真实模型实验
├── compose.yaml                   # web、API、worker 与 MySQL
├── deploy/
│   ├── .env.example               # Compose 变量示例
│   └── backend.env.example        # 后端模型配置示例
├── docs/
│   ├── architecture.md            # 架构、模型、接口与诊断
│   ├── deployment.md              # 安装、升级与恢复
│   ├── demo.md                    # 自动和人工演示
│   ├── experiments.md             # 固定集、方法和实测结果
│   └── results/stage-nine.json    # 配置、逐例响应及统计
├── backend/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── app/
│   │   ├── main.py                # FastAPI 应用入口
│   │   ├── api/                   # 健康、组织、任务、身份与文档接口
│   │   │   ├── health.py          # 存活与数据库就绪检查
│   │   │   ├── agent_proposals.py # 提议、确认与执行接口
│   │   │   ├── agent.py           # 执行提交、状态读取与取消
│   │   │   ├── documents.py       # 上传、版本与访问范围等文档操作
│   │   │   └── rag.py             # 提问、定位来源与任务文档关联
│   │   ├── schemas/               # 接口请求与响应结构
│   │   │   ├── health.py          # 存活和就绪响应
│   │   │   ├── agent_proposal.py  # 三类意图和提议契约
│   │   │   ├── agent.py           # 助手参数与执行响应契约
│   │   │   └── rag.py             # 问题、回答与引用字段
│   │   ├── services/
│   │   │   ├── agent.py           # 有界计划、执行与状态管理
│   │   │   ├── agent_proposals.py # 预览、执行校验和事务
│   │   │   ├── agent_tools.py     # 受控业务工具
│   │   │   ├── task_history.py    # 任务变更历史
│   │   │   ├── authorization.py   # 权限检查
│   │   │   ├── documents.py       # 文档与版本管理
│   │   │   ├── document_worker.py # 后台处理文档版本
│   │   │   ├── document_index.py  # 文档索引逻辑
│   │   │   ├── rag.py             # 请求去重与模型调用事务边界
│   │   │   ├── rag_retrieval.py   # 权限检索、排序与摘录
│   │   │   ├── rag_chat.py        # 模型原文引用校验
│   │   │   └── task_documents.py  # 任务知识关联
│   │   ├── models/                # 组织业务、文档、关联和问答请求的 ORM 模型
│   │   │   ├── proposal.py        # 提议与事件模型
│   │   │   ├── agent.py           # 执行与步骤记录
│   │   │   └── rag.py             # 任务文档关联与问答请求记录
│   │   ├── core/                  # 配置与安全相关函数
│   │   │   └── observability.py   # 请求编号、脱敏日志及错误位置
│   │   └── db/                    # 数据库会话、结构检查、迁移与演示数据
│   │       ├── proposals_v7.py    # 阶段八新增表定义
│   │       ├── agent_v6.py        # 阶段七新增表定义
│   │       └── rag_v5.py          # 阶段六新增表的结构定义
│   ├── alembic.ini
│   ├── migrations/versions/       # 0001 业务表至 0007 助手提议
│   │   ├── 0007_agent_proposals.py # 提议表迁移与保护回退
│   │   ├── 0006_agent_runs.py     # 阶段七升级与受保护回退
│   │   └── 0005_rag.py            # 创建阶段六表及受保护的回退
│   ├── scripts/
│   │   ├── operations.py          # HTTP 日志与数据库统计
│   │   ├── mysql_archive.py       # 备份清单与受保护恢复
│   │   ├── restore_drill.py       # 两个临时实例恢复演练
│   │   ├── evaluate_suite.py      # 分因素运行实验
│   │   ├── evaluate_agent.py      # 固定 Agent 操作场景
│   │   ├── stage9_cases.json      # 固定文档与问题集
│   │   ├── accounts.py            # 账号管理命令
│   │   ├── db.py                  # 数据库检查与演示数据命令
│   │   ├── migrate.py             # 数据库迁移入口
│   │   ├── document_worker.py     # 启动文档后台处理进程
│   │   ├── evaluate_rag.py        # 真实模型与独立测试库质量评测
│   │   ├── rag_cases.json         # 固定问题、参考答案和预期来源
│   │   ├── rag_browser_demo.py    # Chrome 全流程演示入口
│   │   ├── rag_browser_demo.cjs   # Playwright 页面操作
│   │   └── query_examples.py
│   ├── tests/                     # 后端业务、迁移及独立 MySQL 测试
│   │   ├── test_operations.py     # 就绪、请求追踪及日志汇总
│   │   ├── test_mysql_archive.py  # 备份恢复保护
│   │   ├── test_agent.py          # 参数与工具边界
│   │   ├── test_proposals_mysql.py # 提议权限、重放与回滚
│   │   ├── test_agent_mysql.py    # 真实库执行、隔离、失败与取消
│   │   ├── test_rag.py            # 检索、引用与模型服务契约
│   │   └── test_rag_mysql.py      # 真实数据库中的问答与权限校验
│   ├── pytest.ini
│   ├── requirements.txt
│   └── requirements-dev.txt
└── frontend/
    ├── Dockerfile
    ├── .dockerignore
    ├── nginx.conf                 # 同源 API 代理
    ├── .env.example
    ├── index.html
    ├── package.json
    ├── package-lock.json
    ├── vite.config.js
    ├── tests/                     # API 客户端、任务协作、到期日与知识文档测试
    │   ├── agent.test.js          # 执行请求编号与取消接口
    │   └── rag.test.js            # 问答、来源及任务关联请求
    └── src/
        ├── main.js
        ├── App.vue                # 导航与页面容器
        ├── style.css
        ├── api/                   # 统一请求及各资源 API
        │   ├── agent.js           # 助手统一 API
        │   ├── documents.js       # 页面调用文档接口的入口
        │   └── rag.js             # 问答、来源及关联接口
        ├── constants/tasks.js
        ├── components/            # 表单、任务详情与知识问答组件
        │   ├── TaskProposal.vue       # 预览、决定与结果核对
        │   ├── KnowledgeQuestion.vue  # 提问、展示回答和打开来源
        │   ├── TaskDetailDrawer.vue   # 任务详情抽屉
        │   └── TaskKnowledge.vue      # 关联文档与任务内问答
        └── views/                 # 登录、账号、审计、任务、部门、员工和服务状态等页面
            ├── AgentView.vue     # 查询与写操作提议页面
            └── DocumentsView.vue  # 知识文档页面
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

<a id="windows-setup"></a>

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
& '.\backend\.venv\Scripts\python.exe' -m uvicorn app.main:app --app-dir backend --reload --reload-dir backend/app --host 127.0.0.1 --port 8000 --no-access-log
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

默认执行普通测试。真实 MySQL 测试需要独立的 `TEST_DB_*` 配置、已升级的测试库及显式启用标志，具体命令见[后续阶段三的 Windows PowerShell 运行说明](LEARNING_NOTES.md#stage-3-run)。

## 本地 Git 状态与检查

当前分支为 `main`，已有 Git 提交并连接到远程 `origin`。日常修改前先检查工作区。`M` 表示已跟踪文件有修改，`??` 表示新增文件尚未跟踪。

在项目根目录检查：

```powershell
git status --short --branch
git check-ignore -v .env frontend/.env backend/.venv/pyvenv.cfg frontend/node_modules/vue/package.json frontend/dist/index.html
git check-attr text eol -- README.md backend/app/main.py frontend/src/App.vue
```

`.gitignore` 忽略真实 `.env` 及其变体、虚拟环境、缓存、前端依赖和构建产物，并保留两个 `.env.example`。被忽略的文件仍保存在本地磁盘上。`.gitattributes` 统一文本换行为 LF，减少跨平台的换行差异。

## 阶段六运行与配置

阶段六引入 `0005_rag`，阶段九验收使用 `0007_agent_proposals`。开发库迁移需要另外确认目标和授权。启动 API 前，对实际使用的库先执行只读 status。上传处理和提问必须使用同一个数据库和 Embedding 模型。

默认检索在 MySQL 中先筛选当前账号可访问的生效版本，再逐批读取向量并计算余弦相似度。首版适用于小规模知识库，计算量随可见片段数增长。问题最多 1000 字符，`RAG_TOP_K=5`、`RAG_CONTEXT_CHARS=4000`、`RAG_MIN_SCORE=0.55` 控制候选数量、总上下文字符数和最低相似度。摘录回答还要求问题词与原句有足够重合，同义改写和多段综合能力需要继续用业务评测集核对。

本机验收使用 `qwen3-embedding:0.6b`、1024 维及 `http://127.0.0.1:11434/v1/embeddings`。这些参数通过后端 `.env` 的 `EMBEDDING_*` 配置读取。模型服务需持续运行。配置索引时使用的模型应与查询一致，修改模型后需重新上传版本并完成处理。

默认回答使用 `extract-v1`，从检索片段选取完整原句。可同时配置 `RAG_CHAT_URL`（完整的 OpenAI 兼容 chat/completions 地址）和 `RAG_CHAT_MODEL`，按需设置 `RAG_CHAT_KEY`、`RAG_CHAT_TIMEOUT`。生成模型只返回来源编号和原文摘录，后端校验引用属于此次检索、逐字存在且来源当前仍可读。未配置生成模型时可以运行完整演示。真实生成服务尚未联调。

从项目根目录运行回归与质量评测，质量评测会创建专用测试组织和文档，并在结束时回滚数据。

```powershell
Push-Location backend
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
Push-Location backend
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.evaluate_rag
Pop-Location
```

手动页面验收时，三个 PowerShell 窗口从项目根目录分别运行 API、worker 和前端；另需保证 MySQL 与本机 Ollama 服务可用。下面 API 和 worker 明确连接独立测试库，账号使用该测试库中已有的验收账号。

```powershell
# 窗口一
Push-Location backend
& '.\.venv\Scripts\python.exe' -X utf8 -c "import uvicorn; from app.main import app; from app.db.testing import create_test_database_engine; from app.db.session import create_session_factory; db=app.state.database; db.engine=create_test_database_engine(); db.factory=create_session_factory(db.engine); uvicorn.run(app,host='127.0.0.1',port=8000,access_log=False)"
Pop-Location

# 窗口二
Push-Location backend
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.document_worker --target test
Pop-Location

# 窗口三
npm.cmd --prefix frontend run dev
```

打开前端后，在知识文档页上传制度，处理完成后提问并打开来源。任务详情可关联当前可见文档，再查询关联知识。文档范围收紧、生效版本切换、解除关联或删除后，后续提问会重新筛选；旧答案打开来源也会重新校验。浏览器已经展示的文本会一直保留到刷新或下一次提问。

浏览器回归使用前端锁文件中的 Playwright。浏览器选择、模型开关和完整命令见[演示流程](docs/demo.md)。

## 阶段七运行

阶段七采用后端固定计划，最多三步、三次工具调用、90 秒执行期限。工具包含任务查询（待办列表或任务详情）、任务统计和知识检索。知识检索沿用 Embedding，固定使用摘录回答，最多五个片段和四千字符。任务编号使用页面单独字段。首版按受支持意图匹配问题，复杂自然语言计划仍待扩展。

API 进程通过 BackgroundTasks 执行，页面每秒读取进度。取消立即记录状态，在途模型请求返回后丢弃结果。进程中断的执行在后续读取时按期限标为超时，可使用新编号重试。当前结果读取会按最新权限和业务数据重建任务列表、统计及引用。

新增 POST /agent/runs、GET /agent/runs/{id}、POST /agent/runs/{id}/cancel。运行前数据库需升级至 0006_agent_runs。开发库目前为 0002_identity，升级需明确目标和授权。独立测试库升级命令如下。

```powershell
Push-Location backend
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test plan
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test upgrade --apply
$env:EAH_RUN_MYSQL_TESTS = '1'
& '.\.venv\Scripts\python.exe' -X utf8 -m pytest tests -q
Remove-Item Env:EAH_RUN_MYSQL_TESTS
Pop-Location
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

启动沿用上文明确连接测试库的 API、worker 和前端命令。助手运行于 API 进程，文档索引仍由 worker 完成。浏览器演示沿用 scripts.rag_browser_demo，新增助手任务统计检查。正式迁移新增 agent_runs 和 agent_steps，旧表无需回填。有执行记录时拒绝回退，空表回退目标为 0005_rag，需两张表 DROP 权限，重新升级需要 CREATE 与 agent_runs REFERENCES 权限。

## 阶段八运行

独立测试库使用 0007_agent_proposals。按上文阶段六 Windows 三窗口命令启动绑定 TEST_DB_* 的 API、文档 worker 和前端。任务变更只需要 API、MySQL 和前端；文档索引仍需要 worker 和 Embedding 服务。任务助手页选择写操作并生成提议，预览五分钟内有效。确认执行后页面重新读取任务及当前可见任务统计。刷新同一标签页可按执行账号恢复最近提议。

接口入口为 POST /agent/proposals、GET /agent/proposals/{id}，以及向 /agent/proposals/{id}/{action} 提交 confirm、reject、cancel 或 execute。发生网络中断先 GET 核对，executed 读取原结果，confirmed 可重复提交同一编号执行，expired、invalidated、failed 需重新预览。提议和历史事件保存在独立新表，回退到 0006_agent_runs 需要两表为空并具备表级 DROP 权限。

从项目根目录复现验收：

```powershell
Push-Location backend
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test status
$env:EAH_RUN_MYSQL_TESTS = '1'
& '.\.venv\Scripts\python.exe' -X utf8 -m pytest tests -q
Remove-Item Env:EAH_RUN_MYSQL_TESTS
Pop-Location
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
Push-Location backend
& '.\.venv\Scripts\python.exe' -X utf8 -m scripts.rag_browser_demo
Pop-Location
```
