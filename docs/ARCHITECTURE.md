# 系统架构与模块边界

## 模块与调用关系

后端与前端位于 backend 和 frontend，独立的检索、工具运行与评测包位于 packages/。每个包有独立的测试与 CLI。Hub 的适配器连接包接口与既有服务。实际目录以 README 为准。

| 模块 | 输入与输出 | 数据与职责 |
|---|---|---|
| Hub | 接受带会话的业务请求，返回可见结果或待确认提议 | 用户、组织、任务、项目、文档生效版本、权限、业务事务与审计 |
| DeepRAG | 输入问题、受限语料及策略，输出排序片段、引用坐标、回答或依据不足 | 分块、检索与证据选择。独立演示读取本地语料，集成时由 Hub 提供受限候选。 |
| AgentCore | 输入目标、允许的工具与预算，输出步骤、结果、终止原因 | 模型调用、工具参数校验、运行状态与事件。由宿主注入工具和存储。 |
| AgentEval | 输入固定数据、目标适配器与评分方法，输出逐例记录与汇总 | 可分别调用两个引擎的包接口和 Hub HTTP API，生产模块无需依赖评测代码。 |

**知识问答。** Hub 验证会话与任务范围，适配器在排序前筛选可见且生效的片段。DeepRAG 返回证据坐标；Hub 返回回答和打开引用时重新检查版本与权限。

**受控写入。** 模型提出工具及参数，AgentCore 校验并调用 Hub 提议接口。用户确认后，Hub 锁定提议、重新核对业务状态与权限，在同一事务内保存任务变化、历史、审计和提议结果。运行轨迹关联结果编号。

## 1.0 阶段九架构、数据模型与接口

## 一次请求经过哪些进程

浏览器加载 Vue 静态资源，通过统一 API 客户端携带会话 Cookie，写请求同时携带 CSRF 令牌。容器部署时前端代理将请求转发至 FastAPI。API 路由负责认证、参数与响应契约，Service 负责权限、事务和业务判断，SQLAlchemy 访问 MySQL。API 进程内的后台任务处理只读 Agent 执行，独立 worker 轮询数据库处理文档。两个进程共用数据库和模型配置。

| 数据关系 | 写入时机及读取约束 |
| --- | --- |
| organizations、departments、employees、user_accounts、login_sessions | 账号关联组织，可绑定员工。后端从会话恢复身份，按当前角色、部门和组织筛选任务与资料。 |
| tasks、task_comments、task_history、audit_logs | 任务归属组织，可关联部门和负责人。变更、历史和成功审计随同一事务提交。 |
| knowledge_documents → document_versions → document_chunks → document_vectors | 上传在版本表保存原始字节、校验和及处理状态。worker 领取有期限的处理权，生成片段和向量后在事务中发布生效版本。原件和索引均随 MySQL 持久化。 |
| task_documents、rag_requests | 前者关联任务与资料。后者记录用户请求编号、模型、用量、耗时与引用坐标。查来源时重新验证当前身份、文档范围和生效版本。 |
| agent_runs → agent_steps | 一次执行有多条有序步骤。每步重新检查身份，记录工具、结果状态与耗时；执行者可轮询或取消。 |
| agent_proposals → agent_proposal_events | 写入提议绑定操作人、预览摘要与期限。执行时锁定提议，重新检查当前权限和任务状态，再写业务数据、历史及结果编号。 |

迁移登记表为 `alembic_version`。本阶段沿用 `0007_agent_proposals`。请求日志写入标准错误流，数据库统计由运维脚本只读汇总。

## 接口与诊断

| 操作 | 返回与判断 |
| --- | --- |
| `GET /health` | 进程可处理 HTTP 时返回 200 和原有服务标识。 |
| `GET /ready` | 通过应用实际连接读取迁移版本，与当前代码 head 一致返回 200 和 `{"status":"ready"}`。缺配置、断连、缺版本表或版本不符返回 503 和 `detail`。适用于 API 接流量前探测。 |
| `POST /documents`，`GET /documents/{id}`，`POST /rag/questions` | 上传生成版本，查询等待 ready 后提问。回答中的版本号、片段序号可用于来源 GET 接口。 |
| `POST /agent/runs`，`GET /agent/runs/{id}` | 首次合法提交返回 202，默认 `planner=rules`。AgentCore 在未指定任务时提供待办和统计工具；指定 `task_id` 时仅提供使用用户原问题的任务知识查询。每次调用重新认证。知识步骤通过问答编号定位原引用，模型再次接收摘录前及用户读取时均校验任务、文档权限、关联和生效版本。任务不可见返回 404，原引用失效返回 409。 |
| `POST /agent/proposals`，`POST /agent/proposals/{id}/{action}` | 预览后执行 confirm、execute 等决定，网络中断时 GET 原提议核实结果。 |
| `POST /agent/runs` 使用 `purpose=create_proposal` | 需显式选择 AgentCore，留空任务编号。模型收到用户描述和创建字段定义，只能提出创建参数。后台核验权限后，在同一事务中保存待确认提议、步骤中的 `proposal_id` 和运行终态。页面按该编号读取正式预览，用户点击确认后走原提议接口。省略 purpose 时沿用查询流程。 |

完整请求、状态码和响应结构由运行中的 `/openapi.json` 和 `/docs` 提供。响应头 `X-Request-ID` 由服务器为每次 HTTP 请求生成。浏览器开发者工具可在 Network → Headers 中复制该值。重试同一业务操作应继续使用原业务 UUID，每次 HTTP 尝试都可以从日志中单独定位。

请求日志记录路由模板、方法、客户端收到的状态码和响应耗时。路由未匹配时模板为空，未发出响应头时状态为空。数据库异常和意外错误额外记录类型、代码文件名、函数与行号。运维从日志采集时间窗口统计 4xx 次数、5xx 次数及 5xx 占全部请求的比例，故障定位时可按请求编号回查原记录。

从仓库根目录执行以下 PowerShell 命令。第二条命令适用于已按部署手册启动的 Compose 项目，统计最近一小时的 API 日志。

```powershell
Push-Location backend
try {
    & '.\.venv\Scripts\python.exe' -X utf8 -m scripts.operations database --target test
} finally { Pop-Location }
docker compose --env-file deploy/.env logs --no-color --no-log-prefix --since 1h api | docker compose --env-file deploy/.env exec -T api python -m scripts.operations http
```

在后端目录执行 `python -m scripts.operations http`，通过标准输入传入每行一个 JSON 对象的请求日志。数据库报告覆盖当前库的全部组织，按状态汇总文档版本、问答请求、Agent 执行与提议，按工具和状态汇总步骤。模型用量按 Embedding 与回答模型组合统计，针对每个 token 字段同时输出有效样本数。缺少样本时返回 null。问答用量覆盖已保存的问答请求；建索引用量见实验报告。模型可达性、worker 是否消费队列和引用能否打开，通过上传、处理、提问的浏览器回归核验。
