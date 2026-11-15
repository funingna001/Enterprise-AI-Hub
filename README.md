# Enterprise AI Hub

企业智能任务与知识协作平台，用于本科毕业设计、AI 应用工程求职作品和长期技术积累。

项目方向是企业任务管理、RAG 企业知识库和 AI Agent 任务执行。采用模块化单体架构，逐步完成可测试的业务闭环。

## 当前进度

- Day 1 第 1 阶段已完成：FastAPI 健康接口、环境配置、自动测试和后端启动说明。
- 第 2 阶段已完成：Vue 3 + Vite + Element Plus 首页、跨域配置及前后端真实联通。
- 第 3 阶段已实现，等待验收：干净环境复现、完善 Windows 文档、本地 Git 初始化及忽略规则检查。

当前没有登录、业务数据库连接、业务表、演示员工、RAG 或 Agent。`GET /health` 仅表示应用可以响应 HTTP 请求，不表示 MySQL、模型服务或其他依赖健康。`APP_ENV` 当前用于标记运行环境，不会自动启用认证或其他安全能力。

## 技术与边界

- 后端：Python、FastAPI、Pydantic、Pydantic Settings。
- 测试：pytest、HTTPX、FastAPI TestClient。
- 后续数据库：MySQL、SQLAlchemy。
- 前端：Vue 3、Vite、Element Plus；使用原生 `fetch`，只通过 API 访问后端。
- 后续 AI：RAG 与 Agent 通过清晰接口扩展；Agent 通过受控工具调用业务服务，不直接执行任意 SQL。

后续业务遵循 API → Service → Model / DB 的调用关系。健康接口没有业务流程和数据库操作，因此本阶段不增加 Service、Model、DB 的空实现。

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
│   │   ├── core/config.py     # 读取环境变量及项目根 .env
│   │   └── schemas/health.py  # 声明响应数据结构
│   ├── tests/
│   │   ├── test_health.py
│   │   ├── test_config.py
│   │   └── test_cors.py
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
        ├── App.vue            # 服务状态页与交互
        ├── style.css
        └── api/health.js      # 健康请求、超时及响应校验
```

Python 包目录包含 `__init__.py`。后续需要实际业务时再增加 `services/`、`models/`、`db/`。`frontend/node_modules/` 和 `frontend/dist/` 是本地产物，已被忽略。

## 新机器使用前的准备

| 工具 | 本阶段实际验证版本 | 检查方式 |
| --- | --- | --- |
| Python | 3.12.0 | 使用选定解释器的完整路径执行 `--version` |
| Node.js | 24.21.0 | `node --version` |
| npm | 11.19.0 | `npm.cmd --version` |
| Git | 2.55.0.windows.3 | `git --version` |

当前健康检查无需 MySQL 账号或业务库；MySQL 将在后续业务阶段接入。安装依赖需要访问 PyPI 和 npm registry。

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

真实 `.env` 被 `.gitignore` 忽略，示例文件仅提供非敏感默认值。未来数据库密码和模型密钥通过环境变量配置，不提交到仓库。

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

当前 11 项测试覆盖健康接口响应、配置优先级、允许和未知来源的跨域响应、预检请求及来源配置覆盖。配置测试使用临时文件，不修改真实 `.env`。

## Windows 11 前端启动与联通验收

本机已验证 Node.js 24.21.0、npm 11.19.0。前端使用 Vue 3.5.45、Vite 8.3.8、Element Plus 2.14.8，直接依赖固定版本，间接依赖由 `package-lock.json` 锁定。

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

保持后端窗口运行，在另一个 PowerShell 窗口进入项目根目录并启动前端：

```powershell
Set-Location -LiteralPath 'D:\bianchengxiangmu\python\Enterprise AI Hub'
npm.cmd --prefix frontend run dev
```

浏览器访问 [前端首页](http://127.0.0.1:5173/)。Vite 固定监听 `127.0.0.1:5173`，端口被占用时明确报错，不会悄悄换到其他端口。两个服务均按 `Ctrl+C` 停止。

后端通过 `CORSMiddleware` 精确允许 `http://localhost:5173` 和 `http://127.0.0.1:5173`，当前只开放 GET、不启用凭证。前端直接请求后端，没有通过开发代理绕过跨域检查。如果更改前端端口，需要同时修改 Vite 配置和根 `.env` 的 `CORS_ORIGINS`，再重启两个服务。

### 4. 手动验收

1. 两个服务运行时打开首页，应自动显示“后端服务已连接”和服务标识 `enterprise-ai-hub`。
2. 点击“重新检查”，应刷新检查时间；请求期间按钮显示“检查中”。
3. 停止后端后点击“重新检查”，应显示连接失败提示，并清除上次成功的服务标识。
4. 重启后端后点击“重新检查”，应恢复正常；如果请求一直没有响应，5 秒后显示超时提示。

只打开前端而没有启动后端时，错误提示是预期行为。前端构建成功也不能代替真实接口联通验收。

### 5. 构建检查

```powershell
npm.cmd --prefix frontend run build
```

成功后输出到 `frontend/dist/`。本阶段不部署网站。

## 本地 Git 状态与检查

本地仓库已初始化，当前分支为 `main`，尚无提交或远程仓库。源文件在 `git status` 中显示 `??`，表示尚未跟踪，是当前阶段的预期状态。Git 初始化与创建提交是两个独立操作。

在项目根目录检查：

```powershell
git status --short --branch
git check-ignore -v .env frontend/.env backend/.venv/pyvenv.cfg frontend/node_modules/vue/package.json frontend/dist/index.html
git check-attr text eol -- README.md backend/app/main.py frontend/src/App.vue
```

`.gitignore` 忽略真实 `.env` 及其变体、虚拟环境、缓存、前端依赖和构建产物，并保留两个 `.env.example`。被忽略的文件仍保存在本地磁盘上。`.gitattributes` 统一文本换行为 LF，减少跨平台的换行差异。

本阶段只初始化本地仓库，没有执行暂存、提交或推送。首次提交可在 Day 1 验收后单独进行。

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

## 各阶段应理解的 Python 知识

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

参考：[FastAPI 跨域说明](https://fastapi.tiangolo.com/tutorial/cors/)、[Vite 入门](https://vite.dev/guide/)、[Element Plus 使用指南](https://element-plus.org/en-US/guide/quickstart.html)。

每阶段完成后先验收，再推进下一阶段。
