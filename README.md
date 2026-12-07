# Enterprise AI Hub

员工在任务页面询问“差旅报销最晚什么时候提交”，可以打开回答引用的文档版本，核对具体行号。需要创建跟进任务时，助手生成预览，由本人确认执行；任务历史和审计日志记录这次变更。

项目使用 Vue 3、FastAPI、SQLAlchemy 和 MySQL。Hub 负责组织权限、任务协作和事务，三个 Python 包提供可独立运行的检索、工具执行和评测能力。

```mermaid
flowchart LR
    UI[Vue 工作台] --> Hub[FastAPI / Hub]
    Hub --> DB[(MySQL)]
    Worker[文档索引 worker] --> DB
    Hub --> DR[DeepRAG 检索]
    Hub --> AC[AgentCore 工具循环]
    AC --> Chat[Chat Completions]
    Eval[AgentEval 离线评分] --> Archive[题集快照与运行记录]
```

| 模块 | 解决的问题 | 代码入口 |
|---|---|---|
| Hub | 将身份、任务可见范围和文档访问条件应用到查询；确认提议时再次检查业务状态，写入任务、历史和审计。 | [业务服务](backend/app/services)、[前端页面](frontend/src/views) |
| DeepRAG | 对文本分块，保留原文位置，支持 BM25 和向量余弦检索。Hub 在排序前限定可见候选。 | [独立包](packages/deeprag)、[Hub 检索适配](backend/app/services/rag_retrieval.py) |
| AgentCore | 向模型提供已注册工具，校验调用参数，按截止时间执行工具并回传结果；Hub 按登录身份注入查询或提议工具。 | [独立包](packages/agentcore)、[Hub 工具适配](backend/app/services/agentcore_tasks.py) |
| AgentEval | 将实际调用和结果对照冻结的题集，分别检查工具顺序、参数、业务状态和预期拒绝，支持离线复判。 | [独立包](packages/agenteval)、[对照采集命令](backend/scripts/compare_agents.py) |

## 快速开始

从仓库根目录打开 PowerShell，使用 Python 3.12。先安装后端依赖和三个本地包：

```powershell
py -3.12 -m venv backend/.venv
$py = (Resolve-Path backend/.venv/Scripts/python.exe).Path
& $py -m pip install -e ./packages/deeprag -e ./packages/agentcore -e ./packages/agenteval -r backend/requirements-dev.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
& $py -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

打开 [Swagger](http://127.0.0.1:8000/docs) 查看接口，访问 [/health](http://127.0.0.1:8000/health) 检查进程响应。业务操作需要已迁移的 MySQL 和组织账号；文档索引需要 worker。完整栈的配置、迁移、账号创建和启动顺序见[部署手册](docs/deployment.md)。本地开发前端可在第二个终端执行：

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run dev
```

## 演示与验证

- **无需模型或数据库的最短演示**：按演示手册第一节为一篇文档建立 BM25 索引，检查命中答案、原文行号和无依据查询；或用第三节的归档复判业务评分。[Windows 演示手册](docs/demo.md#task-18)
- **真实聊天模型**：在根目录本地 `.env` 设置完整的 `RAG_CHAT_URL`、`RAG_CHAT_MODEL` 和服务要求的 `RAG_CHAT_KEY`，修改后重启后端。AgentCore 向 DeepSeek 官方主机发送工具请求时使用非思考模式。[配置模板](.env.example)
- **双身份浏览器演示**：独立测试库中，组织 A 可打开引用并确认创建任务，组织 B 直接读该来源得到 404。此流程用固定模型响应验证页面、数据库、权限和事务，结束后回滚。[演示步骤](docs/demo.md#task-18)

真实 DeepSeek 对照中，规则助手和模型助手在相同两道只读题上各通过 2/2。另有四道通过 Hub 提议接口执行的写入用例通过 4/4，包括重复执行和跨组织拒绝。不同组使用各自的分母。检索实验中，余弦和 BM25 各命中 8/9 道有依据题，但漏掉的题不同。[实验方法、逐题差异与原始记录](docs/experiments.md)

## 工程入口

[架构与数据流](docs/ARCHITECTURE.md) · [数据库迁移](backend/migrations) · [后端测试](backend/tests) · [前端测试](frontend/tests) · [持续集成](.github/workflows/ci.yml)
