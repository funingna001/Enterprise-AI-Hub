# 项目演示流程

<a id="task-18"></a>

## 任务 18 · Windows 四项目演示

2026-12-06 从仓库根目录在同一 PowerShell 窗口按顺序执行。准备 Python 3.12 后端开发环境、项目的三个本地包、前端锁文件对应的 npm 依赖、Chrome，以及已迁移至 `0007_agent_proposals` 的独立 MySQL 测试库。AgentCore 读取根目录的 DeepSeek 配置并产生真实调用用量。Hub 演示进程自行启动临时 API 和索引 worker，浏览器使用固定模型响应，数据库、页面、权限及事务均走真实实现。

### 1. 查原文和行号

```powershell
$py=(Resolve-Path backend/.venv/Scripts/python.exe).Path
$env:PYTHONPATH=((Resolve-Path packages/agentcore/src,packages/agenteval/src,packages/deeprag/src).Path -join ';')
$demo=Join-Path $env:TEMP ('rag18-'+[guid]::NewGuid())
$corpus=New-Item -ItemType Directory -Path "$demo/corpus" -Force
Set-Content "$corpus/差旅.md" '差旅报销申请须在返程后七天内提交。' -Encoding utf8
& $py -X utf8 -m deeprag.cli index $corpus --retrieval bm25 --index "$demo/index.json"
if ($LASTEXITCODE) {exit $LASTEXITCODE}
foreach ($q in '差旅报销','quantum') { & $py -X utf8 -m deeprag.cli ask $q --retrieval bm25 --index "$demo/index.json" }
```

实测索引包含 1 个片段。「差旅报销」返回差旅.md 第 1 行和七天的原文；quantum 返回 insufficient，引用列表为空。

### 2. 执行工具

```powershell
& $py -X utf8 -m agentcore.cli run '请调用 text_length 工具统计“任务十八”的字数，返回字数。'
```

真实 DeepSeek 运行的步骤依次为 model、text_length、model，三步均 completed，最终回答为 4。本次 CLI 未报告 token 用量和费用。

### 3. 离线复判

```powershell
$p='docs/results/agent-17/94da7b7b93ff44edb3d588b05b1e8348'
foreach ($target in 'rules','agentcore','proposals') {
    $group=if ($target -eq 'proposals') {'write'} else {'readonly'}
    & $py -X utf8 -m agenteval.cli score-business --dataset "$p/$group-dataset.json" --run "$p/$target-run.json"
}
```

三次 CLI 输出逐项比对相应的归档评分 JSON，均一致。规则和模型各通过 2/2，提议流程通过 4/4。例：my-todos 记录了 my_tasks 调用，返回「本组织待办」，前后任务数相同。[原始轨迹](results/agent-17/94da7b7b93ff44edb3d588b05b1e8348/agentcore-run.json)

### 4. 双身份浏览器验收

在本次演示用的 PowerShell 窗口设置构建地址。18180 需空闲；临时构建目录与日常前端构建分开。

```powershell
$env:VITE_API_BASE_URL='http://127.0.0.1:18180'
$dist=Join-Path $env:TEMP ('hub18-'+[guid]::NewGuid())
npm.cmd --prefix frontend run build -- --outDir $dist
if ($LASTEXITCODE) {exit $LASTEXITCODE}
Push-Location backend
try { & $py -X utf8 -m scripts.rag_browser_demo --port 18180 --dist $dist } finally { Pop-Location }
```

Chrome 实测通过。A 在知识库打开来源，核对原文；提交创建预览，确认前任务总数不变，点击确认后回读创建历史，并按返回任务编号核对一条成功创建审计。重复执行的编号相同。B 属于另一组织，同题提示依据不足，直接请求 A 的来源返回 404。脚本结束后回滚独立测试事务。控制台可核对 `PASS same-task creation audit` 和 `PASS other organization abstention and source 404`。

## 在独立库重放浏览器回归

从仓库根目录执行。准备好 Python 依赖和专用 `TEST_DB_*` 配置，测试库应已迁移到 `0007_agent_proposals`。脚本会在回滚事务内建立两组演示账号和数据，使用本机 8000 端口提供构建后的页面与 API。执行期间关闭占用该端口的开发实例。

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
Push-Location backend
try {
    & '.\.venv\Scripts\python.exe' -X utf8 -m scripts.migrate --target test status
    & '.\.venv\Scripts\python.exe' -X utf8 -m scripts.rag_browser_demo
} finally { Pop-Location }
```

默认使用已安装的 Google Chrome。使用 Playwright 配套 Chromium 时，在 frontend 目录执行 `npx.cmd --no-install playwright install chromium`，再给 Python 演示命令加上 `--channel chromium`。默认回归使用固定向量，仍然经过真实上传接口、worker、MySQL、权限过滤和浏览器页面。只在需要联调已配置的真实模型时显式添加 `--real-model`。

## 答辩演示

| 操作 | 现场可核对的结果 |
| --- | --- |
| 访问 API 的 `/health` 和 `/ready`，打开浏览器 Network 的响应头 | 两个接口在完整环境下均返回 200，每次调用均有独立的 `X-Request-ID`。旧版本数据库会使就绪检查返回 503。 |
| 用有文档上传权限的账号上传含“差旅报销申请须在返程后七天内提交。”的 UTF-8 文档 | 版本从等待处理进入 ready；运维可按版本状态查看数据库计数。 |
| 询问差旅报销提交期限，点击来源；再问文档没有覆盖的问题 | 前一回答可在原文及行号处核对，后一回答提示依据不足。切换到另一个组织的账号，直接读取该片段应返回 404。 |
| 在任务助手中创建任务提议，先核对预览，再确认执行 | 任务详情可见新增任务，任务历史标明助手来源。刷新查看原提议仍指向同一任务，重复执行同一编号可核对幂等性。 |
| 查看实验报告中的同一问题，对比词法、向量和关闭检索的结果 | 可以逐题核对答案、引用位置、模型用量和耗时，再查看 Agent 的越权拒绝与确认用例。 |

人工操作请使用专用演示组织和独立测试库。自动回归在结束时回滚，人工操作通过普通 API 提交后会保留。实验和恢复演练各自有独立入口。[实验报告](experiments.md) · [部署与恢复手册](deployment.md)
