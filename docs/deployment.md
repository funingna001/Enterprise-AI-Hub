# 阶段九部署与恢复手册

以下 PowerShell 命令在项目根目录运行。容器方案使用 Docker Engine、Compose v2、MySQL 8.0 和 Linux 容器。备份工具在操作机上使用 Python 3.11+。应用代码仍是同一个 FastAPI 单体，文档索引由独立 worker 处理。

| 组件 | 连接与持久化 |
| --- | --- |
| web | Nginx 提供 Vite 构建产物，将同源 `/api/` 请求转到 api。默认只发布到主机回环地址的 8080 端口。变更前端需要重新构建镜像。 |
| api | 内部 8000 端口提供 FastAPI、后台只读助手和提议事务。容器重建后从 MySQL 加载会话和业务状态。 |
| worker | 运行 `scripts.document_worker`，复用后端镜像，从数据库领取待处理版本。中断的版本在租约到期后可再次领取。 |
| db | MySQL 使用项目专属命名卷 `mysql_data`。组织、会话、提议、原文、片段、向量和迁移版本均在此卷。文件原件位于 `document_versions.original`，其校验值和字节数与文件一起备份。 |
| 模型 | API 和 worker 从后端环境读取相同的 Embedding 地址、模型名与维度。模型权重由端点提供方保存，恢复数据库后须准备相同模型。可选生成端点按需配置。 |

## 首次启动

1. 为这次部署单独准备两个配置文件。用受限目录保存配置，选择两组独立随机数据库密码，替换空值。密码含 `$` 等字符时在 Compose 的环境文件中用单引号包住值。

   ```powershell
   if (!(Test-Path -LiteralPath deploy/.env)) { Copy-Item deploy/.env.example deploy/.env }
   if (!(Test-Path -LiteralPath deploy/.env.backend)) { Copy-Item deploy/backend.env.example deploy/.env.backend }
   notepad deploy/.env
   notepad deploy/.env.backend
   ```

2. 在 `deploy/.env` 设置 `EAH_DB_PASSWORD` 和 `EAH_DB_ROOT_PASSWORD`。默认库名为 `hub_deploy_dev`，来自项目迁移入口对 `--target dev` 的命名要求。全新实例使用该名称，与主机开发库分属不同服务器和卷。MySQL 官方入口在首次初始化时创建库及专属账号，已有卷的密码轮换须先在 MySQL 内由管理员执行。只有数据库容器接收 root 密码。

3. 生产设 `EAH_APP_ENV=production`，由已有的 HTTPS 入口转发到 `127.0.0.1:8080`，这样登录会话使用 Secure Cookie。仅在本机回环 HTTP 演示时可设为 `development`。在 `deploy/.env.backend` 填写需要的 Embedding 和生成服务配置。Windows Docker Desktop 中，`host.docker.internal` 可用于访问主机；模型服务的监听地址和防火墙需允许来自容器的访问。模型密钥只注入 API 和 worker。镜像构建上下文使用各自的文件白名单。

4. 校验配置、构建后端与前端，启动新库，再单独执行迁移。每条命令仅在前一步成功后执行。PowerShell 的 `$dc` 保存 Compose 参数，新终端需重新设置。

   ```powershell
   $dc = @('compose', '--env-file', 'deploy/.env')
   docker @dc config --quiet
   docker @dc build api web
   docker @dc up -d --wait db
   docker @dc run --rm api python -m scripts.migrate --target dev plan
   docker @dc run --rm api python -m scripts.migrate --target dev upgrade --apply
   docker @dc run --rm api python -m scripts.migrate --target dev status
   docker @dc up -d --wait
   docker @dc ps
   ```

5. 在新组织中交互创建管理员，按提示输入密码。已有管理员时使用原账号。

   ```powershell
   docker @dc exec api python -m scripts.accounts --target dev --organization demo --new-organization-name '演示组织' --username demo_admin --apply
   Invoke-RestMethod http://127.0.0.1:8080/api/health
   Invoke-RestMethod http://127.0.0.1:8080/api/ready
   ```

   从演示的回环地址或生产 HTTPS 域名进入首页。`/api/docs` 展示 Swagger，`/api/openapi.json` 提供接口描述。OpenAPI 的服务器前缀为 `/api`。存活返回 200 表示 API 可以响应；就绪探针还要求该实例能访问数据库，且当前迁移与应用一致。文件索引和模型质量需通过上传、处理及提问单独验收。

## 停止、再启动与升级

```powershell
docker @dc stop
docker @dc up -d --wait
```

容器使用 Compose 项目名确定卷名。日常停止保留卷；在部署记录保存项目名、镜像版本及数据库迁移版本。升级前先暂停写入、做备份并验证其可恢复性，记录上个发布版本所用镜像 ID 和部署文件。下面的升级命令使用同一项目名及持久卷。新的 `EAH_RELEASE` 用于标记新构建的 API、worker 和前端镜像。

```powershell
docker @dc images
docker @dc stop web api worker
# 执行下节备份，到“备份失败”检查为止。升级期间跳过日常备份末尾的启动命令，
# 保持应用停写，切换到待发布代码并更新 deploy/.env 的 EAH_RELEASE。
docker @dc build api web
docker @dc run --rm api python -m scripts.migrate --target dev plan
docker @dc run --rm api python -m scripts.migrate --target dev upgrade --apply
docker @dc run --rm api python -m scripts.migrate --target dev status
docker @dc up -d --wait --force-recreate --no-deps api
docker @dc up -d --wait --force-recreate --no-deps worker web
docker @dc ps
Invoke-RestMethod http://127.0.0.1:8080/api/ready
```

迁移失败时保持写入暂停，查看 `status` 和 `plan`。MySQL 的 DDL 可能已部分生效。阶段九沿用 `0007_agent_proposals`；升级前后数据契约相同时，可切回记录的旧代码和镜像标签，重新创建应用容器。需回到旧数据快照时，应在单独实例恢复，验收后由运维切换服务连接。

## 备份与隔离恢复

在所有业务写入、后台任务、独立脚本及 DDL 停止后执行备份。工具用 `mysqldump --single-transaction --hex-blob` 导出该库，生成 SQL 文件和清单。清单含源实例 UUID、版本、表行数、SQL 哈希及按版本核对的原件摘要。备份含账号哈希、会话与文档正文，应限制目录访问、加密保存，并将完整目录复制到独立故障域。目标目录必须是新目录；失败后在另一个新目录重试。仅接收来自可信保管链的备份。

```powershell
$dc = @('compose', '--env-file', 'deploy/.env')
$dbName = 'hub_deploy_dev' # 与实际 deploy/.env 一致
$archive = Join-Path $env:LOCALAPPDATA ('EAH-backups\' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
docker @dc stop web api worker
$dbContainer = docker @dc ps -q db
& '.\backend\.venv\Scripts\python.exe' backend/scripts/mysql_archive.py backup --container $dbContainer --database $dbName --directory $archive
if ($LASTEXITCODE -ne 0) { throw '备份失败，请检查源库与备份目录。' }
# 仅日常备份后恢复服务。升级时保持停写，返回升级步骤，待迁移和 status 成功后再启动。
docker @dc up -d --wait
```

恢复须使用全新项目与独立卷。只启动该项目的数据库，不发布网络端口。创建 `deploy/.env.restore`，内容沿用 `deploy/.env.example`，将 `EAH_DB_NAME` 设为 `hub_drill_restore_test` 并为此实例设置新的两组随机密码。使用从未使用过的项目名。管理员负责确保目标账号只获得此新库的权限。

```powershell
if (!(Test-Path -LiteralPath deploy/.env.restore)) { Copy-Item deploy/.env.example deploy/.env.restore }
notepad deploy/.env.restore
$restoreProject = 'eah-drill-' + (Get-Date -Format 'yyyyMMddHHmmss')
$drill = @('compose', '-p', $restoreProject, '--env-file', 'deploy/.env.restore')
docker @drill up -d --wait db
$targetContainer = docker @drill ps -q db
& '.\backend\.venv\Scripts\python.exe' backend/scripts/mysql_archive.py restore --container $targetContainer --database hub_drill_restore_test --directory $archive
if ($LASTEXITCODE -ne 0) { throw '保留演练卷用于排查，下一次恢复使用新目标。' }
docker @drill stop db
```

恢复前检查 SQL 摘要、实际数据库名、目标实例 UUID 和空库状态。目标名须以 `_restore_test` 结尾。恢复后再次比较全部表行数、迁移版本、每份原件的实际 SHA-256 和长度。专用机器使用原生 MySQL 客户端时可将 `--container <id>` 替换为 `--defaults-file <private-client.cnf>`；该私有文件用 `[client]` 段配置主机、端口、用户、密码和 `protocol=TCP`。

## 本次隔离演练实录

2026-11-23 在 Windows 本机用原生 MySQL Community Server 8.0.41 执行以下命令。依赖包括后端开发环境以及位于 PATH 的 `mysqld`、`mysqldump`、`mysql`、`mysqladmin`。脚本在两个新建的临时数据目录中顺序启动实例，绑定随机回环端口，并在接受连接前设置临时密码。

```powershell
Push-Location backend
try { & '.\.venv\Scripts\python.exe' -X utf8 -m scripts.restore_drill } finally { Pop-Location }
```

源库从空库升级，随后通过真实接口登录、上传 45 字节 UTF-8 文件、运行 worker 并提问一次。演练的向量提供器返回固定向量，以便稳定验证检索和恢复。整个演练未连接现有开发库或测试库。

| 检查 | 实测结果 |
| --- | --- |
| 备份 / 恢复 | 500 ms / 657 ms，按备份与恢复函数计时 |
| 版本与行数 | `0007_agent_proposals`，20 张表、12 行，各表行数与清单一致 |
| 下载原件 | HTTP 200，45 字节，与上传字节逐一相同 |
| 原件 SHA-256 | `7f8c4381fc28a77a82f3f4ab46855caefeb83969c1f6e9046df10983ae321460` |
| 原引用及重新检索 | 重新登录后打开备份前保存的引用，HTTP 200，片段正文一致。用新问题编号提问，返回相同答案与引用。 |

本机未安装 Docker CLI。以上实录覆盖原生 MySQL 备份恢复、应用下载和检索路径。容器镜像构建、Nginx 转发、Compose 启停及 HTTPS 接入仍需在有 Docker 的主机执行。

## 故障排查

| 现象 | 检查方法 |
| --- | --- |
| web 未启动、就绪为 503 | `docker @dc ps -a`、`docker @dc logs --tail 100 db api`，再用 `docker @dc run --rm api python -m scripts.migrate --target dev status` 核对当前库和脚本版本。 |
| 登录后回到登录页 | 核对页面使用的 HTTPS 地址、生产 Cookie 的 Secure 属性，确保 API 实际通过同源的 `/api/` 调用。 |
| 文档一直处理中或失败 | `docker @dc logs --tail 100 worker`，核对文档版本状态、错误信息，以及容器视角的模型端点、模型名称和维度。修正后在页面重试失败版本。 |
| 请求失败、响应慢 | 在响应头复制 `X-Request-ID`，用 `docker @dc logs --since 30m api | Select-String -SimpleMatch $requestId` 查看该次请求的模板路径、状态和耗时。 |
| 密码变更后认证失败 | 确认容器实际使用的命名卷。MySQL 首次初始化变量只在空数据目录生效，管理员调整账户密码后同步运行环境并重新创建应用容器。 |
| 文件或向量恢复后不可用 | 比较清单、文件下载内容和引用，再核对该用户当前组织、文档范围、生效版本以及现用 Embedding 模型、维度。 |
